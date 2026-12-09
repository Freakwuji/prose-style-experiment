# -*- coding: utf-8 -*-
"""人类窗切片的构成诊断：为什么窗号 100 之后，判官更常把机稿判成「更像真人」。

跑法：python -X utf8 code/qq_human_window_probe.py
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import qq_arrangement_axes as Q  # noqa: E402

BAD = ("目录", "访谈", "请谈谈", "创作谈", "后记", "前言", "作品集", "自序", "答问", "问：")


def is_fiction(t: str) -> bool:
    return not any(b in t[:400] for b in BAD) and len(t) >= 400 and ("“" in t or t.count("他") >= 5)


def main() -> int:
    d = ROOT / "作品" / "何夕科幻小说合集（TXT）"
    raw = Q.chroma(sorted(d.glob("*.txt")), want=3360)
    hs = [x for x in raw if is_fiction(x)][:420]
    print("取到 %d 扇人类窗" % len(hs))
    for lo, hi, name in ((0, 100, "窗 0-99（主批/C1 的 A 族用）"), (100, 420, "窗 100-419（C1 多数篇用）")):
        seg = hs[lo:hi]
        q = np.mean([w.count("“") for w in seg])
        qu = np.mean([w.count("？") for w in seg])
        ln = np.mean([len(w) for w in seg])
        dia = np.mean([w.count("说") + w.count("道：") for w in seg])
        meta = sum(1 for w in seg if any(m in w[400:] for m in BAD))
        print("  %s：引号均 %.1f｜问号均 %.1f｜对话动词均 %.1f｜长度均 %.0f 字｜400 字后出现元话语 %d 扇"
              % (name, q, qu, dia, ln, meta))
        print("     样例：%s" % seg[0][:52].replace("\n", " "))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
