# -*- coding: utf-8 -*-
"""预印本材料包生成器 + 自检（goal 判据 5）。

一键生成 `preprint/` ：
    main.md            论文正文（含英文标题/摘要、§9、参考文献）
    tables.md          表 1–5（脚本渲染，禁止手改）
    appendix.md        P163 附录（全 120 篇逐篇表 + 频次表）
    fig1_forest.png    主图
    fig1_forest.txt    主图数值（可复算）
    zenodo_metadata.json   Zenodo 著录项
    README_复现.md      三步复现
    md5.txt            校验和（对上面每个文件）
    PLACEHOLDERS.md    上传前必须替换的占位符清单

自检（`--check`，默认也跑一次）：
  P1 文件齐全（9 个）
  P2 md5 与源一致、且 md5.txt 自身覆盖全部 8 个内容文件
  P3 metadata 必填字段非空（title / upload_type / publication_date / creators[].name / description /
     keywords / license / related_doi）
  P4 摘要字数：英文 ≤250 词；中文摘要存在
  P5 正文 §9 / 参考文献标记区 / 表 5 计数行 存在（防止拿旧稿打包）
  P6 占位符清单完整（[AUTHOR_NAME]、[REPO_URL] 等仍有未填项时必须登记）

退出码 0 全过；1 有失败项。
用法：
    python -X utf8 code/qq_preprint_pack.py          # 生成 + 自检
    python -X utf8 code/qq_preprint_pack.py --check  # 只自检
"""
from __future__ import annotations

import hashlib
import json
import re
import shutil
import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PAPER = ROOT / "paper" / "B线"
OUT = ROOT / "preprint"

CONTENT = {
    "main.md": PAPER / "main.md",
    "tables.md": PAPER / "tables.md",
    "appendix.md": PAPER / "appendix_p163_replacements.md",
    "fig1_forest.png": PAPER / "fig1_forest.png",
    "fig1_forest.txt": PAPER / "fig1_forest.txt",
}

META = {
    "title": "禁比喻（连带改写）让机器文本更好认？——单一 flash 级判官上，套话化喻体给出同窗集内读数最大的效应",
    "title_en": "Banning Metaphor (and Its Bundled Rewrites) Makes Machine Text Easier to Spot: "
                "On a Single Flash-Class Judge, Stock-Phrase Vehicles Yield the Largest Within-Window Effect",
    "upload_type": "publication",
    "publication_type": "preprint",
    "publication_date": "2026-12-09",
    "creators": [{"name": "[AUTHOR_NAME]", "affiliation": "[AFFILIATION]"}],
    "description": "在中文科幻短篇上用 2AFC 判定问一个可证伪的问题：比喻密度（C 轴）的变化会不会改变 LLM 判官的"
                   "识破率。8 批 19 200 次判定；主效应 +0.0911；同窗集内读数最大的是把喻体换成通用套话（+0.1317）。"
                   "20 条预注册判据中 13 条未过，逐条披露。单判官、无等强度对照臂、最强臂为复合操纵，均在正文与"
                   "本著录项中限定。",
    "keywords": ["machine-generated text detection", "LLM-as-judge", "2AFC", "metaphor",
                 "stylometry", "reproducibility", "pre-registration"],
    "license": "CC-BY-4.0",
    "related_doi": "10.5281/zenodo.18735463",
    "related_relation": "references",
    "related_note": "Richard Quinn (2026) 的构念对照对象；本文与其只主张「方向一致」，构念等价性未检验（正文 §4）。",
    "language": "zho",
    "notes": "本预印本不主张跨判官稳健性、不主张 C 的独立贡献可识别、不主张「支撑结构的因果效应」。",
}

PLACEHOLDERS = {
    "[AUTHOR_NAME]": "作者真实姓名（必填，Zenodo 会公开）",
    "[AFFILIATION]": "作者单位（必填）",
    "[REPO_URL]": "代码仓库地址（cover letter 与 README 各一处）",
    "[TAG]": "仓库 tag/commit（预印本与代码版本必须绑定）",
}

README = """# README · 复现（B 线·判官侧预印本包）

本目录是论文的一次性快照。**所有数字都能从 `results/*.json` 的逐次判定记录重算**，不需要联系我们。

## 三步复现

```bash
# 1) 跨进程一致性：派生量可复现（最快的一道闸）
python -X utf8 code/qq_repro_check.py feat

# 2) 从逐次判定原始记录重算 Δ 与两种 95%CI（篇聚类 / 双向聚类，n_boot=8000, seed=0）
python -X utf8 code/qq_recompute_all.py     # 产出 results/ci_canonical.json

# 3) 正文每个数字必须能在 results/*.json 找到（13 项，含表 5 的 2 ✅/13 ❌/5 其他 计数）
python -X utf8 code/check_paper.py
```

## 包内文件

| 文件 | 内容 | 是否脚本生成 |
|---|---|---|
| `main.md` | 正文（英文标题/摘要、§9 结论与展望、参考文献 17 条） | 否（正文手写，数字受 `check_paper.py` 约束） |
| `tables.md` | 表 1–5 | **是**（`code/qq_paper_tables.py`，禁手改） |
| `appendix.md` | P163 附录：全 120 篇逐篇表 + 改写项频次表 + 口径警告 | **是**（`code/qq_p163_examples.py`） |
| `fig1_forest.png` / `.txt` | 主图与其数值 | **是**（`code/qq_fig_forest.py`） |
| `zenodo_metadata.json` | 著录项 | **是**（`code/qq_preprint_pack.py`） |
| `md5.txt` | 上面每个文件的校验和 | **是** |
| `PLACEHOLDERS.md` | 上传前必须替换的占位符 | **是** |

## 原始记录在哪

- 主批八档：`results/qq_p153_rank5.json`、`qq_p154_items20.json`、`qq_p155_xauthor.json`、`qq_p158_abs.json`、
  `qq_p159_abs.json`、`qq_p161_abs.json`、`qq_p162_abs.json`、`qq_p163_abs.json`（19 200 次判定）
- 附加：`qq_p151_xmodel_qwenflash.json`（240）、`qq_p157_2afc.json`（240）、`qq_p165_pilot_qwenflash.json`（600）
- 每条记录含批/族/篇/条件/顺序（MH/HM）/窗/所选项

## 不随包分发的东西

人类参照片段因版权**不再分发原文**，只发派生量与指纹（`results/sample_sha256.json`）。若需核对特定条目，
可在同版本文本上复算七轴指纹后比对。

## 边界（读之前先看）

单判官（`deepseek-flash`）；无跨判官稳健性；**无等强度对照臂** ⇒ C 的独立贡献不可识别；
最强臂（P163）是**复合操纵**（喻体通用化 ＋ 不可分离的语义贴切度下降）⇒ 只写「套话化喻体的效应」。
完整清单见正文 §6（12 条局限）与 §8（能主张/不能主张逐条）。
"""


def md5(path: Path) -> str:
    h = hashlib.md5()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 16), b""):
            h.update(chunk)
    return h.hexdigest()


def build() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    for name, src in CONTENT.items():
        if not src.exists():
            raise SystemExit("缺源文件：" + str(src))
        shutil.copy2(src, OUT / name)
    (OUT / "zenodo_metadata.json").write_text(
        json.dumps(META, ensure_ascii=False, indent=1), encoding="utf-8")
    (OUT / "README_复现.md").write_text(README, encoding="utf-8")
    lines = ["# 上传前必须替换（否则不要上传）", "",
             "| 占位符 | 说明 | 出现位置 |", "|---|---|---|"]
    for k, v in PLACEHOLDERS.items():
        where = []
        scan = [f for f in sorted(OUT.iterdir()) if f.is_file()]
        scan += [ROOT / "docs" / "cover-letter.md", ROOT / "docs" / "投稿清单.md"]
        for f in scan:
            if not f.exists():
                continue
            try:
                if k in f.read_text(encoding="utf-8"):
                    where.append(f.name if f.parent == OUT else "docs/" + f.name)
            except Exception:
                pass
        lines.append("| `%s` | %s | %s |" % (k, v, "、".join(where) or "—"))
    (OUT / "PLACEHOLDERS.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    checks = ["# md5 校验和（由 code/qq_preprint_pack.py 生成）", ""]
    for f in sorted(OUT.iterdir()):
        if f.is_file() and f.name != "md5.txt":
            checks.append("%s  %s" % (md5(f), f.name))
    (OUT / "md5.txt").write_text("\n".join(checks) + "\n", encoding="utf-8")
    print("已生成 %s（%d 个内容文件 + metadata/README/md5/PLACEHOLDERS）"
          % (OUT, len(CONTENT)))


def check() -> int:
    fails = []

    def chk(name, cond, detail=""):
        print(("  ✅ " if cond else "  ❌ ") + name + (("　— " + detail) if detail else ""))
        if not cond:
            fails.append(name)

    print("\n[P1] 文件齐全")
    need = list(CONTENT) + ["zenodo_metadata.json", "README_复现.md", "md5.txt", "PLACEHOLDERS.md"]
    missing = [n for n in need if not (OUT / n).exists()]
    chk("9 个文件齐全", not missing, "缺 %s" % missing if missing else "%d 个" % len(need))

    print("\n[P2] 校验和")
    if (OUT / "md5.txt").exists():
        rows = [ln.split("  ", 1) for ln in (OUT / "md5.txt").read_text(encoding="utf-8").split("\n")
                if ln and not ln.startswith("#")]
        bad = [(h, n) for h, n in rows if not (OUT / n).exists() or md5(OUT / n) != h]
        covered = {n for _, n in rows}
        chk("md5 与文件内容一致", not bad, "不符 %d 个" % len(bad))
        chk("md5.txt 覆盖全部内容文件", set(CONTENT) <= covered, "缺 %s" % sorted(set(CONTENT) - covered))

    print("\n[P3] 著录项必填")
    if (OUT / "zenodo_metadata.json").exists():
        m = json.loads((OUT / "zenodo_metadata.json").read_text(encoding="utf-8"))
        req = ["title", "upload_type", "publication_date", "creators", "description", "keywords",
               "license", "related_doi"]
        empty = [k for k in req if not m.get(k)]
        chk("必填字段非空", not empty, "空 %s" % empty if empty else "、".join(req))
        chk("license = CC-BY-4.0", m.get("license") == "CC-BY-4.0")
        chk("creators 至少 1 人且含 name", bool(m.get("creators")) and all("name" in c for c in m["creators"]))
    else:
        chk("zenodo_metadata.json 存在", False)

    print("\n[P4] 摘要字数")
    if (OUT / "main.md").exists():
        t = (OUT / "main.md").read_text(encoding="utf-8")
        am = re.search(r"\*\*Abstract\.\*\*(.*?)(?:\n\n|\n---)", t, re.S)
        w = len(re.findall(r"[A-Za-z][A-Za-z'\-]*", am.group(1))) if am else 0
        chk("英文摘要 ≤250 词", 0 < w <= 250, "%d 词" % w)
        chk("中文摘要存在", "## 摘要" in t)

        print("\n[P5] 不是旧稿")
        chk("含 §9 结论与展望", "## 9　结论与展望" in t)
        chk("含参考文献标记区", "<!-- REFS:BEGIN" in t)
        chk("含英文标题", "**English title**" in t)
    if (OUT / "tables.md").exists():
        tb = (OUT / "tables.md").read_text(encoding="utf-8")
        sec5 = tb[tb.find("表 5　判据逐条结算"):] if "表 5　判据逐条结算" in tb else ""
        rows5 = [ln for ln in sec5.split("\n") if re.match(r"^\| \d+ \|", ln)]
        chk("表 5 为 20 行且 ✅ ≥2", len(rows5) == 20 and sec5.count("✅") >= 2,
            "行数 %d、✅ %d" % (len(rows5), sec5.count("✅")))

    print("\n[P6] 占位符登记")
    if (OUT / "PLACEHOLDERS.md").exists():
        ph = (OUT / "PLACEHOLDERS.md").read_text(encoding="utf-8")
        left = [k for k in PLACEHOLDERS if k in ph]   # 只查名字是否登记，不依赖反引号样式
        chk("全部占位符已登记", len(left) == len(PLACEHOLDERS), "%d / %d" % (len(left), len(PLACEHOLDERS)))
        chk("明确写了「否则不要上传」", "否则不要上传" in ph)
    else:
        chk("PLACEHOLDERS.md 存在", False)

    print("\n=== 结果：%d 项失败 ===" % len(fails))
    return 0 if not fails else 1


def main() -> int:
    if "--check" not in sys.argv:
        build()
    return check()


if __name__ == "__main__":
    raise SystemExit(main())
