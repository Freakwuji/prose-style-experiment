# -*- coding: utf-8 -*-
"""§四1a 引号全池体检：扫 results/pool_n19 与 results/band_pool 全部子目录，
统计每个目录里引号不配对的稿子数（plans/139 的 bug 只修了 v4e→v4g，历史池未清）。"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.stdout.reconfigure(encoding="utf-8", errors="replace")


def main() -> int:
    out = {}
    for base_name in ("pool_n19", "band_pool"):
        base = ROOT / "results" / base_name
        if not base.exists():
            continue
        for d in sorted(base.iterdir()):
            if not d.is_dir():
                continue
            files = sorted(d.glob("*.md"))
            if not files:
                continue
            bad = 0
            for p in files:
                t = p.read_text(encoding="utf-8-sig")
                if t.count("“") != t.count("”"):
                    bad += 1
            out["%s/%s" % (base_name, d.name)] = {"n": len(files), "bad": bad,
                                                  "pct": round(100.0 * bad / len(files), 1)}
    rows = sorted(out.items(), key=lambda kv: -kv[1]["pct"])
    print("%-34s %6s %6s %6s" % ("目录", "n", "坏", "%"))
    for k, v in rows:
        if v["bad"]:
            print("%-34s %6d %6d %5.1f%%" % (k, v["n"], v["bad"], v["pct"]))
    clean = sum(1 for v in out.values() if not v["bad"])
    dirty = sum(1 for v in out.values() if v["bad"])
    print("\n共 %d 个有稿目录：干净 %d、带坏引号 %d" % (len(out), clean, dirty))
    print("带坏引号的总稿数：%d / %d" % (sum(v["bad"] for v in out.values()),
                                   sum(v["n"] for v in out.values())))
    json.dump(out, open(ROOT / "results" / "quote_audit.json", "w", encoding="utf-8"),
              ensure_ascii=False, indent=1)
    print("→ results/quote_audit.json")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
