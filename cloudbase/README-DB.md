# 数据库到底能不能用（2026-12-03 实测）

> 起因：人评页要支持「划线点评」，点评得存到某处；旧接管卡写的是「文档型数据库未开通，别再去控制台找开关」。
> 本文件只记录**实测**结果和现在在跑的链路，不写推测。

## 一、结论

| 项 | 状态 | 证据 |
|---|---|---|
| 文档型数据库（旧） | **仍不可用** | `tcb db nosql execute` → `当前环境未开通文档型数据库` |
| MySQL | 无实例 | `tcb db instance list` → `No MySQL instances` |
| **PostgreSQL 17** | **可用，且浏览器能直接写** | 见下：匿名登录 + RLS + JS SDK v3 实测写入 |
| 云函数落库 | 仍不通 | 运行时 `envKeys` 无 `TENCENTCLOUD_SECRETID`，POST 探针 `mode:"log_only"` |

环境：`uniform-porpoise-d3eeynv71aaeb6f`，个人版（`baas_personal`），ap-shanghai，Active，到期 2027-01-01。
CLI：`@cloudbase/cli` 3.9.5（PowerShell 里 `.ps1` 被策略拦，一律走 `cmd /c "tcb …"`）。

两张表都在用：`eval_annotations`（划线点评）与 `eval_answers`（每题选了哪边、用时、备注）。
**评者不需要贴结果码**——浏览器匿名直写，进后台直接看；结果码只是断网时的备份。

**一句话**：旧结论「数据库不能用」只对**文档型**成立。这个环境是 PostgreSQL 底座
（`auth.*`、`storage.*` schema 齐全，`anonymous_login=1`），人评页现在已经把点评写进去了。

## 二、在跑的链路

```
人评页选中字句 → 写想法
   ├─ ① localStorage（断网也不丢，刷新可回看）
   ├─ ② 结果码 anno[]（复制给人，权威通道）
   └─ ③ dbsync.js → 懒加载 sdk/cloudbase3.js（~970KB）
                   → cloudbase.init({env, region})
                   → app.auth.signInAnonymously()
                   → app.rdb().from('eval_annotations').insert(...)
```

- ③ 是**尽力而为**：SDK/登录/网络任一步失败都静默，页面只提示「想法已记下」，
  不让评者卡在写入上；首屏不加载 SDK，只有第一次划线才拉。
- ③ 内部有**发件箱**：先写 localStorage，串行逐条成功后才删；断网/关页下次打开自动补发，
  成功记录进 done 集合防重复。2026-12-03 曾因「并发 fire-and-forget」把一位评者的 4 条丢了 3 条，
  该机制就是那次事故的修复（见 `plans/59` §6）。
- 表结构、RLS、授权语句在 `results/db/eval_annotations.sql`（一条条贴进 `tcb db execute` 跑）。
- 读只走后台凭据（CLI）：

```powershell
cd D:\My World\Study\项目\文风\cloudbase
cmd /c "tcb db execute --sql ""select tag, count(*) from public.eval_annotations group by 1"" --json"
cmd /c "tcb db execute --sql ""select uid,item,side,start_off,end_off,left(sent_text,20),comment from public.eval_annotations where tag='h3c' order by created_at limit 20"" --json"
```

不想敲 SQL 就用看板（按「轮次 → 评者 → 每题」展开，含臂名、用时、划线原文与想法）：

```powershell
cd D:\My World\Study\项目\文风
python code/make_board.py            # → tmp/board/index.html
python code/make_board.py --tag h3c
```

看板含 uid 与想法原文，默认只落 `tmp/`、**不部署**。

## 三、权限怎么设的（为什么敢让浏览器直写）

- 匿名登录是环境已开的（`auth.config.anonymous_login = 1`），不是我们打开的；
- 对 `anon` **只给 INSERT**：`select` 一行都读不回来（实测 `rows=0`）；
- RLS 策略 `anon_insert` 只允许 insert，无 update/delete；
- 写入行只含：页面 tag、匿名 uid、题号、侧、字符偏移（start/end）、选中原文、想法、时间——**没有 IP、没有姓名**。

风险说明：匿名用户理论上可以往这张表灌垃圾（校园网/公开链接场景下影响有限，表也只是点评收集）。
如果以后要防滥用，加一层「同 uid 限频」的 RPC 或改走云函数即可，页面侧不用动。

## 四、云函数那条路为什么还是死的

函数运行时环境变量实测只有 `SCF_NAMESPACE / TCB_ENV / TCB_UUID …`，**没有** `TENCENTCLOUD_SECRETID`，
所以函数里任何 CloudBase SDK 调用都会 `secret id error`。要修需要绑定执行角色或注入长期密钥，
属于要作者点头的安全决策；在 PG 直连已通的情况下没必要动它。

## 五、复现命令

```powershell
# 1) 建表 + RLS + 授权（见 results/db/eval_annotations.sql，逐条执行）
# 2) 本地起静态服务，用 headless 浏览器跑一个驱动页，验证写入
cd cloudbase\site; python -m http.server 8123
# 3) 读回
cmd /c "tcb db execute --sql ""select count(*) from public.eval_annotations"" --json"
```

> 注：`tcb db execute` 偶发 `SSL alert bad record mac`，重试一次即成功，不是配置问题。
