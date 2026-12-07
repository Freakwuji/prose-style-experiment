# -*- coding: utf-8 -*-
"""`plans/491`：`A85` 的复核——`C3` 精确相等是不是巧合？各臂是否真的独立？"""
from __future__ import annotations

import hashlib
import itertools
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import band_twoside as BS      # noqa: E402

ARMS = [
    ("s3 原题 · state@1200", 3, "a_p18_s3_base"),
    ("s3 原题 · conn1g@2400", 3, "a_q5_s3_orig_cg24"),
    ("s3 第二题 · state@1200", 3, "a_q4_s3_c"),
    ("s3 第二题 · conn1g@2400", 3, "a_q4_s3_cg24"),
    ("s3 第三题 · state@1200", 3, "a_q5_s3_c12"),
    ("s3 第三题 · conn1g@2400", 3, "a_q5_s3_cg24"),
    ("s3 第三题 · conn1g@3600", 3, "a_q5_s3_cg36"),
    ("s4 第三题 · state@1200", 4, "a_q3_s4_c"),
    ("s4 第三题 · conn1g@3600", 4, "a_q5_s4_cg36"),
    ("s4 第三题 · conn1g@4800", 4, "a_q5_s4_cg48"),
    ("s1 原题 · state@1200", 1, "a_p34_s1_base"),
    ("s1 原题 · conn1h@3600", 1, "a_sk_conn1h_s1_3600"),
]

seen: dict = {}
rows = []
for name, sc, tag in ARMS:
    d = ROOT / "results" / "pool_n19" / tag
    files = sorted(d.glob("s%dc*.md" % sc))
    feats = [BS.feat(f.read_text(encoding="utf-8-sig")) for f in files]
    n = len(feats)
    c3 = sum(1 for r in feats if r["C3"] != 0)
    h = hashlib.md5(b"".join(f.read_bytes() for f in files)).hexdigest()[:10]
    dup = [k for k, v in seen.items() if v == h]
    seen.setdefault(tag, h)
    print("%-26s n=%3d C3命中 %3d（%5.1f%%）md5 %s%s"
          % (name, n, c3, 100 * c3 / n, h, "  ←重复于 " + ",".join(dup) if dup else ""))
    rows.append((name, n, c3))

print()
pairs = [("s3 原题 · state@1200", "s3 原题 · conn1g@2400"),
         ("s3 第二题 · state@1200", "s3 第二题 · conn1g@2400"),
         ("s3 第三题 · state@1200", "s3 第三题 · conn1g@2400")]
d = dict(((a, (n, c)) for a, n, c in rows))
for a, b in pairs:
    na, ca = d[a]
    nb, cb = d[b]
    print("%-26s → %-26s C3 %d/%d vs %d/%d（Δ %+d）" % (a, b, ca, na, cb, nb, cb - ca))
print()
print("C3 精确相等是否可疑：s3 原题是 %d/%d vs %d/%d" % (*d["s3 原题 · state@1200"][::-1],
                                                        *d["s3 原题 · conn1g@2400"][::-1]))
# 全部臂两两的 C3 命中数相同对
same = [(a, b) for (a, na, ca), (b, nb, cb) in itertools.combinations(rows, 2)
        if ca == cb and a != b]
print("C3 命中数完全相同的臂对（共 %d 对，总对数 %d）：" % (len(same), len(list(itertools.combinations(rows, 2)))))
for a, b in same:
    print("   %s  ==  %s" % (a, b))
