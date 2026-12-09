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
        w = len(am.group(1).split())     # 空格分词口径：数字、公式、引号内词一并计入（比字母词更严）
        chk("英文摘要 ≤250 词（空格分词）", w <= 250, "%d 词" % w)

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
        body = ct.split("## 中文对照")[0]        # 中文对照属内部核对，不计入投稿信词数
        w = len(body.split())
        chk("英文主体 ≤600 词（空格分词）", w <= 600, "%d 词" % w)
        chk("含「为何不是增量」", "not an incremental" in ct or "Why it is not" in ct)
        chk("含数据与代码可得性声明", "Data and code availability" in ct)
        chk("占位符已显式标为必改", "[REPO_URL]" in ct and "占位符" in ct)
        chk("含「为什么重要」（stakes）", "Why it matters" in ct)
        chk("含预印本披露", "preprint" in ct)
        chk("含未一稿多投声明", "not under consideration" in ct)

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

    # ── 判据 7 附加：悬空路径（引用必须真的存在） ──
    print("\n[S11] 新增材料引用的路径真的存在")
    import os

    docs = [MAIN, ROOT / "docs" / "外审摘要-两页.md", ROOT / "docs" / "rebuttal预案.md",
            ROOT / "docs" / "cover-letter.md", ROOT / "docs" / "待批实验清单.md"]
    pat = re.compile(r"`([A-Za-z_][\w./\-]*\.(?:py|json|md|png|txt))`")
    missing = {}
    for f in docs:
        if not f.exists():
            continue
        _txt = f.read_text(encoding="utf-8")
        for tok in sorted(set(pat.findall(_txt))):
            if "*" in tok or "[" in tok:
                continue
            if os.path.exists(tok):
                continue
            if any(os.path.exists(os.path.join(d, tok))
                   for d in ("code", "results", "docs", "paper/B线", "plans", "preprint")):
                continue
            if os.path.exists(os.path.join("paper", "B线", tok)) or os.path.exists(os.path.join("preprint", tok)):
                continue
            missing.setdefault(f.name, []).append(tok)
    chk("无悬空路径引用", not missing,
        "缺 %d 处" % sum(len(v) for v in missing.values()) if missing else "%d 个文件已扫" % len(docs))

    # ── §6 条目引用必须指向真实条目 ──
    print("\n[S12] 「§6 第 N 条」引用有效")
    _tm = MAIN.read_text(encoding="utf-8")   # S11 的循环把 t 覆盖了，这里重新取正文
    sec6 = _tm.split("## 6　局限")[1].split("## 7　复现")[0] if "## 6　局限" in _tm else ""
    n_items = len(re.findall(r"^\d+\. \*\*", sec6, re.M))
    cited = set()
    for f in docs:
        if f.exists():
            cited |= {int(x) for x in re.findall(r"§6 第 (\d+) 条", f.read_text(encoding="utf-8"))}
    # 条数**不硬写**（今天已第三次被过期计数反咬）：只要求编号从 1 起连续无缺号
    _nums = [int(x) for x in re.findall(r"^(\d+)\. \*\*", sec6, re.M)]
    chk("§6 编号从 1 起连续无缺号", bool(_nums) and _nums == list(range(1, len(_nums) + 1)),
        "%d 条：%d…%d" % (len(_nums), _nums[0], _nums[-1]) if _nums else "空")
    n_items = len(_nums)
    chk("所有被引条目号 ≤ 12 且 ≥1", bool(cited) and max(cited) <= n_items and min(cited) >= 1,
        "被引 %s" % sorted(cited))

    # ── 判据 5 附加：Zenodo 著录项合法性 ──
    print("\n[S13] Zenodo 著录项（合法性，不只是非空）")
    ZM = ROOT / "preprint" / "zenodo_metadata.json"
    ZP = ROOT / "preprint" / "zenodo_deposit_payload.json"
    chk("两个 JSON 都在", ZM.exists() and ZP.exists())
    if ZM.exists() and ZP.exists():
        m = json.loads(ZM.read_text(encoding="utf-8"))
        pay = json.loads(ZP.read_text(encoding="utf-8")).get("metadata", {})
        chk("access_right = open", m.get("access_right") == "open")
        chk("version 非空", bool(m.get("version")))
        chk('license 两面一致（CC-BY-4.0 / cc-by-4.0）',
            m.get("license") == "CC-BY-4.0" and m.get("license_id") == "cc-by-4.0"
            and pay.get("license") == "cc-by-4.0")
        ri = m.get("related_identifiers") or []
        chk("related_identifiers 为对象数组", bool(ri) and all(
            isinstance(x, dict) and x.get("identifier") and x.get("relation") for x in ri), "%d 条" % len(ri))
        legal = {"title", "upload_type", "publication_type", "publication_date", "creators", "description",
                 "keywords", "access_right", "version", "license", "related_identifiers", "language", "notes"}
        chk("payload 无非法字段", not (set(pay) - legal), "多出 %s" % sorted(set(pay) - legal))
        chk("人读版的非 API 键已声明", bool(m.get("_api_field_note")))

    # ── 正文 §7.1 的冻结时间必须等于产物字段 ──
    print("\n[S14] §7.1 指纹时间戳")
    sha = ROOT / "results" / "sample_sha256.json"
    if sha.exists():
        fz = json.loads(sha.read_text(encoding="utf-8")).get("frozen_at", "")
        chk("正文已引用的 frozen_at 与 JSON 一致", bool(fz) and fz in _tm, "JSON = %s" % fz)
        chk("正文不再出现旧时间戳", "2026-12-08T16:59:10" not in _tm)

    # ── 两页摘要：元信息 / 四问 / P165 例外 ──
    print("\n[S15] 两页摘要")
    WS = ROOT / "docs" / "外审摘要-两页.md"
    if WS.exists():
        w = WS.read_text(encoding="utf-8")
        chk("含稿件元信息段", "## 〇、稿件" in w)
        chk("含「请打这四处」", "请打这四处" in w)
        chk("标了 P165 不在 canonical", "唯一例外是门控批 P165" in w)
        # 自报的中文条数必须等于 §6 实数（原来硬写"十二条"，加一条局限就反咬）
        def _cn(k):
            u = "零一二三四五六七八九"
            return (u[k] if k < 10 else "十" if k == 10 else
                    "十" + u[k % 10] if k < 20 else u[k // 10] + "十" + (u[k % 10] if k % 10 else ""))
        chk("两页摘要自报的局限条数 = §6 实数", ("§6 %s条的摘录" % _cn(n_items)) in w,
            "§6 实为 %d 条（中文序数「%s条」）" % (n_items, _cn(n_items)))
        _am = re.search(r"\*\*Abstract\.\*\*(.*?)(?=\n\n)", _tm, re.S)
        _em = re.search(r"英文题摘 \*\*(\d+) 词\*\*", w)
        _real = len(_am.group(1).split()) if _am else -1
        chk("两页自报词数 = 实测（自报数易与仪器差 1）",
            bool(_em) and int(_em.group(1)) == _real,
            "自报 %s / 实测 %d" % (_em.group(1) if _em else "?", _real))

    print("\n=== 结果：%d 项失败 ===" % len(fails))
    return 0 if not fails else 1


if __name__ == "__main__":
    raise SystemExit(main())
