# -*- coding: utf-8 -*-
"""`plans/429`：只改长度指令（`全文约 1200 汉字` → 目标值）的生成实验。**不改** `gen_pool_n19.py`。

用法：
  python -X utf8 code/qa_len_target_gen.py --target 600  --n 120 --tag a_lenA_600
  python -X utf8 code/qa_len_target_gen.py --target 1800 --n 120 --tag a_lenB_1800
场景固定 s1+s4（`--scenes "1,4"`）。
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import gen_pool_n19 as G          # noqa: E402
import qa_gen_activity as A       # noqa: E402

EIGHT = "dense,charhook,nobare,nb2,holdobj,zeroana,lema3,seam2"
SENT = "全文约 1200 汉字"


def main() -> int:
    argv = sys.argv[1:]

    def opt(name, default):
        return argv[argv.index(name) + 1] if name in argv else default

    target = opt("--target", "600")
    n = opt("--n", "120")
    tag = opt("--tag", "a_len_%s" % target)
    scenes = opt("--scenes", "1,4")
    head = opt("--head", "v1")
    skel = opt("--skel", "state")

    if SENT not in G.FILL_HEAD:
        raise SystemExit("找不到要替换的句子：%r" % SENT)
    new = "全文约 %s 汉字" % target
    G.FILL_HEAD = G.FILL_HEAD.replace(SENT, new)
    G.FILL_HEAD2 = G.FILL_HEAD2.replace(SENT, new)
    if new not in G.FILL_HEAD:
        raise SystemExit("替换失败")

    A._lock_activity()                       # noqa: SLF001
    sys.argv = ["gen_pool_n19.py", "--tag", tag, "--skel", skel, "--fill", EIGHT,
                "--n", str(n), "--scenes", scenes, "--head", head, "--workers", "2"]
    print("长度指令已改为：%s（tag=%s n=%s scenes=%s）" % (new, tag, n, scenes))
    print("路由检查：%s" % __import__("program_r53").route())
    return G.main()


if __name__ == "__main__":
    raise SystemExit(main())
