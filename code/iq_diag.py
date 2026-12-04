# -*- coding: utf-8 -*-
"""R344 诊断：不看配额门，直接测每件的句长结构。

用途：`iq` 臂的 12 次派单全部因上下文耗尽而失败，需要判断
"是模型写不出这个带" 还是 "agent 被自检流程拖死"。
本脚本对目录里**每一件**都出数（合格与否都算），所以能看到
"去自检"的最小派单能不能落到带上。

用法：
  python -X utf8 code/iq_diag.py results/gen_v9/iq
"""
from __future__ import annotations

import re
import statistics as st
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import _gen_v6_c2_check as g                      # noqa: E402
import metric_screen as M                         # noqa: E402
from clause_density import per_text                # noqa: E402
from metrics_v2 import hz, sents                  # noqa: E402

HUMAN = {"sent_mean": 25.63, "sent_p90": 46.11, "n45": 6.0}


def one(p: Path) -> dict:
    t = p.read_text(encoding="utf-8")
    ss = sents(t)
    r = g.fn_report(p.name, t)
    return {
        "file": p.name,
        "cjk": r["cjk"],
        "paras": r["paras"],
        "nsent": len(ss),
        "sent_mean": st.mean([hz(s) for s in ss]) if ss else 0.0,
        "sent_p90": M._pctl([hz(s) for s in ss], 0.90) if ss else 0.0,
        "n45": sum(1 for s in ss if hz(s) >= 45),
        "n45_55": sum(1 for s in ss if 45 <= hz(s) <= 55),
        "dial": r["dial"],
        "punct_dens": r["punct_dens"],
        "clause_per_1000": per_text(t)["clause_per_1000"],
    }


def main() -> int:
    d = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "results" / "gen_v9" / "iq_failed"
    rows = [one(p) for p in sorted(d.glob("*.md"))]
    if not rows:
        print("没有文件")
        return 1
    print("%-8s %6s %4s %5s %8s %8s %5s %6s %7s %8s"
          % ("文件", "汉字", "段", "句数", "均长", "p90", "45+", "45-55", "对话", "分句/千"))
    for r in rows:
        print("%-8s %6d %4d %5d %8.2f %8.2f %5d %6d %7.4f %8.1f"
              % (r["file"], r["cjk"], r["paras"], r["nsent"], r["sent_mean"],
                 r["sent_p90"], r["n45"], r["n45_55"], r["dial"], r["clause_per_1000"]))
    if len(rows) > 1:
        print("\n批均值：均长 %.2f（人类 %.2f）｜p90 %.2f（人类 %.2f）｜45+句 %.2f（人类 %.0f）"
              % (st.mean([r["sent_mean"] for r in rows]), HUMAN["sent_mean"],
                 st.mean([r["sent_p90"] for r in rows]), HUMAN["sent_p90"],
                 st.mean([r["n45"] for r in rows]), HUMAN["n45"]))
    print("\n预注册带：均长 [24,27] ｜ p90 [40,52] ｜ 45+句 ≥4")
    inb = [r["file"] for r in rows if 24 <= r["sent_mean"] <= 27]
    print("均长落带：%s" % (inb or "无"))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
