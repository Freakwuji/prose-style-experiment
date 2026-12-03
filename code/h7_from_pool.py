# -*- coding: utf-8 -*-
"""从池页（wave3）里取 h7 的 4 组固定题读数。

h7 原来独立成页、独立收票，但没人去评；现在它的 4 组被嵌进池页每个变体
（`build_pool_specs.py --with-h7`），评者一次访问 = 10 池组 + 4 h7 组，
票落在同一个 tag（pool3_vNN）里，用 id 前缀 `h` 区分。

本脚本只做一件事：把这些票还原成 h7 的四组对照：
  p1 R102 vs 人类 / p2 R103 vs 人类 / p3 R102 vs R101 / p4 R103 vs R101。
不改判决、不做显著性（n 不足时只报计数）。

用法：python -X utf8 code/h7_from_pool.py [--wave 3]
"""
from __future__ import annotations

import argparse
import json
import sys
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

from h6_summary import resolve, rows_of  # noqa: E402

H7_NAMES = {"p1": "R102 vs 人类", "p2": "R103 vs 人类",
            "p3": "R102 vs R101", "p4": "R103 vs R101"}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--wave", default="3")
    a = ap.parse_args()

    idx = json.loads((ROOT / "results" / ("pool_index_v%s.json" % a.wave))
                     .read_text(encoding="utf-8"))["index"]
    keys = {}
    for f in (ROOT / "results" / ("eval_keys_v%s" % a.wave)).glob("pool%s_v*.json" % a.wave):
        keys.update(json.loads(f.read_text(encoding="utf-8")))

    h7 = {k: v for k, v in idx.items() if v.get("instrument") == "h7"}
    if not h7:
        raise SystemExit("!! index 里没有 instrument=h7 的条目；先带 --with-h7 重建")
    rows = rows_of("select uid,item,pick,ord from eval_answers where tag like 'pool%s%%'" % a.wave)
    rows = [r for r in rows if r["item"] in h7]
    print("h7 嵌入组：%d 个条目（%d 个变体 × 4）；已收到 %d 票 / %d 人"
          % (len(h7), len({v["variant"] for v in h7.values()}), len(rows),
             len({r["uid"] for r in rows})))

    per_pair = defaultdict(lambda: Counter())
    bad = 0
    for r in rows:
        it = r["item"]
        meta = h7[it]
        try:
            arm = resolve(keys, it, (r.get("pick") or "").strip(), int(r.get("ord") or 0))
        except (KeyError, ValueError):
            bad += 1
            continue
        per_pair[meta["h7_pair"]][arm] += 1
    if bad:
        print("⚠ %d 票对不上答案键，已跳过" % bad)

    print("\n%-4s %-16s %s" % ("组", "对照", "各臂被选次数（n）"))
    for pid in ("p1", "p2", "p3", "p4"):
        c = per_pair.get(pid, Counter())
        n = sum(c.values())
        detail = "  ".join("%s %d" % (k, v) for k, v in c.most_common()) or "—"
        print("%-4s %-16s %s（n=%d）" % (pid, H7_NAMES[pid], detail, n))

    print("\n按臂合计（被选为「更像真人」的次数）：")
    tot = Counter()
    for c in per_pair.values():
        tot.update(c)
    for arm, k in tot.most_common():
        print("  %-6s %d" % (arm, k))
    if len(rows) < 8:
        print("\n票数太少（<8），只作登记，不下结论。")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
