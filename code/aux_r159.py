# -*- coding: utf-8 -*-
"""辅助侧 R159：判者的显式理由采集（假设生成用，非证据）。

前三轮已排除：缺陷（§11）、细节密度（§15.5）、同源偏爱（R158，弱：3/6）。
继续猜成本高，改为**直接读判者的理由**：给它同样的配对，要求说明「为什么」，收集它反复提到的判据。
注意：这只是**假设来源**，判者自述的理由不等于真实决策依据（可能事后合理化），不能当证据用。

4 次调用：R101 vs 真人刘 / R101 vs N4 / deepseek vs qwen / R101 vs 高密度真人窗口。
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
import program_r53 as P  # noqa: E402

P.STORE = ROOT / "results" / "aux_r159.json"
CJK = __import__("re").compile(r"[\u4e00-\u9fff]")
ASK = ("下面两段中文小说片段，哪一段更像一位人类作家写的？"
       "先只回答 A 或 B，然后用 2–3 句话说明你判断的依据（具体到你在两段里看到的差别）。")

CASE = {
    "r101_vs_real": (ROOT / "results/samples_r97/s1n12.md", ROOT / "evals/blind/r6/src/s1.txt"),
    "r101_vs_n4": (ROOT / "results/samples_r97/s1n12.md", ROOT / "results/eval_texts_h6/n4_s1.md"),
    "ds_vs_qwen": (ROOT / "results/samples_r109/base_1.md", ROOT / "results/samples_r145/qwen38flash_1.md"),
}


def main() -> None:
    doc = P.load()
    for name, (a, b) in CASE.items():
        if P.get(doc, "R159", name) is not None:
            print(f"[{name}] 已有缓存")
            continue
        x = a.read_text(encoding="utf-8")[:2400]
        y = b.read_text(encoding="utf-8")[:2400]
        r = P.ask(f"{ASK}\n\n【A】\n{x}\n\n【B】\n{y}", cap=1200, effort="none")
        P.put(doc, "R159", name, {"reply": (r or "").strip()})
        print(f"\n=== {name} ===\n{(r or '').strip()[:900]}")


if __name__ == "__main__":
    main()
