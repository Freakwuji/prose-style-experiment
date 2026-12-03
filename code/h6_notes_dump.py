# -*- coding: utf-8 -*-
"""把 h6 的 6 条人类划线点评读出来（含位置、原文、理由），供监督信号分析用。

只读，不改库。用法：python -X utf8 code/h6_notes_dump.py [--json results/h6_notes.json]
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

from make_board import rows_of   # noqa: E402

SQL = ("select uid, item, side, start_off, end_off, sent_text, kind, comment "
       "from eval_annotations where tag = 'h6' order by item, side, start_off")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--json", default="results/h6_notes.json")
    a = ap.parse_args()

    rows = rows_of(SQL)
    print("h6 划线点评 %d 条\n" % len(rows))
    for r in rows:
        print("【%s 侧 %s】%s–%s  %s" % (
            r.get("item"), r.get("side"), r.get("start_off"), r.get("end_off"), r.get("kind") or ""))
        print("  原文：%s" % (r.get("sent_text") or "").replace("\n", " ")[:160])
        print("  理由：%s" % (r.get("comment") or "").replace("\n", " ")[:200])
        print()
    (ROOT / a.json).write_text(json.dumps(rows, ensure_ascii=False, indent=1), encoding="utf-8")
    print("→ %s" % a.json)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
