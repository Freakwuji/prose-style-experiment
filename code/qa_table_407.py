# -*- coding: utf-8 -*-
"""重渲 `407` §十三 的三档率表（8 格，带 n）。零额外调用。

用法：python -X utf8 code/qa_table_407.py
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import band_twoside as BS                       # noqa: E402
from qa_report_table import table_rates         # noqa: E402

POOL = ROOT / "results" / "pool_n19"
PAIRS = {
    1: ("a_p12_v2", "a_q2_s1_b"),
    2: ("a_p17_s2_base", "a_q2_s2_b"),
    3: ("a_p18_s3_base", "a_q2_s3_b"),
    4: ("a_p13_s4_base", "a_q2_s4_b"),
}
LO, HI = 39.13, 78.26


def cell(tag, scene):
    k_clean = k_strict = n = 0
    for f in sorted((POOL / tag).glob("s%dc*.md" % scene)):
        ft = BS.feat(f.read_text(encoding="utf-8-sig"))
        ln = 600 <= ft["len"] <= 900
        n += 1
        if ln and ft["C3"] == 0:
            k_clean += 1
            if LO <= ft["O3c"] <= HI:
                k_strict += 1
    blocked = 100.0 * (1 - k_strict / k_clean) if k_clean else 0.0
    return dict(n=n, clean=100.0 * k_clean / n, strict=100.0 * k_strict / n, blocked=blocked)


def main() -> int:
    rows = []
    for s, (a, b) in PAIRS.items():
        for q, tag in (("旧", a), ("新", b)):
            c = cell(tag, s)
            rows.append({"label": "s%d%s" % (s, q), "n": c["n"],
                         "vals": {"干净稿": round(c["clean"], 1), "严格": round(c["strict"], 1),
                                  "O3c 挡掉": round(c["blocked"], 1)}})
    print(table_rates(rows, ["干净稿", "严格", "O3c 挡掉"]))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
