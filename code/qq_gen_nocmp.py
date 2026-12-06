"""P82：在 lean6 之上**注入一条词面禁令**（禁比喻），测"词面禁令"这类干预是否有效。

不改 `gen_pool_n19.py`：只往 `gp.FILL_EXTRA` 注入一个新键 `nocmp`，再加到 fill 串里。
用法：python -u -X utf8 code/qq_gen_nocmp.py <tag> <n> <seed0> [model]
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))

import gen_pool_n19 as gp  # noqa: E402

NOCMP = """
【比喻禁令（硬性）】
- 全文不得使用比喻。不要出现「像」、也不要用「A 一样 B」「A 似的 B」这类句式；不要用「仿佛」「如同」「宛如」「犹如」「好似」。
- 要写感觉，就直接写动作、物件和声音。写「铁柜发出一声低沉的嗡响」，不要写「铁柜像一头喘息的老兽」。
- 如果一句话本来要打比方，就把它改成对**动作**或**物件状态**的直接陈述；宁可朴素，不要类比。
"""

LEAN6 = "charhook,holdobj,nobare,nb2,lema3,seam2"


def main(argv: list[str]) -> int:
    if len(argv) < 3:
        print(__doc__)
        return 2
    tag, n, seed0 = argv[0], int(argv[1]), int(argv[2])
    model = argv[3] if len(argv) > 3 else "deepseek-flash"
    gp.FILL_EXTRA["nocmp"] = NOCMP
    old = gp.MODEL
    gp.MODEL = model
    fill = LEAN6 + ",nocmp"
    print("注入 nocmp；模型 %s → %s；fill=%s" % (old, model, fill))
    try:
        return gp.gen(tag, "state", fill, [1], n, workers=2, seed0=seed0)
    finally:
        gp.MODEL = old


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
