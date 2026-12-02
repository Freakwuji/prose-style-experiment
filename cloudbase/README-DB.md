# 数据库到底能不能用（2026-12-03 实测）

> 起因：人评页要支持「划线点评」，点评得存到某处；旧接管卡写的是「文档型数据库未开通，别再去控制台找开关」。
> 本文件只记录**实测**结果和现在能走的链路，不写推测。

## 一、四行结论

| 项 | 状态 | 证据 |
|---|---|---|
| 文档型数据库（旧） | **仍不可用** | `tcb db nosql execute` → `{"code":"API_ERROR","message":"当前环境未开通文档型数据库"}` |
| **PostgreSQL（新）** | **可用，且可写** | `tcb db execute --sql "select version()"` → `PostgreSQL 17.11`；建表、INSERT（AffectedRows=1）、SELECT、DELETE 全通 |
| MySQL | 无实例 | `tcb db instance list` → `No MySQL instances in the current environment` |
| 云函数落库 | 仍不通 | 函数内 `envKeys` 实测只有 `SCF_NAMESPACE / TCB_ENV / TCB_UUID …`，**没有 `TENCENTCLOUD_SECRETID`**；POST 探针返回 `mode:"log_only"`、`dbError:"secret id error"` |

环境：`uniform-porpoise-d3eeynv71aaeb6f`，个人版（`baas_personal`），ap-shanghai，Active，到期 2027-01-01。
CLI：`@cloudbase/cli` 3.9.5（PowerShell 里 `.ps1` 被策略拦，一律走 `cmd /c "tcb …"`）。

## 二、这改变了什么

旧结论「数据库不能用」是**只测了旧的文档型数据库**得出的。3.9.5 的 CLI 里已经能看到
`tcb db pg`、`tcb db execute`、`tcb db model`——新环境是 **PostgreSQL 底座**（连 `auth.*`、`storage.*`
schema 都在），文档型数据库属于遗留路线。

也就是说：

- 数据**有地方存**，而且我这边有签名凭据（CLI 已登录），读写都验过；
- 但**浏览器不能直接写**——静态页没有凭据，需要一层服务端或一套浏览器可用的匿名写库策略；
- 云函数目前也写不了（缺执行角色凭据），所以「页面 → 云函数 → 库」这条旧链路依然是死的。

## 三、现在人评数据怎么落地

页面（`/eval/<tag>/`）**不发任何网络请求**，点评与选择一起编进**结果码**：

```
结果码 = base64(JSON{tag, uid, answers[], anno[], totalMs, ua})
```

`anno[]` 每条形如 `{"k":"p1|甲","i":2,"t":"原句","c":["想法1","想法2"]}`。
评者复制发回 → `python code/parse_eval_codes.py 收到的文本.txt` 会打印「划线点评」清单。
页面上另有「复制点评清单」按钮，生成人可读的纯文本，粘微信即可。

这条链路 2026-12-02 起就在用，与数据库状态无关，**不会因为库没通而丢数据**。

## 四、如果以后要走库

已建好表（当前**只建表、不写入**，等链路打通再用）：

```sql
-- public.eval_annotations（2026-12-03 建）
id bigserial primary key,
tag text not null,          -- 页面 tag，如 h3c / h5a
uid text not null,          -- 评者随机 uid
item text,                  -- 题号（p1 / q1）
side text,                  -- 甲/乙 或 0..3
sent_idx int,               -- 句序号
sent_text text,             -- 原句（截断 80 字）
comment text,               -- 想法
created_at timestamptz default now()
```

要打通，缺三选一：

1. **浏览器直写**：CloudBase JS SDK v3 + 环境开匿名登录 + 给该表配 RLS（只允许 insert）。
   风险最低、改动最小，但要先确认匿名登录是否已开（控制台开关）。
2. **云函数中转**：给 `submitAnswer` 配一个可访问 CloudBase 的运行角色（现在没有），
   或注入一对受限 CAM 子账号密钥当环境变量（**需要作者明确同意**，属长期凭据）。
3. **回调到本地**：评者点「提交」时把结果码同步到一个自建小服务（需要一台常开机器）。

在 1/2/3 任一落地之前，**页面保持零网络请求**是刻意的：宁可让人多按一次「复制」，
也不要让评者的作答卡在一条没验证过的写入链路上。

## 五、复现命令

```powershell
cd D:\My World\Study\项目\文风\cloudbase

# 读
cmd /c "tcb db execute --sql ""select version()"" --json"
cmd /c "tcb db nosql execute --command ""[{\""TableName\"":\""answers\"",\""CommandType\"":\""COMMAND\"",\""Command\"":\""{\\\""count\\\"":\\\""answers\\\""}\""}]"" --json"

# 写（探针，已清理）
cmd /c "tcb db execute --sql ""insert into public.eval_annotations(tag,uid) values('__probe__','p1')"" --json"
cmd /c "tcb db execute --sql ""delete from public.eval_annotations where tag='__probe__'"" --json"
```

> 注：`tcb db execute` 偶发 `SSL alert bad record mac`，重试一次即成功，不是配置问题。
