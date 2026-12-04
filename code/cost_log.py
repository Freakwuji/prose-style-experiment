# -*- coding: utf-8 -*-
"""D5 成本入账：把 token-guard 的读数与本轮实验条目合并成一张账。

token-guard 的读数是**每会话每小时的累计**，不进 git（会话结束即丢），
所以每次实验结束把读数落到 `results/cost_log.json`，并在总账里引用它。

用法：
  python -X utf8 code/cost_log.py --note "R323 C组" --tokens 8228 --cost 0.0447
  python -X utf8 code/cost_log.py --show
"""
from __future__ import annotations

import json
import sys
from datetime import datetime, timezone, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
R = ROOT / "results"
LOG = R / "cost_log.json"
TZ = timezone(timedelta(hours=8))


def load() -> dict:
    if LOG.exists():
        return json.loads(LOG.read_text(encoding="utf-8"))
    return {"note": "每会话读数，仅记录人工抄录的 token-guard 快照；不承诺完整", "entries": []}


def main() -> int:
    ap = __import__("argparse").ArgumentParser()
    ap.add_argument("--note")
    ap.add_argument("--tokens", type=int)
    ap.add_argument("--cost", type=float)
    ap.add_argument("--show", action="store_true")
    a = ap.parse_args()
    d = load()
    if a.note:
        d["entries"].append({"at": datetime.now(TZ).isoformat(timespec="seconds"),
                             "note": a.note, "hourly_tokens": a.tokens, "hourly_cost_cny": a.cost})
        LOG.write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding="utf-8", newline="")
        print("已记入 results/cost_log.json：%s（%s tokens / %.4f 元）" % (a.note, a.tokens, a.cost))
    tot = sum(e.get("hourly_cost_cny") or 0 for e in d["entries"])
    print("== 成本台账（%d 条）" % len(d["entries"]))
    for e in d["entries"]:
        print("   %s  %-28s %6s tokens  %.4f 元"
              % (e["at"][5:16], e["note"], e.get("hourly_tokens"), e.get("hourly_cost_cny") or 0))
    print("   合计记录 %.4f 元（仅快照，非全量）" % tot)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
