# -*- coding: utf-8 -*-
"""`plans/430`：长度指令的**形式**（下限+自检 vs 大数）。**不改** `gen_pool_n19.py`。

用法：
  python -X utf8 code/qa_len_form_gen.py --form floor --n 120 --tag a_lenC_floor700
  python -X utf8 code/qa_len_form_gen.py --form big   --n 120 --tag a_lenD_1800
场景固定 s4。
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
FORMS = {
    "floor": "全文不少于 700 汉字，少一个字都不行；写完自己数一遍汉字数，不足 700 就补写，直到超过 700",
    "big": "全文约 1800 汉字",
}


def main() -> int:
    argv = sys.argv[1:]

    def opt(name, default):
        return argv[argv.index(name) + 1] if name in argv else default

    form = opt("--form", "floor")
    if form not in FORMS:
        raise SystemExit("未知 form：%r（可用 %s）" % (form, list(FORMS)))
    n = opt("--n", "120")
    tag = opt("--tag", "a_len%s_%s" % (form[0].upper(), form))
    scenes = opt("--scenes", "4")
    head = opt("--head", "v1")
    skel = opt("--skel", "state")

    if SENT not in G.FILL_HEAD:
        raise SystemExit("找不到要替换的句子：%r" % SENT)
    new = FORMS[form]
    G.FILL_HEAD = G.FILL_HEAD.replace(SENT, new)
    G.FILL_HEAD2 = G.FILL_HEAD2.replace(SENT, new)
    if new not in G.FILL_HEAD:
        raise SystemExit("替换失败")

    A._lock_activity()                       # noqa: SLF001
    sys.argv = ["gen_pool_n19.py", "--tag", tag, "--skel", skel, "--fill", EIGHT,
                "--n", str(n), "--scenes", scenes, "--head", head, "--workers", "2"]
    print("长度指令形式=%s：%s（tag=%s n=%s scenes=%s）" % (form, new, tag, n, scenes))
    print("路由检查：%s" % __import__("program_r53").route())
    return G.main()


if __name__ == "__main__":
    raise SystemExit(main())
