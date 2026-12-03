# -*- coding: utf-8 -*-
"""辅助侧：A/A 同文基线（可复用工具）。

项目此前的教训（§13.4，连错两次归因后定稿）：**A/A 偏置强度取决于材料**，
既不能按文本长度估计，也不能按问句推断。因此任何配对实验开跑前，
必须先对**本轮实际文本**测 A/A，并把基线写进 results。

用法：
    python -X utf8 code/aux_aa_baseline.py            # 默认 6 段标准集，H 帧，每段 2 次
    python -X utf8 code/aux_aa_baseline.py L 3        # 指定帧与重复次数
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
import program_r53 as P  # noqa: E402

P.STORE = ROOT / "results" / "aux_aa_baseline.json"

# 标准对照集：日后所有配对实验的常备材料
CANON = {
    "real_s1": ROOT / "evals/blind/r6/src/s1.txt",
    "real_s2": ROOT / "evals/blind/r6/src/s2.txt",
    "r101_s1": ROOT / "results/samples_r97/s1n12.md",
    "r101_s2": ROOT / "results/samples_r97/s2n12.md",
    "n4_s1": ROOT / "results/eval_texts_h6/n4_s1.md",
    "n4_s2": ROOT / "results/eval_texts_h6/n4_s2.md",
}


def main() -> None:
    frame = sys.argv[1] if len(sys.argv) > 1 else "H"
    reps = int(sys.argv[2]) if len(sys.argv) > 2 else 2
    doc = P.load()
    rnd = f"AA_{frame}"
    for name, p in CANON.items():
        t = p.read_text(encoding="utf-8")
        for rep in range(reps):
            k = f"{name}|r{rep}"
            if P.get(doc, rnd, k) is not None:
                continue
            P.put(doc, rnd, k, {"pick": P.letter(P.ask(f"{P.FRAMES[frame]}\n\n【A】\n{t}\n\n【B】\n{t}",
                                                      cap=512, effort="none")),
                                "frame": frame, "chars": len(t)})
    ps = [v["pick"] for v in doc["data"].get(rnd, {}).values() if isinstance(v, dict)]
    n, a = len(ps), ps.count("A")
    print(f"\n{rnd} 基线：A={a}/{n} = {a / max(n, 1):.0%}")
    for name in CANON:
        q = [v["pick"] for v in doc["data"].get(rnd, {}).values()
             if isinstance(v, dict) and name in str(v)]
        if q:
            print(f"  {name:9s} A={q.count('A')}/{len(q)}")
    if n and (a / n >= .99 or a / n <= .01):
        print("  ⚠ 饱和：本轮合计胜率不可解释，只能用「翻默认次数」计分")
    elif n:
        print("  ✓ 未饱和：合计胜率可用（但仍应两侧分别报）")


if __name__ == "__main__":
    main()
