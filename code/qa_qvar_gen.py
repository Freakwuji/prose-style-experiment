# -*- coding: utf-8 -*-
"""`plans/444`：给场景 4 注入**第三道题**（题干文本来自 `--brief-file`）。**不改** `gen_pool_n19.py`。

用法：
  python -X utf8 code/qa_qvar_gen.py --scene 4 --brief-file "plans/444-题面-s4-第三题.txt" \
      --n 120 --tag a_q3_s4_c
"""
from __future__ import annotations

import hashlib
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import gen_pool_n19 as G          # noqa: E402
import qa_gen_activity as A       # noqa: E402

EIGHT = "dense,charhook,nobare,nb2,holdobj,zeroana,lema3,seam2"


def main() -> int:
    argv = sys.argv[1:]

    def opt(name, default):
        return argv[argv.index(name) + 1] if name in argv else default

    scene = int(opt("--scene", "4"))
    bf = Path(opt("--brief-file", "plans/444-题面-s4-第三题.txt"))
    if not bf.is_absolute():
        bf = ROOT / bf
    n = opt("--n", "120")
    tag = opt("--tag", "a_q3_s4_c")
    head = opt("--head", "v1")
    skel = opt("--skel", "state")

    text = bf.read_text(encoding="utf-8").strip()
    if not text.startswith("场景"):
        raise SystemExit("题干文件必须以「场景」开头")
    print("题干 md5 = %s，%d 字" % (hashlib.md5(text.encode()).hexdigest()[:10], len(text)))

    base_a, base_b = G.prompt_pair(scene, skel, EIGHT)   # n13 原样
    G.brief = lambda sc: text                            # 注入新题干
    a, b = G.prompt_pair(scene, skel, EIGHT)
    if a == base_a or b == base_b:
        raise SystemExit("题干注入后 prompt 没变")
    print("prompt 已变（%d → %d 字）" % (len(base_b), len(b)))

    A._lock_activity()                       # noqa: SLF001
    sys.argv = ["gen_pool_n19.py", "--tag", tag, "--skel", skel, "--fill", EIGHT,
                "--n", str(n), "--scenes", str(scene), "--head", head, "--workers", "2"]
    print("tag=%s n=%s scenes=%d head=%s" % (tag, n, scene, head))
    print("路由检查：%s" % __import__("program_r53").route())
    return G.main()


if __name__ == "__main__":
    raise SystemExit(main())
