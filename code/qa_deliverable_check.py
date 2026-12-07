# -*- coding: utf-8 -*-
"""`plans/525`：**交付前自查** —— 把 `plans/440`/`407` 里引用的所有"头条数字"
从 `results/pool_n19/a_*` **重新算一遍**，与已写入文档的值逐项对照（0 calls）。

用法：
  python -X utf8 code/qa_deliverable_check.py
"""
from __future__ import annotations

import statistics as st
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
import band_twoside as BS      # noqa: E402

POOL = ROOT / "results" / "pool_n19"
LO, HI = 39.13, 78.26

# (臂名, 文档里写的 中位, C3%, 干净稿%, 严格率%, 内带%)
CLAIMS = [
    ("a_sk_conn1h_s1_4800", 592.5, 37.3, 23.3, 17.7, 75.7),
    ("a_sk_s1_4800_rew", 834.5, 66.3, 22.3, 17.0, 76.1),
    ("a_c3list_s1_rew", 834.5, 19.3, 49.7, 35.3, 71.1),
    ("a_weave_s1", 845.0, 22.7, 48.0, 35.0, 72.9),
    ("a_trim_s1", 701.0, 23.7, 48.0, 21.0, 43.8),
    ("a_win700_s2_h", 461.0, 23.0, 6.3, 4.7, None),
    ("a_win700_s2_h_rew", 829.5, 72.7, 21.3, 17.7, 82.8),
    ("a_rew_c3list_s2", 829.0, 19.3, 59.7, 48.0, 80.4),
    ("a_q5_s3_cg36", 712.0, 44.2, 40.0, 30.8, 77.1),
    ("a_c3list_q5_s3", 711.0, 10.4, 62.9, 45.8, 72.8),
    ("a_q4_s3_cg24", 709.5, 30.8, 51.2, 37.9, 74.0),
    ("a_c3list_q4_s3", 708.0, 5.4, 70.8, 52.1, 73.5),
]


def stats(tag: str):
    d = POOL / tag
    fs = sorted(d.glob("s*c*.md"))
    if not fs:
        return None
    L, c3, clean, strict = [], 0, 0, 0
    for f in fs:
        x = BS.feat(f.read_text(encoding="utf-8-sig"))
        L.append(x["len"])
        bad_c3 = x["C3"] > 0
        c3 += bad_c3
        len_ok = 600 <= x["len"] <= 900
        cl = len_ok and not bad_c3
        clean += cl
        strict += cl and LO <= x["O3c"] <= HI
    n = len(fs)
    return (n, st.median(L), 100 * c3 / n, 100 * clean / n, 100 * strict / n,
            100 * strict / clean if clean else 0.0)


def main() -> int:
    print("%-24s %5s %7s %6s %7s %7s %7s   %s"
          % ("臂", "n", "中位", "C3%", "干净稿", "严格率", "内带%", "对文档"))
    bad = 0
    for tag, ml, c3, cl, sr, inb in CLAIMS:
        r = stats(tag)
        if r is None:
            print("%-24s ！！缺失" % tag)
            bad += 1
            continue
        n, rml, rc3, rcl, rsr, rinb = r
        flags = []
        if abs(rml - ml) > 1.0:
            flags.append("中位 %.1f≠%.1f" % (rml, ml))
        for nm, got, want in (("C3", rc3, c3), ("干净稿", rcl, cl), ("严格率", rsr, sr)):
            if abs(got - want) > 1.0:
                flags.append("%s %.1f≠%.1f" % (nm, got, want))
        if inb is not None and abs(rinb - inb) > 1.0:
            flags.append("内带 %.1f≠%.1f" % (rinb, inb))
        ok = "✅" if not flags else "❌ " + "；".join(flags)
        if flags:
            bad += 1
        print("%-24s %5d %7.1f %6.1f %7.1f %7.1f %7.1f   %s"
              % (tag, n, rml, rc3, rcl, rsr, rinb, ok))
    print()
    print("不一致项：%d" % bad)
    return 0 if bad == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
