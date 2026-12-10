# -*- coding: utf-8 -*-


"""预印本材料包生成器 + 自检（goal 判据 5）。





一键生成 `preprint/` ：


    main.md                      论文正文（含英文标题/摘要、§9、参考文献）


    tables.md                    表 1–5（脚本渲染，禁止手改）


    appendix_p163_replacements.md P163 附录（全 120 篇逐篇表 + 频次表；文件名与正文链接一致）


    fig1_forest.png              主图


    fig1_forest.txt              主图数值（可复算）


    zenodo_metadata.json         著录项（人读版：判据要求的字段全在，另含 Zenodo 合法字段）


    zenodo_deposit_payload.json  上传用 payload（纯 API 合法字段，可直接 PUT）


    README_复现.md                三步复现 + 包内文件 + 取代码的地方


    md5.txt                      校验和（对上面每个内容文件）


    PLACEHOLDERS.md              上传前必须替换的占位符清单





自检（`--check`，默认也跑一次）：


  P1 文件齐全（11 个）


  P2 md5 与文件内容一致、且 md5.txt 覆盖全部内容文件


  P3 著录项：判据要求的字段非空（title/upload_type/publication_date/creators/description/keywords/


     license/related_doi）；license 两面（人读 "CC-BY-4.0"、API "cc-by-4.0"）；


     `zenodo_deposit_payload.json` 只用 Zenodo 合法字段（access_right/version/related_identifiers）


  P4 摘要：英文按**空格分词** ≤250 词；中文摘要存在


  P5 正文 §9 / 参考文献标记区 / 表 5 计数行 存在（防止拿旧稿打包）


  P6 占位符清单完整（含 cover letter 的 [TARGET_VENUE_AND_TRACK]、[PREPRINT_DOI]）


  P7 包内 `main.md` 的附录链接指向包内真实文件





退出码 0 全过；1 有失败项。


用法：


    python -X utf8 code/qq_preprint_pack.py          # 生成 + 自检


    python -X utf8 code/qq_preprint_pack.py --check  # 只自检


"""


from __future__ import annotations





import contextlib


import hashlib


import io


import json


import re


import shutil


import sys


from pathlib import Path





ROOT = Path(__file__).resolve().parent.parent


PAPER = ROOT / "paper" / "B线"


OUT = ROOT / "preprint"





APPENDIX = "appendix_p163_replacements.md"





CONTENT = {


    "main.md": PAPER / "main.md",


    "tables.md": PAPER / "tables.md",


    APPENDIX: PAPER / APPENDIX,


    "fig1_forest.png": PAPER / "fig1_forest.png",


    "fig1_forest.txt": PAPER / "fig1_forest.txt",


}





def _t5():


    """从 `paper/B线/tables.md` 现读表 5 的计数：(预注册, 事后登记, 总行, ❌ 行数, ✅ 行数)。





    这些数**不在本文件里硬写**：上一版硬写了「22 行」与「20 条判据（预注册 14 + 事后 6）13 条未过」，


    表一加长就静默过期。读不到就抛错——宁可不生成，也不生成一份数不对的著录项。


    """


    import re as _re


    tb = (PAPER / "tables.md").read_text(encoding="utf-8")


    i = tb.find("表 5　判据逐条结算")


    if i < 0:


        raise SystemExit("先跑 code/qq_paper_tables.py 渲染 tables.md，再生成预印本包")


    sec = tb[i:]


    m = _re.search(r"预注册 (\d+) 条 \+ 事后登记 (\d+) 条，共 (\d+) 行", sec)


    rows = [ln for ln in sec.split("\n") if _re.match(r"^\| \d+ \|", ln)]


    if not m or len(rows) == 0:


        raise SystemExit("tables.md 的表 5 标题或行解析失败，拒绝用默认数生成")


    pre, post, tot = int(m.group(1)), int(m.group(2)), int(m.group(3))


    if tot != len(rows) or pre + post != tot:


        raise SystemExit("表 5 标题计数（%d+%d=%d）与实际行数 %d 不自洽，先修表再生成"


                         % (pre, post, tot, len(rows)))


    n_ok = len([ln for ln in rows if "✅" in ln])


    n_no = len([ln for ln in rows if "❌" in ln])


    return pre, post, tot, n_no, n_ok








T_PRE, T_POST, T_TOT, T_NO, T_OK = _t5()





META = {


    "title": "禁比喻（连带改写）让机器文本更好认？——单一 flash 级判官上，套话化喻体给出同窗集内读数最大的效应",


    "title_en": "Banning Metaphor (and Its Bundled Rewrites) Makes Machine Text Easier to Spot: "


                "On a Single Flash-Class Judge, Stock-Phrase Vehicles Yield the Largest Within-Window Effect",


    "upload_type": "publication",


    "publication_type": "preprint",


    "publication_date": "2026-12-09",


    "creators": [{"name": "[AUTHOR_NAME]", "affiliation": "[AFFILIATION]"}],


    # 判据计数由 _t5() 从 tables.md 现读（上一版在这里硬写，两轮之后就过期了）


    "description": "在中文科幻短篇上用 2AFC 判定问一个可证伪的问题：比喻密度（C 轴）的变化会不会改变 LLM 判官的"


                   "识破率。主设计 8 批 19 200 次判定（含试点与后加实验，全文共 27 780 次，其中 2 820 次为仪器校准、复现探针与同装配复问）；主效应来自 "


                   "P153–P155 三批合并（7 200 次），+0.0911；同窗集内读数最大的是把喻体换成通用套话"


                   "（+0.1317，复合操纵）。表 5 的 %d 条判据（预注册 %d 条 + 事后登记 %d 条）里 %d 条未过，"


                   "%d 条预注册里只过 1 条，逐条披露。等强度对照臂**试过两个方向都没检出**"


                   "（删：+0.0058；插：−0.0024），但两向各带仪器量子与窗池限定，故 C 的独立贡献仍不可识别；"


                   "单判官、最强臂为复合操纵，均在正文与本文中限定。"


                   % (T_TOT, T_PRE, T_POST, T_NO, T_PRE),


    "keywords": ["machine-generated text detection", "LLM-as-judge", "2AFC", "metaphor",


                 "stylometry", "reproducibility", "pre-registration"],


    "access_right": "open",


    "version": "preprint-v1",


    "license": "CC-BY-4.0",


    "license_id": "cc-by-4.0",


    "related_doi": "10.5281/zenodo.18735464",


    "related_relation": "references",


    "related_note": "Richard Quinn (2026) 的构念对照对象（版本 DOI；概念 DOI 为 10.5281/zenodo.18735463）；"


                    "本文与其只主张「方向一致」，构念等价性未检验（正文 §4）。",


    "related_identifiers": [


        {"identifier": "10.5281/zenodo.18735464", "relation": "references", "scheme": "doi"},


    ],


    "language": "zho",


    "notes": "本预印本不主张跨判官稳健性、不主张 C 的独立贡献可识别、不主张「支撑结构的因果效应」。",


    "_api_field_note": "上传时用 zenodo_deposit_payload.json；本文件里的 title_en / license_id / "


                       "related_doi / related_relation / related_note / _api_field_note 不是 Zenodo 字段，"


                       "留在这里只为人工与判据核对。",


}





PLACEHOLDERS = {


    "[AUTHOR_NAME]": "作者真实姓名（必填，Zenodo 会公开）",


    "[AFFILIATION]": "作者单位（必填）",


    "[REPO_URL]": "代码仓库地址（README 顶部、cover letter、正文声明与 §7.1）",


    "[TAG]": "仓库 tag/commit（预印本与代码版本必须绑定）",


    "[PREPRINT_DOI]": "预印本 DOI（上线后回填到 cover letter 与正文声明）",


    "[TARGET_VENUE_AND_TRACK]": "目标刊与栏目（cover letter 必改）",


}





README = """# README · 复现（B 线·判官侧预印本包）





> **代码与逐次判定原始记录：[REPO_URL]，tag `[TAG]`**（与本预印本同版）。


> 本包（Zenodo）只含成品文件，**不含 `code/` 与 `results/`**；下面三步须在仓库根目录执行。


>


> ⚠️ **两处预期内的失败，不是复现失败**：①`[REPO_URL]`/`[TAG]` 待作者填（仓库转公开后同批填）；


> ②`verify_all` 的 `key 护卫` 需要 `~/.dsh/.credentials.yaml` 里的 `WHU_ACTIVITY_API_KEY`，


> **没有凭据时该闸必红**，判据是其余 **17** 道闸——它们全绿即复现成立。


>


> ⚠️ **可复核到哪一层**：统计层（Δ / 两种 95%CI / 符号 / 族层一致性）可由 `records` 逐位重算；


> **判官行为层**（判官当时回的是什么、解析有没有吃掉内容）在八批主设计上**不可复核**——


> 原始响应当时未落盘，逐文件登记在 `docs/判官原文不可复核登记.md`，由 `code/qq_raw_guard.py`


> （第 18 道闸）机器执行；P165/P166/P167 三批带 `raw_head`，可直接复核。


> 新批次一律走 `code/qq_asklog.py` 落盘原文，缺口不会再增加。





## 三步复现





```bash


git clone [REPO_URL] && git checkout [TAG]      # 先取仓库，再在仓库根目录执行


python -X utf8 code/qq_repro_check.py feat      # 1) 跨进程一致性：派生量可复现（最快一道闸）


python -X utf8 code/qq_recompute_all.py         # 2) 从逐次判定重算 Δ 与两种 95%CI（n_boot=8000, seed=0）


python -X utf8 code/check_paper.py              # 3) 正文每个数字须能在 results/*.json 找到（15 项）


```





**或者一条命令跑完全部闸门**（推荐；顺序已按依赖排好，退出码 = 失败闸门数）：





```bash


python -X utf8 code/verify_all.py          # 全量（含文献实访，约 7 分钟）


python -X utf8 code/verify_all.py --fast   # 跳过需联网的文献实访


```





它依次做 **18 道闸**：重算权威 CI → 渲染表 1–5 → 判官体检 → 正文对账（15 项）→ 结构闸门 →


预印本重建与逐字节一致性 → §8 自证 → key 护卫 → 文档口径 → 引用存在 → plans 引用 → 小数溯源 →


§8 禁令 → A线引用 → 聚合守恒 → 主张有臂 → 原文可核 →（可选）文献实访，


日志写到 `_agent/runs/<日期>-verify/`。





## 包内文件





| 文件 | 内容 | 是否脚本生成 |


|---|---|---|


| `main.md` | 正文（英文标题/摘要、§9 结论与展望、参考文献 17 条） | 否（正文手写，数字受 `check_paper.py` 约束） |


| `tables.md` | 表 1–5 | **是**（`code/qq_paper_tables.py`，禁手改） |


| `appendix_p163_replacements.md` | P163 附录：全 120 篇逐篇表 + 改写项频次表 + 口径警告 | **是**（`code/qq_p163_examples.py`） |


| `fig1_forest.png` / `.txt` | 主图与其数值 | **是**（`code/qq_fig_forest.py`） |


| `zenodo_metadata.json` | 著录项（人读版，含判据要求的全部字段；**上传请用下一行 payload**） | **是**（`code/qq_preprint_pack.py`） |


| `zenodo_deposit_payload.json` | 上传用 payload（纯 Zenodo 合法字段） | **是** |


| `md5.txt` | 上面每个内容文件的校验和 | **是** |


| `PLACEHOLDERS.md` | 上传前必须替换的占位符 | **是** |





## 原始记录在哪（仓库内）





- 主批八档：`results/qq_p153_rank5.json`、`qq_p154_items20.json`、`qq_p155_xauthor.json`、`qq_p158_abs.json`、


  `qq_p159_abs.json`、`qq_p161_abs.json`、`qq_p162_abs.json`、`qq_p163_abs.json`（19 200 次判定）


- 附加：`qq_p151_xmodel_qwenflash.json`（240）、`qq_p157_2afc.json`（240）、


  `qq_p165_pilot_qwenflash.json`（600）、`qq_p166_pilot_glm.json`（600）、


  `qq_p167_p480b.json`（2 400，等强度对照臂·删除方向）、


  `qq_c1_judge.json`（1 680，文本层等长插删·插入方向，`plans/930`）


- `qq_c1_calib.json`——483b 三臂校准批 360 次（仪器读数，不进效应量；本批按预注册第五节**作废**）
- `qq_p161_replay.json`——主批记录原样重问 60 次（时间复现探针，§6 第 13 条）
- 合计 **27 780 次**（19 200 + 240 + 240 + 600 + 600 + 2 400 + 1 680 + 360 + 60 + 2 400），与正文 §2.2 的总量同口径；其中 2 820 次是仪器校准/探针/同装配复问，只用于说明判官层可信度


- 每条记录含批/族/篇/条件/顺序（MH/HM）/窗/所选项；


  P165 起（含 P166 / P167 / C1）另存判官原始响应前缀 `raw_head`，可核到判官行为层





## 不随包分发的东西





人类参照片段因版权**不再分发原文**，只发派生量与文件指纹（`results/sample_sha256.json`，


12 个文件的 SHA-256 前 16 位 = 11 个 `results/*.json` + `docs/literature.json`，以文件内 `frozen_at` 为准）。若需核对特定条目，可在同版本文本上


复算七轴指纹后比对。





## 边界（读之前先看）





单判官（`deepseek-flash`）；无跨判官稳健性；等强度对照臂**试过两个方向都未检出**（P167 删除方向 +0.0058、C1 插入方向 −0.0024，两向各带限定）⇒ C 的独立贡献仍不可识别；


最强臂（P163）是**复合操纵**（喻体通用化 ＋ 不可分离的语义贴切度下降）⇒ 只写「套话化喻体的效应」。


正文 §6 有 **12 条**局限、§8 是「能主张/不能主张」逐条；`docs/外审摘要-两页.md` 的八条是这 12 条的摘录


（§6-1 已在正文 §6 第 1 条与前言带过、不重复列；未单列 §6-2 非单轴、§6-7 剂量率、§6-12 2AFC 边界）。


正文里 `../plans/480b-…md` 的链接指向仓库 `plans/`（本包不含），离线读时请按 README 顶部地址取仓库。


"""





# 上传用 payload：只用 Zenodo deposit schema 里的字段名


DEPOSIT_KEYS = ["title", "upload_type", "publication_type", "publication_date", "creators",


                "description", "keywords", "access_right", "version", "license",


                "related_identifiers", "language", "notes"]








def md5(path: Path) -> str:


    h = hashlib.md5()


    with path.open("rb") as f:


        for chunk in iter(lambda: f.read(1 << 16), b""):


            h.update(chunk)


    return h.hexdigest()








def deposit_payload(meta: dict) -> dict:


    p = {k: meta[k] for k in DEPOSIT_KEYS}


    p["license"] = meta["license_id"]          # API 词表用小写 id


    p["title"] = meta["title_en"] + " / " + meta["title"]   # 检索友好：英文在前


    return {"metadata": p}








def build(out: Path = OUT) -> None:


    out.mkdir(parents=True, exist_ok=True)


    for name, src in CONTENT.items():


        if not src.exists():


            raise SystemExit("缺源文件：" + str(src))


        shutil.copy2(src, out / name)


    old = out / "appendix.md"


    if old.exists():


        old.unlink()


    (out / "zenodo_metadata.json").write_text(


        json.dumps(META, ensure_ascii=False, indent=1), encoding="utf-8")


    (out / "zenodo_deposit_payload.json").write_text(


        json.dumps(deposit_payload(META), ensure_ascii=False, indent=1), encoding="utf-8")


    (out / "README_复现.md").write_text(README, encoding="utf-8")


    lines = ["# 上传前必须替换（否则不要上传）", "",


             "| 占位符 | 说明 | 出现位置 |", "|---|---|---|"]


    for k, v in PLACEHOLDERS.items():


        where = []


        scan = [f for f in sorted(out.iterdir()) if f.is_file()]


        scan += [ROOT / "docs" / "cover-letter.md", ROOT / "docs" / "投稿清单.md",


                 PAPER / "main.md"]


        for f in scan:


            if not f.exists():


                continue


            try:


                if k in f.read_text(encoding="utf-8"):


                    where.append(f.name if f.parent == out else


                                 ("docs/" + f.name if f.parent.name == "docs" else "paper/B线/" + f.name))


            except Exception:


                pass


        lines.append("| `%s` | %s | %s |" % (k, v, "、".join(where) or "—"))


    (out / "PLACEHOLDERS.md").write_text("\n".join(lines) + "\n", encoding="utf-8")


    checks = ["# md5 校验和（由 code/qq_preprint_pack.py 生成）", ""]


    for f in sorted(out.iterdir()):


        if f.is_file() and f.name != "md5.txt":


            checks.append("%s  %s" % (md5(f), f.name))


    (out / "md5.txt").write_text("\n".join(checks) + "\n", encoding="utf-8")


    print("已生成 %s（%d 个内容文件 + metadata/payload/README/md5/PLACEHOLDERS）"


          % (out, len(CONTENT)))








# 这个文件历史上行尾是混的（CRLF + 裸 CR），裸 CR 会跟着 README 一起发出去，
# 在 Linux/GitHub 上把一个 README 压成一行。常量在这里归一，生成物与常量仍逐字节一致。
README = README.replace("\r\n", "\n").replace("\r", "\n")


def _gates():

    """从 `code/verify_all.py` 的 STEPS 现读闸门清单：(总数, 离线可判数, 闸门链, 原文可核的序号)。



    README 里这三处文案**都硬写过、都过期过**（闸门数、判据数、闸门链）。加一道闸就静默过期一次，

    所以改成从唯一真源读；读不到就抛错——宁可不生成，也不生成一份数不对的复现 README。

    """

    src = (ROOT / "code" / "verify_all.py").read_text(encoding="utf-8")

    m = re.search(r"STEPS\s*=\s*\[(.*?)\n\]", src, re.S)

    if not m:

        raise SystemExit("读不到 verify_all.py 的 STEPS，拒绝用硬写闸门数生成 README")

    items = re.findall(r'\("([^"]+)",\s*\[[^\]]*\],\s*(True|False)\)', m.group(1), re.S)

    if len(items) < 10:

        raise SystemExit("STEPS 解析出的闸门只有 %d 条，明显不对，停手" % len(items))

    names = [n for n, _w in items]

    chain = " → ".join(("%s（可选）" % n) if w == "True" else n for n, w in items)

    if "原文可核" not in names:

        raise SystemExit("STEPS 里没有「原文可核」，README 的『第 N 道闸』无处可取")

    return (len(items), len(items) - sum(1 for _n, w in items if w == "True") - 1,


              chain, names.index("原文可核") + 1)





G_TOTAL, G_OFFLINE, G_CHAIN, G_RAW_ORD = _gates()

# 三处过期点一次同步：闸门总数、闸门链（整句重写，链里再也不会漏闸）、离线判据数

README = re.sub(r"它依次做 \*\*\d+ 道闸\*\*：.*?文献实访，",

                "它依次做 **%d 道闸**：%s，" % (G_TOTAL, G_CHAIN), README, flags=re.S)

README = re.sub(r"判据是其余 \*\*\d+\*\* 道闸",

                "判据是其余 **%d** 道闸" % G_OFFLINE, README)

README = re.sub(r"（第 \d+ 道闸）机器执行",

                "（第 %d 道闸）机器执行" % G_RAW_ORD, README)





def check() -> int:


    fails = []





    def chk(name, cond, detail=""):


        print(("  ✅ " if cond else "  ❌ ") + name + (("　— " + detail) if detail else ""))


        if not cond:


            fails.append(name)





    print("\n[P1] 文件齐全")


    need = list(CONTENT) + ["zenodo_metadata.json", "zenodo_deposit_payload.json",


                            "README_复现.md", "md5.txt", "PLACEHOLDERS.md"]


    missing = [n for n in need if not (OUT / n).exists()]


    chk("%d 个文件齐全" % len(need), not missing,


        "缺 %s" % missing if missing else "%d 个" % len(need))





    print("\n[P2] 校验和")


    if (OUT / "md5.txt").exists():


        rows = [ln.split("  ", 1) for ln in (OUT / "md5.txt").read_text(encoding="utf-8").split("\n")


                if ln and not ln.startswith("#")]


        bad = [(h, n) for h, n in rows if not (OUT / n).exists() or md5(OUT / n) != h]


        covered = {n for _, n in rows}


        chk("md5 与文件内容一致", not bad, "不符 %d 个" % len(bad))


        chk("md5.txt 覆盖全部内容文件", set(CONTENT) <= covered, "缺 %s" % sorted(set(CONTENT) - covered))





    print("\n[P3] 著录项")


    if (OUT / "zenodo_metadata.json").exists():


        m = json.loads((OUT / "zenodo_metadata.json").read_text(encoding="utf-8"))


        req = ["title", "upload_type", "publication_date", "creators", "description", "keywords",


               "license", "related_doi"]


        empty = [k for k in req if not m.get(k)]


        chk("判据要求的字段非空", not empty, "空 %s" % empty if empty else "、".join(req))


        chk('license = "CC-BY-4.0"（人读）', m.get("license") == "CC-BY-4.0")


        chk('license_id = "cc-by-4.0"（API 词表）', m.get("license_id") == "cc-by-4.0")


        chk("creators 至少 1 人且含 name", bool(m.get("creators")) and all("name" in c for c in m["creators"]))


        chk("access_right = open", m.get("access_right") == "open")


        chk("version 非空", bool(m.get("version")))


        ri = m.get("related_identifiers") or []


        chk("related_identifiers 为对象数组且含 identifier/relation",


            bool(ri) and all(isinstance(x, dict) and x.get("identifier") and x.get("relation") for x in ri),


            "%d 条" % len(ri))


        illegal = [k for k in ("related_doi", "related_relation", "related_note", "title_en", "license_id",


                               "_api_field_note") if k in m]


        chk("非 API 字段已在 _api_field_note 里声明（不上传）", bool(m.get("_api_field_note")) and bool(illegal),


            "人读版特有 %d 个键" % len(illegal))


    if (OUT / "zenodo_deposit_payload.json").exists():


        p = json.loads((OUT / "zenodo_deposit_payload.json").read_text(encoding="utf-8"))


        md = p.get("metadata", {})


        extra = [k for k in md if k not in DEPOSIT_KEYS]


        chk("payload 只用 Zenodo 合法字段", not extra, "多出 %s" % extra if extra else "、".join(sorted(md)))


        chk("payload 必填齐全", all(md.get(k) for k in ("title", "upload_type", "creators",


                                                        "description", "access_right")))





    print("\n[P4] 摘要")


    if (OUT / "main.md").exists():


        t = (OUT / "main.md").read_text(encoding="utf-8")


        am = re.search(r"\*\*Abstract\.\*\*(.*?)(?:\n\n|\n---)", t, re.S)


        w = len(am.group(1).split()) if am else 0     # 空格分词口径（比字母词计数更严）


        chk("英文摘要 ≤250 词（空格分词）", 0 < w <= 250, "%d 词" % w)


        chk("中文摘要存在", "## 摘要" in t)





        print("\n[P5] 不是旧稿")


        chk("含 §9 结论与展望", "## 9　结论与展望" in t)


        chk("含参考文献标记区", "<!-- REFS:BEGIN" in t)


        chk("含英文标题", "**English title**" in t)


        chk("含关键词与声明块", "**关键词**" in t and "## 声明" in t)


    if (OUT / "tables.md").exists():


        tb = (OUT / "tables.md").read_text(encoding="utf-8")


        sec5 = tb[tb.find("表 5　判据逐条结算"):] if "表 5　判据逐条结算" in tb else ""


        rows5 = [ln for ln in sec5.split("\n") if re.match(r"^\| \d+ \|", ln)]


        n_ok = len([ln for ln in rows5 if "✅" in ln])   # 结果列含 ✅ 即计入（第 1 条带事后补立注记）


        # 不硬写行数：与源表标题对账（标题写了共 Z 行，就必须真有 Z 行、且预注册+事后=Z）


        import re as _re


        m5 = _re.search(r"预注册 (\d+) 条 \+ 事后登记 (\d+) 条，共 (\d+) 行", sec5)


        chk("表 5 标题计数与实际行数自洽",


            bool(m5) and int(m5.group(3)) == len(rows5)


            and int(m5.group(1)) + int(m5.group(2)) == len(rows5),


            "标题 %s、实数 %d 行" % (m5.groups() if m5 else "缺失", len(rows5)))


        chk("表 5 ✅ 行 = 2（通过的两条：主效应 + P163）", n_ok == 2, "✅ 行 %d" % n_ok)


        chk("包内表 5 与源表行数一致", len(rows5) == T_TOT, "包内 %d、源表 %d" % (len(rows5), T_TOT))





    print("\n[P6] 占位符登记")


    if (OUT / "PLACEHOLDERS.md").exists():


        ph = (OUT / "PLACEHOLDERS.md").read_text(encoding="utf-8")


        left = [k for k in PLACEHOLDERS if k in ph]


        chk("全部占位符已登记", len(left) == len(PLACEHOLDERS), "%d / %d" % (len(left), len(PLACEHOLDERS)))


        chk("明确写了「否则不要上传」", "否则不要上传" in ph)


    else:


        chk("PLACEHOLDERS.md 存在", False)





    print("\n[P7] 包内链接")


    if (OUT / "main.md").exists():


        t = (OUT / "main.md").read_text(encoding="utf-8")


        links = set(re.findall(r"\]\((appendix[^)]*\.md)\)", t))


        dead = [x for x in links if not (OUT / x).exists()]


        chk("附录链接指向包内真实文件", links and not dead, "链接 %s，死链 %s" % (sorted(links), dead))





    print("\n[P8] 生成物与常量同步（防「改生成物、被 rebuild 覆盖」）")


    import tempfile


    gen = ["zenodo_metadata.json", "zenodo_deposit_payload.json", "README_复现.md",


           "PLACEHOLDERS.md", "md5.txt"]


    try:


        with tempfile.TemporaryDirectory() as td:


            tmp = Path(td)


            buf = io.StringIO()


            with contextlib.redirect_stdout(buf):


                build(tmp)


                build(tmp)      # 第二遍：PLACEHOLDERS 的「出现位置」列会扫到自身，需与包内同态


            diff = [n for n in gen


                    if not (tmp / n).exists() or (tmp / n).read_bytes() != (OUT / n).read_bytes()]


        chk("生成物与当前常量逐字节一致", not diff, "不一致 %s" % diff)


    except Exception as e:      # 生成失败本身也是失败


        chk("临时目录 rebuild 成功", False, repr(e)[:80])





    print("\n=== 结果：%d 项失败 ===" % len(fails))


    return 0 if not fails else 1








def main() -> int:


    if "--check" not in sys.argv:


        build()


    return check()








if __name__ == "__main__":


    raise SystemExit(main())


