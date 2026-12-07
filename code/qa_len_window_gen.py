# -*- coding: utf-8 -*-
"""`plans/504`：把长度句从「全文约 1200 汉字」换成**窗口式**（如「全文 700–900 汉字」+ 自检），
其余提示词逐字不动。**不改** `gen_pool_n19.py`、不改 `band_twoside.py`。

与既有生成器的分工：
  - `qa_skel_synth_gen.py --target N`：只换数字（`全文约 N 汉字`），模型普遍不执行（`plans/504` 的 `A94`）；
  - `qa_len_form_gen.py --form floor|big`：只有两种形式、且不认 `--brief-file`；
  - **本脚本**：窗口式（贴着长度门 600–900 的下沿到上沿）+ 自检，且认 `--brief-file`。

用法：
  python -X utf8 code/qa_len_window_gen.py --variant h --scene 2 \
      --brief-file "plans/499-题面-s2-原题.txt" --window "700,900" --n 300 --tag a_win700_s2_h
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
LEN_OLD = "全文约 1200 汉字"
NAME = {"g": "conn1g", "h": "conn1h", "s": "state", "v2h": "conn1h"}


def window_sentence(lo: int, hi: int) -> str:
    return ("全文 %d–%d 汉字（写完自己数一遍汉字数：不足 %d 就补写一拍，"
            "超过 %d 就删到 %d 以内）" % (lo, hi, lo, hi, hi))


def main() -> int:
    argv = sys.argv[1:]

    def opt(name, default):
        return argv[argv.index(name) + 1] if name in argv else default

    variant = opt("--variant", "h")
    if variant not in NAME:
        raise SystemExit("--variant 只能是 g / h / s")
    scene = int(opt("--scene", "2"))
    bf = Path(opt("--brief-file", "plans/499-题面-s2-原题.txt"))
    if not bf.is_absolute():
        bf = ROOT / bf
    lo, hi = [int(x) for x in opt("--window", "700,900").split(",")]
    n = opt("--n", "300")
    tag = opt("--tag", "a_win%d_s%d_%s" % (lo, scene, variant))
    head = opt("--head", "v1")
    fill = opt("--fill", EIGHT)
    skel = NAME[variant]

    text = bf.read_text(encoding="utf-8").strip()
    print("题干 md5 = %s，%d 字" % (hashlib.md5(text.encode()).hexdigest()[:10], len(text)))

    sent = window_sentence(lo, hi)
    if LEN_OLD not in G.FILL_HEAD:
        raise SystemExit("找不到字数句：%r" % LEN_OLD)
    for attr in ("FILL_HEAD", "FILL_HEAD2"):
        setattr(G, attr, getattr(G, attr).replace(LEN_OLD, sent))
    G.HEAD = G.FILL_HEAD2 if head == "v2" else G.FILL_HEAD
    assert sent in G.HEAD

    base_a, base_b = G.prompt_pair(scene, skel, fill)
    if sent not in base_b:
        raise SystemExit("窗口句没进到 prompt 里")
    G.brief = lambda sc: text
    a, b = G.prompt_pair(scene, skel, fill)
    print("骨架 %s：正文 prompt %d 字（含 @@BEATS@@：%s）" % (skel, len(b), "@@BEATS@@" in b))
    print("长度句：%s" % sent)

    if "--dry-run" in argv:
        return 0

    A._lock_activity()                       # noqa: SLF001
    sys.argv = ["gen_pool_n19.py", "--tag", tag, "--skel", skel, "--fill", fill,
                "--n", str(n), "--scenes", str(scene), "--head", head, "--workers", "2"]
    print("tag=%s n=%s scenes=%d skel=%s window=%d-%d" % (tag, n, scene, skel, lo, hi))
    print("路由检查：%s" % __import__("program_r53").route())
    return G.main()


if __name__ == "__main__":
    raise SystemExit(main())
