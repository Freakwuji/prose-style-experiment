"""P84：**规定比喻用量区间**（不是禁止），测试"轴靶"在正确用量下是否有效。

不改 `gen_pool_n19.py`：注入一个 `calib` 填充键。
用法：python -u -X utf8 code/qq_gen_cal.py <tag> <n> <seed0> [model]
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))

import gen_pool_n19 as gp  # noqa: E402

CAL = """
【比喻用量（硬性配额）】
- 全文 1200 汉字里，**恰好安排 3 处比喻**，不多不少。三处要分散在全文不同段落，不要连在一起。
- 比喻的形式：用「像」「仿佛」「如同」「宛如」「犹如」之一引出一个具体的物象，每次只比一句。
- 除了这三处，**其他地方一律不打比方**，也不要重复使用「像」字。
"""

LEAN6 = "charhook,holdobj,nobare,nb2,lema3,seam2"


def main(argv: list[str]) -> int:
    if len(argv) < 3:
        print(__doc__)
        return 2
    tag, n, seed0 = argv[0], int(argv[1]), int(argv[2])
    model = argv[3] if len(argv) > 3 else "deepseek-flash"
    gp.FILL_EXTRA["calib"] = CAL
    old = gp.MODEL
    gp.MODEL = model
    print("注入 calib；模型 %s → %s" % (old, model))
    try:
        return gp.gen(tag, "state", LEAN6 + ",calib", [1], n, workers=2, seed0=seed0)
    finally:
        gp.MODEL = old


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
