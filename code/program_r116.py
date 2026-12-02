# -*- coding: utf-8 -*-
"""R116：R109 三臂加重复（reps=4，即每对 4 次判定），把"规则组无优势"的 n 从 24 提到 48。"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
import program_r53 as P  # noqa: E402
import program_r109 as R  # noqa: E402

R.judge(P.load(), reps=4)
