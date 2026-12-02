# -*- coding: utf-8 -*-
"""R130（零 API）：定位 R126 的 4 段低分真人文本来自哪部作品。"""
from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
from program_r83 import LIU  # noqa: E402


def main():
    raw = LIU.read_text(encoding="utf-8", errors="ignore")
    for i, sc in ((1, 35), (2, 35), (7, 38), (8, 38), (0, 95), (3, 95)):
        off = i * 5000
        back = raw[max(0, off - 4000):off]
        # 找最近的"作品标题"痕迹：行首短行、或《》
        cands = re.findall(r"《([^》]{2,20})》", back)
        heads = [ln.strip() for ln in back.split("\n") if 0 < len(ln.strip()) <= 14]
        title = cands[-1] if cands else (heads[-1] if heads else "?")
        snippet = re.sub(r"\s+", "", raw[off:off + 60])
        print(f"  #{i:<2} 分={sc}  疑似作品={title}  开头：{snippet[:40]}")


if __name__ == "__main__":
    main()
