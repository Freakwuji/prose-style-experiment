# -*- coding: utf-8 -*-
"""稿件结构自检（goal 判据 1 的机器闸门）。

检查项：
  S1 参考文献标记区存在，条数 ≥12，且与 code/qq_refs_check.py 的 CURATED 条数一致
  S2 每条文献都有「作者 (年). 题名. 出处/URL」，且带 https:// 链接
  S3 docs/literature.json 里的文献 id 与文献区一一对应（没有「引了但没核」的条目）
  S4 英文标题存在；英文摘要存在且 ≤250 词
  S5 §9 结论与展望存在且 ≤400 非空白字符；展望里点名 plans/480b 与「支撑结构」
  S6 §1 贡献列表存在且为 3 条，每条都指向表/节（含「表」或「§」）
  S7 results/qq_refs_verify.json 存在且 unresolved == 0

退出码 0 全过；1 有失败项。
用法：python -X utf8 code/qq_paper_struct_check.py
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
from qq_refs_check import CURATED  # noqa: E402

MAIN = ROOT / "paper" / "B线" / "main.md"
LIT = ROOT / "docs" / "literature.json"
VER = ROOT / "results" / "qq_refs_verify.json"

fails = []


def chk(name, cond, detail=""):
    print(("  ✅ " if cond else "  ❌ ") + name + (("　— " + detail) if detail else ""))
    if not cond:
        fails.append(name)


def main() -> int:
    t = MAIN.read_text(encoding="utf-8")

    print("\n[S1] 参考文献区")
    m = re.search(r"<!-- REFS:BEGIN.*?(<!-- REFS:END -->)", t, re.S)
    chk("标记区存在", bool(m))
    refs = re.findall(r"^\[(\d+)\] .+$", m.group(0), re.M) if m else []
    chk("条数 ≥12", len(refs) >= 12, "%d 条" % len(refs))
    chk("条数与核验清单一致", len(refs) == len(CURATED), "%d / %d" % (len(refs), len(CURATED)))

    print("\n[S2] 每条格式与链接")
    lines = re.findall(r"^\[\d+\] .+$", m.group(0), re.M) if m else []
    bad_fmt = [ln[:40] for ln in lines if not re.search(r"\(\d{4}\)\.", ln)]
    bad_url = [ln[:40] for ln in lines if "https://" not in ln]
    chk("每条含「(年).」", not bad_fmt, "问题条目 %d" % len(bad_fmt))
    chk("每条含 https 链接", not bad_url, "缺链接 %d" % len(bad_url))

    print("\n[S3] 与 literature.json 对应")
    lit = {}
    for e in json.loads(LIT.read_text(encoding="utf-8")):
        lit[e["id"]] = e
        if e["id"].startswith("doi:"):
            lit[e["id"][4:]] = e
    orphan = [k for k in CURATED if (k[4:] if k.startswith("doi:") else k) not in lit and k not in lit]
    chk("每条都能在 literature.json 找到登记", not orphan, "缺登记 %d" % len(orphan))

    print("\n[S4] 英文标题与摘要")
    chk("英文标题存在", "**English title**" in t)
    am = re.search(r"\*\*Abstract\.\*\*(.*?)(?:\n\n|\n---)", t, re.S)
    chk("英文摘要存在", bool(am))
    if am:
        w = len(re.findall(r"[A-Za-z][A-Za-z'\-]*", am.group(1)))
        chk("英文摘要 ≤250 词", w <= 250, "%d 词" % w)

    print("\n[S5] §9 结论与展望")
    s9 = re.search(r"## 9　结论与展望\n(.*?)(?:\n---|\n## )", t, re.S)
    chk("§9 存在", bool(s9))
    if s9:
        cnt = len(re.sub(r"\s", "", s9.group(1)))
        chk("§9 ≤400 非空白字符", cnt <= 400, "%d" % cnt)
        chk("§9 点名 plans/480b", "plans/480b" in s9.group(1))
        chk("§9 点名只动支撑结构的操纵", "只动支撑结构" in s9.group(1))

    print("\n[S6] §1 贡献列表")
    cm = re.search(r"\*\*本文贡献（三条，每条都指向具体表／节）\*\*\n\n((?:\d\. .*\n(?:.*\n)*?)+?)\n", t)
    chk("贡献列表存在", bool(cm))
    if cm:
        items = re.findall(r"^\d\. \*\*.+?\*\*", cm.group(1), re.M)
        chk("恰为 3 条", len(items) == 3, "%d 条" % len(items))
        chk("每条指向表或节", cm.group(1).count("表") >= 3 and "§" in cm.group(1))

    print("\n[S7] 文献核验结果")
    if VER.exists():
        s = json.loads(VER.read_text(encoding="utf-8"))["summary"]
        chk("results/qq_refs_verify.json 存在且 unresolved=0", s.get("unresolved") == 0,
            "ok %d / n %d" % (s.get("ok"), s.get("n")))
    else:
        chk("results/qq_refs_verify.json 存在", False, "先跑 code/qq_refs_check.py")

    # ── 判据 3：两页外审摘要 ──
    print("\n[S8] 两页外审摘要")
    WJ = ROOT / "docs" / "外审摘要-两页.md"
    chk("docs/外审摘要-两页.md 存在", WJ.exists())
    if WJ.exists():
        wt = WJ.read_text(encoding="utf-8")
        c = len(re.sub(r"\s", "", wt))
        chk("篇幅 ≤ 两页代理（≤3200 非空白字符）", c <= 3200, "%d" % c)
        claims = re.findall(r"^\| \d \| ", wt, re.M)
        chk("可主张条目 = 6 条", len(claims) == 6, "%d" % len(claims))
        chk("每条主张都带两个 CI 表头", "篇聚类 95%CI" in wt and "双向聚类 95%CI" in wt)
        chk("有「不能主张」清单 ≥10 条", wt.count("\n1. ") >= 1 and len(re.findall(r"^\d+\. ", wt, re.M)) >= 10,
            "%d 条编号" % len(re.findall(r"^\d+\. ", wt, re.M)))
        chk("有复现三步", "复现三步" in wt and "qq_recompute_all.py" in wt and "check_paper.py" in wt)
        lm = re.search(r"## 四、八条局限(.*?)(?:\n## |\Z)", wt, re.S)
        chk("有八条局限且恰 8 条", bool(lm) and len(re.findall(r"^\d+\. ", lm.group(1), re.M)) == 8,
            "%d 条" % (len(re.findall(r"^\d+\. ", lm.group(1), re.M)) if lm else -1))

    # ── 判据 4a：cover letter ≤600 词 ──
    print("\n[S9] cover letter")
    CL = ROOT / "docs" / "cover-letter.md"
    chk("docs/cover-letter.md 存在", CL.exists())
    if CL.exists():
        ct = CL.read_text(encoding="utf-8")
        body = ct.split("\n---\n")[1] if ct.count("\n---\n") >= 1 else ct
        w = len(re.findall(r"[A-Za-z][A-Za-z'\-]*", body))
        chk("英文主体 ≤600 词", w <= 600, "%d 词" % w)
        chk("含「为何不是增量」", "not an incremental" in ct or "Why it is not" in ct)
        chk("含数据与代码可得性声明", "Data and code availability" in ct)
        chk("占位符已显式标为必改", "[REPO_URL]" in ct and "占位符" in ct)

    # ── 判据 4b：rebuttal ≥12 条，每条四段 ──
    print("\n[S10] rebuttal 预案")
    RB = ROOT / "docs" / "rebuttal预案.md"
    chk("docs/rebuttal预案.md 存在", RB.exists())
    if RB.exists():
        rt = RB.read_text(encoding="utf-8")
        items = re.findall(r"^## R(\d+) ", rt, re.M)
        chk("条数 ≥12", len(items) >= 12, "%d 条" % len(items))
        blocks = re.split(r"^## R\d+ ", rt, flags=re.M)[1:]
        need = ("**攻击原话**", "**我们的证据位置**", "**可承认的边界**", "**不接受的部分**")
        missing = [b.split("\n")[0][:24] for b in blocks if not all(k in b for k in need)]
        chk("每条都含四段（攻击/证据/可承认/不接受）", not missing,
            "缺段条目 %d" % len(missing))

    print("\n=== 结果：%d 项失败 ===" % len(fails))
    return 0 if not fails else 1


if __name__ == "__main__":
    raise SystemExit(main())
