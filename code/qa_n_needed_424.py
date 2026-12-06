# -*- coding: utf-8 -*-
"""s3新 的 Wilson 上沿压到人类下沿以下需要多少 n（`plans/424` 的补充估算）。"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
from qa_compare import wilson  # noqa: E402

P = 0.25
TARGET = 0.3785
for n in range(40, 201, 5):
    k = int(round(P * n))
    lo, hi = wilson(k, n)
    print("n=%3d k=%3d p=%.3f upper=%.4f %s" % (n, k, k / n, hi, "OK" if hi < TARGET else ""))
    if hi < TARGET:
        break
