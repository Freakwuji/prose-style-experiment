"""P89：**只补长句尾巴，不动短句**——按 `plans/346 §三` 的诊断，匹配分布形状而非均值。

人类句长分布（`results/qq_human_slen.json`）：≤8 字 8.6% ／ ≥40 字 **23.1%**。
机器 lean6：≤8 字 10.5%、≥40 字 **4.1%**。
`p88_slen`（统一拉长）：均值命中但 ≤8 字被吃到 3.4%、对话 8.2%→4.1%，AUC +0.123。

用法：python -u -X utf8 code/qq_gen_tail.py <tag> <n> <seed0> [model]
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))

import gen_pool_n19 as gp  # noqa: E402

TAIL = """
【句长结构（长短必须共存，按段检查）】
- 长句：全文约 30 句里，**至少 7 句要超过 40 个汉字**。这类句子用来写环境、推演、连续动作；每个自然段里至少有一句。
- 短句：**至少 3 句不超过 8 个汉字**，用来接对话回击或动作落点；不要把它们删掉。
- 其余句子在 15 到 35 字之间。
- **不要把所有句子拉成一样长**：长短要交替，读者能一眼看出节奏起伏。
"""

LEAN6 = "charhook,holdobj,nobare,nb2,lema3,seam2"


def main(argv: list[str]) -> int:
    if len(argv) < 3:
        print(__doc__)
        return 2
    tag, n, seed0 = argv[0], int(argv[1]), int(argv[2])
    model = argv[3] if len(argv) > 3 else "deepseek-flash"
    gp.FILL_EXTRA["tail"] = TAIL
    old = gp.MODEL
    gp.MODEL = model
    print("注入 tail；模型 %s → %s" % (old, model))
    try:
        return gp.gen(tag, "state", LEAN6 + ",tail", [1], n, workers=2, seed0=seed0)
    finally:
        gp.MODEL = old


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
