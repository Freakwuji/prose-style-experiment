"""P88：**句长局部约束**——检验"局部可验的约束能执行、全局计数不能"。

依据 `plans/341`（P85）：全局配额（"恰好 3 处"）完全无法执行；
但"每句不少于 N 字"是**逐句局部可验**的，理论上模型能执行。
人类平均每句 30.7 字，机器 21.0 字（`results/qq_human_form.json`）。

用法：python -u -X utf8 code/qq_gen_slen.py <tag> <n> <seed0> [model]
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))

import gen_pool_n19 as gp  # noqa: E402

SLEN = """
【句子长度（逐句检查，硬性）】
- 每一句叙述句**不得少于 20 个汉字**；写完一句先数字数，不够 20 字就把它和下一句合成一句。
- 全文以 25 到 40 字的中长句为主，平均每句 30 字左右。
- 对话句可以短，但**对话以外的句子一律不短于 20 字**。
- 不要用「他停住。」「没人回答。」这类三五字的单句收尾。
"""

LEAN6 = "charhook,holdobj,nobare,nb2,lema3,seam2"


def main(argv: list[str]) -> int:
    if len(argv) < 3:
        print(__doc__)
        return 2
    tag, n, seed0 = argv[0], int(argv[1]), int(argv[2])
    model = argv[3] if len(argv) > 3 else "deepseek-flash"
    gp.FILL_EXTRA["slen"] = SLEN
    old = gp.MODEL
    gp.MODEL = model
    print("注入 slen；模型 %s → %s" % (old, model))
    try:
        return gp.gen(tag, "state", LEAN6 + ",slen", [1], n, workers=2, seed0=seed0)
    finally:
        gp.MODEL = old


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
