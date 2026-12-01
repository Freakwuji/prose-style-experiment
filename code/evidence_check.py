"""S8 证据对账（v3）。

v1 两个缺陷：①2% 相对容差放过真实小错误；②样本级 results.json 混进池子，使任何四位数都能碰巧命中。
v2 改为：池子只收汇总类文件 + 显式聚合，容差按文档小数位反推。但评审（docs/review2.md）实测：
**同值不同字段骗得过**（把 3.92 写成 C vs B 的 d 也命中），且 1–2 位整数整类免检（报告里 151 处）。
v3 的处理不是把容差再收紧，而是**分工**：

- 本脚本只做"值是否在汇总结果里出现"这一层粗筛（必然有同值不同字段的盲区，已写进报告 §8.2）；
- 字段级断言交给 `claims_check.py`（按报告小节 + 表格行定位，逐格比较，175 条断言）。
  本脚本遇到"由 claims_check 覆盖"的派生值（比值、臂内均值、自述计数）时单列，不混进"命中"。
- 3 个新增脚本文件（compliance.json / stats_action.json）进池。

因此正确的读法是：本脚本"未命中 0"只说明"没有孤立数字"，不说明"每处数字都在正确字段上"。
"""
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DOCS = [ROOT / "docs" / "report.md", ROOT / "docs" / "analysis.md"]
AGG_JSON = ["results/stats.json", "results/stats_windows.json", "results/stats_dialogue.json",
            "results/stats_action.json", "results/baseline.json", "results/anchors.json",
            "results/compliance.json", "results/stats_m2.json", "results/results_m2.json",
            "results/stats_m3.json", "results/results_m3.json", "results/anchors_v2.json",
            "results/length_covariate.json", "results/corpus_probe.json",
            "results/corpus_liu.json", "results/style_space.json",
            "results/corpus_webnovels.json", "results/corpus_extra.json",
            "results/corpus_webnovels_quality.json", "results/human_band.json", "results/quote_correction.json", "results/quote_audit.json", "results/stats_n1.json", "results/results_n1.json", "results/results_n2.json", "results/stats_n2.json", "results/n2_confound.json", "results/n2_snippets.json", "results/meta_n2.json", "results/results_r6.json", "results/stats_r6.json", "results/meta_r6.json", "results/r6_build_history.json", "results/results_r6b.json", "results/stats_r6b.json", "results/results_r7.json", "results/stats_r7.json", "results/meta_r6b.json", "results/meta_r7.json", "results/results_r8.json", "results/stats_r8.json", "results/meta_r8.json", "results/results_r9.json", "results/stats_r9.json", "results/meta_r9.json", "results/results_r10.json", "results/stats_r10.json", "results/meta_r10.json", "results/results_r11.json", "results/stats_r11.json", "results/meta_r11.json", "results/results_r12.json", "results/stats_r12.json", "results/meta_r12.json", "results/quote_glyph_audit.json", "results/blind_eval.json"]
# 非数据类常量：设计参数、文献检索年份、文献中的原文规模、脚本自述的条目计数
NON_DATA = {"800", "1200", "3000", "700", "1300", "40", "400", "80", "60", "8", "15",
            "2026", "2000", "5000", "1.225", "500", "300", "2100", "151", "44", "37",
            "175", "16", "12", "6", "2", "3", "1000", "1250", "252", "0.004", "0.008", "924", "0.00108"}
# 派生值：由 claims_check.py 直接复算，不在本池里（避免"碰巧命中"被算成通过）
CLAIMS_COVERED = {"0.796", "0.768", "0.601", "0.751", "2.95", "7.4", "258", "250", "257",
                  "249", "1.56", "34.483"}
NUM = re.compile(r"-?\d+(?:\.\d+)?")


def harvest(obj, out):
    if isinstance(obj, bool) or obj is None:
        return
    if isinstance(obj, (int, float)):
        out.append(float(obj))
    elif isinstance(obj, str):
        for m in NUM.findall(obj):
            try:
                out.append(float(m))
            except ValueError:
                pass
    elif isinstance(obj, dict):
        for v in obj.values():
            harvest(v, out)
    elif isinstance(obj, list):
        for v in obj:
            harvest(v, out)


def main():
    pool = []
    for rel in AGG_JSON:
        harvest(json.loads((ROOT / rel).read_text(encoding="utf-8")), pool)
    harvest((ROOT / "docs" / "tables.md").read_text(encoding="utf-8"), pool)

    samples = json.loads((ROOT / "results" / "results.json").read_text(encoding="utf-8"))["samples"]
    ok = [s for s in samples if s.get("status") == "ok"]
    chars = [s["metrics"]["chars"] for s in ok]
    pool += [float(len(samples)), float(len(ok)), float(min(chars)), float(max(chars)),
             float(round(sum(chars) / len(chars), 1))]

    def matched(doc_value, decimals):
        tol = 0.5 * 10 ** (-decimals) + 1e-9   # 只容真四舍五入
        return any(abs(v - doc_value) <= tol for v in pool)

    checked, unresolved, design, claims = 0, [], [], []
    small_int = 0
    for doc in DOCS:
        for i, line in enumerate(doc.read_text(encoding="utf-8").split("\n"), 1):
            if line.lstrip().startswith("#"):
                continue
            clean = re.sub(r"(doi|arxiv):\S+", "", line).replace("\u2212", "-")
            clean = re.sub(r"§[\d.]+", "", clean)
            for m in NUM.findall(clean):
                intpart = m.lstrip("-").split(".")[0]
                if "." not in m and len(intpart) <= 2:
                    small_int += 1
                    continue  # 章节号、臂数、计数（如 5/6）——本脚本不验，见报告 §8.2
                decimals = len(m.split(".")[1]) if "." in m else 0
                checked += 1
                if matched(float(m), decimals):
                    continue
                if m in NON_DATA:
                    design.append((doc.name, i, m, line.strip()[:100]))
                elif m in CLAIMS_COVERED:
                    claims.append((doc.name, i, m))
                else:
                    unresolved.append((doc.name, i, m, line.strip()[:100]))

    print(f"对账数字 {checked} 处：命中 {checked - len(unresolved) - len(design) - len(claims)}，"
          f"非数据常量 {len(design)}，claims_check 覆盖 {len(claims)}，未命中 {len(unresolved)}；"
          f"另跳过 1–2 位整数 {small_int} 处（盲区，见报告 §8.2）\n")
    for name, ln, m, ctx in unresolved:
        print(f"[未命中] {name}:{ln}  {m}\n    {ctx}")
    if not unresolved:
        print("结论：没有孤立数字——每个结果类数值都能在汇总结果里找到（或由 claims_check 复算）。")
        print("但这不等于字段正确；字段级正确性由 claims_check.py 的逐格断言保证。")


if __name__ == "__main__":
    main()








