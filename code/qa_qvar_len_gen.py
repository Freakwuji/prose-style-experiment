# -*- coding: utf-8 -*-
"""`plans/445`：**第三题 + 长度剂量 2400**（题面与长度指令同时注入，`gen_pool_n19.py` 不改）。

用法：
  python -X utf8 code/qa_qvar_len_gen.py --scene 4 --brief-file "plans/444-题面-s4-第三题.txt" \
      --target 2400 --n 120 --tag a_q3_s4_2400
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
SENT = "全文约 1200 汉字"


def main() -> int:
    argv = sys.argv[1:]

    def opt(name, default):
        return argv[argv.index(name) + 1] if name in argv else default

    scene = int(opt("--scene", "4"))
    bf = Path(opt("--brief-file", "plans/444-题面-s4-第三题.txt"))
    if not bf.is_absolute():
        bf = ROOT / bf
    target = opt("--target", "2400")
    n = opt("--n", "120")
    tag = opt("--tag", "a_q3_s4_%s" % target)
    head = opt("--head", "v1")
    skel = opt("--skel", "state")

    text = bf.read_text(encoding="utf-8").strip()
    print("题干 md5 = %s" % hashlib.md5(text.encode()).hexdigest()[:10])

    # 1) 长度指令
    if SENT not in G.FILL_HEAD:
        raise SystemExit("找不到长度句：%r" % SENT)
    new = "全文约 %s 汉字" % target
    G.FILL_HEAD = G.FILL_HEAD.replace(SENT, new)
    G.FILL_HEAD2 = G.FILL_HEAD2.replace(SENT, new)
    if new not in G.FILL_HEAD:
        raise SystemExit("长度句替换失败")

    # 2) 题干
    base_b = G.prompt_pair(scene, skel, EIGHT)[1]
    G.brief = lambda sc: text
    b = G.prompt_pair(scene, skel, EIGHT)[1]
    if b == base_b:
        raise SystemExit("题干注入后 prompt 没变")
    print("prompt 已变；长度指令 = %s" % new)

    A._lock_activity()                       # noqa: SLF001
    sys.argv = ["gen_pool_n19.py", "--tag", tag, "--skel", skel, "--fill", EIGHT,
                "--n", str(n), "--scenes", str(scene), "--head", head, "--workers", "2"]
    print("tag=%s n=%s scenes=%d head=%s" % (tag, n, scene, head))
    print("路由检查：%s" % __import__("program_r53").route())
    return G.main()


if __name__ == "__main__":
    raise SystemExit(main())
