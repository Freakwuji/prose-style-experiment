# -*- coding: utf-8 -*-
"""`plans/402`：预注册 lint——六条纪律的可执行检查。

用法：
  python -X utf8 code/qa_lint_criteria.py                 # 扫 plans/ 下全部含「判据」的文件
  python -X utf8 code/qa_lint_criteria.py plans/395-*.md  # 扫指定文件
  python -X utf8 code/qa_lint_criteria.py --selftest      # 用已知缺陷文件反向验证

退出码：有 ERROR 级 ⇒ 2；只有 WARN ⇒ 0。
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
PLANS = ROOT / "plans"

CRIT = re.compile(r"(判据|^\s*\*\*J\d|^> \*\*J\d|\*\*J\d（)")
AUC = re.compile(r"AUC")
SYM = re.compile(r"对称|方向无关")
RAW = re.compile(r"原始\s*AUC|raw")
CENTER = re.compile(r"中位")
MEAN = re.compile(r"(?<!中)均值|\b均\b|平均")
MERGE = re.compile(r"合并|汇总|pooled")
LAYER = re.compile(r"箱|层|加权|配对|分位")
CTRL = re.compile(r"对照|控制组|基线|匹配|配对|baseline")
COV = re.compile(r"长度匹配|匹配|协变量|同一长度|等长")
EXTREME = re.compile(r"最大值|上限|最高|max|极限|最多|封顶|极值|天花板")
ZERO = re.compile(r"未能证明|不能证明")


def lineno_hits(lines, pat):
    return [i + 1 for i, s in enumerate(lines) if pat.search(s)]


def lint(path: Path):
    full = path.read_text(encoding="utf-8-sig", errors="replace")
    # 只看**预注册部分**：结果段会引入「均值」等词，掩盖预注册里的口径缺陷（`395` 就是如此）
    cut = full.find("# 结果")
    text = full if cut < 0 else full[:cut]
    lines = text.splitlines()
    crit = [i for i, s in enumerate(lines) if CRIT.search(s)]
    errs, warns = [], []
    if not crit:
        return [], []

    # ① 判据里出现「中位」⇒ 必须在同一行把它与比较对象的估计量对齐（`395` 的 J1 就是没对齐）
    for i in crit:
        block = lines[i:i + 3]
        s = " ".join(block)
        group = re.search(r"(人类|机器|高分|低分|作者|参照|基组|两组)", s)
        if CENTER.search(s) and group and not re.search(r"(同为?中位|也是中位|都是中位|中位差)", s):
            warns.append(("① 口径", "L%d 判据含「中位」但未写明比较对象也是中位" % (i + 1)))

    # ② 合并数未说明合的是哪一层
    for n in lineno_hits(lines, MERGE):
        seg = " ".join(lines[max(0, n - 3):n + 2])
        if not LAYER.search(seg):
            warns.append(("② 合并层", "L%d 出现「合并/汇总」但邻近无「箱/层/加权/配对」" % n))

    # ③ 无对照组
    if not CTRL.search(text):
        warns.append(("③ 对照", "全文无「对照/控制组/基线」"))

    # ④ 组间比较未提协变量控制
    if re.search(r"(两组|高分组|低分组|对比)", text) and not COV.search(text):
        warns.append(("④ 协变量", "有组间比较但未出现「长度匹配/协变量」"))

    # ⑤ 中位当极值用（窗口 ±6 行：+1 召回、+1 假阳，实测后取宽版——WARN 级宁多提示）
    for n in lineno_hits(lines, EXTREME):
        seg = " ".join(lines[max(0, n - 6):n + 2])
        if CENTER.search(seg):
            warns.append(("⑤ 中位当极值", "L%d 「中位」与「最大/上限」出现在同一段" % n))

    # ⑥ AUC 未写原始/对称（ERROR）
    if AUC.search(text):
        if not (SYM.search(text) or RAW.search(text)):
            errs.append(("⑥ AUC 口径", "出现 AUC 但全文未写「原始」或「对称」"))
        elif CRIT.search(text) and not SYM.search(text):
            warns.append(("⑥ AUC 口径", "判据涉及 AUC 但未提「对称/方向无关」（默认应按对称判）"))

    # ⑦ 零结果措辞
    if not ZERO.search(text):
        warns.append(("⑦ 零结果", "全文无「未能证明」，零结果时可能写成「不存在」"))

    # ⑧（R1）全文只用一种中心统计量却做组间比较（中位/均值须同行给证据）
    has_c, has_m = bool(CENTER.search(text)), bool(MEAN.search(text))
    if has_c != has_m:
        for i in crit:
            s = lines[i]
            if re.search(r"(高于|低于|大于|小于|超过|更接近)", s) and re.search(r"\d", s):
                warns.append(("⑧ 中心统计量同行",
                              "L%d 判据做比较但全文只用「%s」，另一种中心统计量从未出现"
                              % (i + 1, "中位" if has_c else "均值")))
                break

    # ⑨（R8）达标类指标的方差分解未说明做在 0/1 上
    if re.search(r"(标准差|\bSD\b|σ|方差|分解)", text) and \
       re.search(r"(达标|通过率|合格率|严格率|干净稿率|命中率)", text) and \
       not re.search(r"(0/1|二分|指示变量|哑变量|比例口径|门线口径)", text):
        warns.append(("⑨ 达标类做 0/1 分解", "出现达标率与方差/分解，但未写明做在「0/1」上"))

    return errs, warns


def report(files):
    tot_e = tot_w = 0
    for p in files:
        e, w = lint(p)
        if not (e or w):
            continue
        print("\n%s" % p.name)
        for tag, msg in e:
            print("  ERROR  %s  %s" % (tag, msg))
        for tag, msg in w:
            print("  WARN   %s  %s" % (tag, msg))
        tot_e += len(e)
        tot_w += len(w)
    print("\n合计 ERROR %d、WARN %d（扫描 %d 个文件）" % (tot_e, tot_w, len(files)))
    return 2 if tot_e else 0


def selftest():
    """已知缺陷反向验证：lint 必须抓到 395/399/401，且不误报 392；另加 ⑧⑨ 的合成用例。"""
    import tempfile
    cases = [
        ("395", "plans/395-预注册-人类兼得是否只在开篇窗口成立-2026-12-07.md", True),
        ("399", "plans/399-最后两类断言-方向无关重判与分箱AUC-2026-12-07.md", False),
        ("401", "plans/401-预注册-作者聚类后的不确定性-2026-12-07.md", True),
        ("392", "plans/392-预注册确认批-高edge_cv文档的Bc与S1代价-2026-12-07.md", False),
    ]
    ok = 0
    for tag, rel, should in cases:
        p = ROOT / rel
        if not p.exists():
            print("  %-4s 文件缺失，跳过" % tag)
            continue
        e, w = lint(p)
        got = bool(e or w)
        good = got == should
        ok += good
        print("  %-4s 期望%s 实得%s  (ERROR %d / WARN %d)  %s"
              % (tag, "命中" if should else "干净", "命中" if got else "干净",
                 len(e), len(w), "PASS" if good else "**自检失败**"))
        for t, m in e + w:
            print("        - %s %s" % (t, m))

    # ⑧⑨ 合成用例（规则级单测，不依赖历史文件）
    syn = {
        "⑧ 该命中": ("判据：机器中位 0.42 高于人类 0.38。\n对照组：人类。\n未能证明\n", True),
        "⑧ 该干净": ("判据：机器中位 0.42、均值 0.45，高于人类中位 0.38、均值 0.40（同为中位比较）。\n对照组：人类。\n未能证明\n", False),
        "⑨ 该命中": ("判据：严格率高于基线。用方差分解估题面贡献。\n对照组：基线。\n未能证明\n", True),
        "⑨ 该干净": ("判据：严格率高于基线，方差分解做在 0/1 指示变量上。\n对照组：基线。\n未能证明\n", False),
    }
    for name, (body, should) in syn.items():
        with tempfile.NamedTemporaryFile("w", suffix=".md", delete=False, encoding="utf-8") as f:
            f.write(body)
            tmp = Path(f.name)
        try:
            e, w = lint(tmp)
            got = bool(e or w)
        finally:
            tmp.unlink(missing_ok=True)
        good = got == should
        ok += good
        print("  %-8s 期望%s 实得%s  %s" % (name, "命中" if should else "干净",
                                            "命中" if got else "干净", "PASS" if good else "**自检失败**"))
    print("\n自检 %d/%d" % (ok, len(cases) + len(syn)))
    return 0 if ok == len(cases) + len(syn) else 2


def main() -> int:
    argv = [a for a in sys.argv[1:] if not a.startswith("--")]
    if "--selftest" in sys.argv:
        return selftest()
    if argv:
        files = [Path(a) if Path(a).is_absolute() else ROOT / a for a in argv]
        files = [f for f in files if f.exists()]
    elif "--all" in sys.argv:
        files = [p for p in sorted(PLANS.glob("*.md"))
                 if "判据" in p.read_text(encoding="utf-8-sig", errors="replace")]
    else:
        files = [p for p in sorted(PLANS.glob("*预注册*.md"))
                 if "判据" in p.read_text(encoding="utf-8-sig", errors="replace")]
    return report(files)


if __name__ == "__main__":
    raise SystemExit(main())
