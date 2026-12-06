# -*- coding: utf-8 -*-
"""`plans/434`：抬高题干里的**句数**（`25 到 30 句` → `40 到 45 句`），看长度上限是否被打破。

**不改** `gen_pool_n19.py`，只在运行期替换 `FILL_HEAD` / `FILL_HEAD2`。
用法：
  python -X utf8 code/qa_sentcount_gen.py --sent 45 --n 120 --tag a_lenI_s4_sent45
  python -X utf8 code/qa_sentcount_gen.py --sent 45 --len 1800 --n 120 --tag a_lenJ_s4_sent45_1800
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
SENT_OLD = "25 到 30 句"
LEN_OLD = "全文约 1200 汉字"


def main() -> int:
    argv = sys.argv[1:]

    def opt(name, default):
        return argv[argv.index(name) + 1] if name in argv else default

    sent = opt("--sent", "45")
    length = opt("--len", "")
    n = opt("--n", "120")
    scenes = opt("--scenes", "4")
    tag = opt("--tag", "a_sent%s_s%s" % (sent, scenes))
    head = opt("--head", "v1")
    skel = opt("--skel", "state")

    if SENT_OLD not in G.FILL_HEAD:
        raise SystemExit("找不到句数句：%r" % SENT_OLD)
    sent_new = "40 到 45 句" if sent == "45" else "%s 句" % sent
    for attr in ("FILL_HEAD", "FILL_HEAD2"):
        s = getattr(G, attr).replace(SENT_OLD, sent_new)
        if length:
            if LEN_OLD not in s:
                raise SystemExit("找不到字数句：%r" % LEN_OLD)
            s = s.replace(LEN_OLD, "全文约 %s 汉字" % length)
        setattr(G, attr, s)
    assert sent_new in G.FILL_HEAD

    A._lock_activity()                       # noqa: SLF001
    sys.argv = ["gen_pool_n19.py", "--tag", tag, "--skel", skel, "--fill", EIGHT,
                "--n", str(n), "--scenes", scenes, "--head", head, "--workers", "2"]
    print("句数指令：%r → %r；字数指令：%s ⇒ tag=%s n=%s scenes=%s"
          % (SENT_OLD, sent_new, ("全文约 %s 汉字" % length) if length else "不改", tag, n, scenes))
    print("路由检查：%s" % __import__("program_r53").route())
    return G.main()


if __name__ == "__main__":
    raise SystemExit(main())
