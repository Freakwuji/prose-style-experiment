"""P84b：同一目标（3 处比喻）换**禁令式框架**——"只允许 3 处，其余一律禁止"。

依据：`plans/341` 发现"禁止"框架被执行（0.039/千字），"配额"框架被无视（0.356/千字）。
用法：python -u -X utf8 code/qq_gen_only.py <tag> <n> <seed0> [model]
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))

import gen_pool_n19 as gp  # noqa: E402

ONLY3 = """
【比喻限制（硬性，按条执行）】
- 全文**只允许出现 3 处**比喻，一处不多。三处分别放在前、中、后三个不同段落里。
- 这 3 处之外的**任何地方都不许打比方**：不许用「像」引出类比，不许用「仿佛」「如同」「宛如」「犹如」「好似」，也不许用「A 一样 B」「A 似的 B」。
- 若某句本来想打比方，就改成对动作或物件状态的直接陈述。
"""

LEAN6 = "charhook,holdobj,nobare,nb2,lema3,seam2"


def main(argv: list[str]) -> int:
    if len(argv) < 3:
        print(__doc__)
        return 2
    tag, n, seed0 = argv[0], int(argv[1]), int(argv[2])
    model = argv[3] if len(argv) > 3 else "deepseek-flash"
    gp.FILL_EXTRA["only3"] = ONLY3
    old = gp.MODEL
    gp.MODEL = model
    print("注入 only3；模型 %s → %s" % (old, model))
    try:
        return gp.gen(tag, "state", LEAN6 + ",only3", [1], n, workers=2, seed0=seed0)
    finally:
        gp.MODEL = old


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
