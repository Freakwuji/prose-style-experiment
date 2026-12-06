# -*- coding: utf-8 -*-
"""`plans/449`：**温度 × `C3`**——把 TEMP 当旋钮（`gen_pool_n19.py` 不改；`_call` 直接读模块级 `TEMP`）。

用法：
  python -X utf8 code/qa_temp_gen.py --scene 1 --brief-file "plans/446-题面-s1-第二题.txt" \
      --target 2400 --temp 1.1 --n 120 --tag a_t11_s1_2400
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

    scene = int(opt("--scene", "1"))
    bf = Path(opt("--brief-file", "plans/446-题面-s1-第二题.txt"))
    if not bf.is_absolute():
        bf = ROOT / bf
    target = opt("--target", "2400")
    temp = float(opt("--temp", "1.1"))
    n = opt("--n", "120")
    tag = opt("--tag", "a_t%s_s%d_%s" % (str(temp).replace(".", ""), scene, target))
    head = opt("--head", "v1")
    skel = opt("--skel", "state")

    text = bf.read_text(encoding="utf-8").strip()

    if SENT not in G.FILL_HEAD:
        raise SystemExit("找不到长度句：%r" % SENT)
    new = "全文约 %s 汉字" % target
    G.FILL_HEAD = G.FILL_HEAD.replace(SENT, new)
    G.FILL_HEAD2 = G.FILL_HEAD2.replace(SENT, new)

    print("TEMP: %.2f → %.2f（模块级，`_call` 直接读它）" % (G.TEMP, temp))
    G.TEMP = temp
    G.set_head(head)

    base_b = G.prompt_pair(scene, skel, EIGHT)[1]
    G.brief = lambda sc: text
    b = G.prompt_pair(scene, skel, EIGHT)[1]
    if b == base_b:
        raise SystemExit("题干注入后 prompt 没变")
    if new not in b:
        raise SystemExit("长度句没进 prompt")

    A._lock_activity()                       # noqa: SLF001
    sys.argv = ["gen_pool_n19.py", "--tag", tag, "--skel", skel, "--fill", EIGHT,
                "--n", str(n), "--scenes", str(scene), "--head", head, "--workers", "2"]
    print("tag=%s n=%s scenes=%d temp=%.2f" % (tag, n, scene, temp))
    print("路由检查：%s" % __import__("program_r53").route())
    return G.main()


if __name__ == "__main__":
    raise SystemExit(main())
