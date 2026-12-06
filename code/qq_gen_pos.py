"""P90：用**位置型局部规则**表达"长句尾巴"（"每段第一句 40 字以上"），而不是全局计数。

依据：`plans/348`（P89）证明"全文至少 7 句超 40 字"这类半全局计数**执行不了**（6.2% vs 18%）。
位置规则（每段第 1 句 / 每段末句）是**逐段可验**的，理论上属"局部可执行"类。

用法：python -u -X utf8 code/qq_gen_pos.py <tag> <n> <seed0> [model]
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))

import gen_pool_n19 as gp  # noqa: E402

POS = """
【段内句长位置规则（逐段检查，硬性）】
- **每个自然段的第一句**：写 40 到 60 个汉字的长句，用来交代环境或推演，句内可以有逗号但不能断句。
- **每个自然段的最后一句**：不超过 8 个汉字，必须是一个动作或一句对话。
- 段落中间的句子：15 到 35 个汉字之间。
- 不要每句都一样长；长短要靠"段首长、段末短"这个结构造出来。
"""

LEAN6 = "charhook,holdobj,nobare,nb2,lema3,seam2"


def main(argv: list[str]) -> int:
    if len(argv) < 3:
        print(__doc__)
        return 2
    tag, n, seed0 = argv[0], int(argv[1]), int(argv[2])
    model = argv[3] if len(argv) > 3 else "deepseek-flash"
    gp.FILL_EXTRA["pos"] = POS
    old = gp.MODEL
    gp.MODEL = model
    print("注入 pos；模型 %s → %s" % (old, model))
    try:
        return gp.gen(tag, "state", LEAN6 + ",pos", [1], n, workers=2, seed0=seed0)
    finally:
        gp.MODEL = old


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
