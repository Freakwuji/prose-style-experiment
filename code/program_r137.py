# -*- coding: utf-8 -*-
"""R137（零 API）：1–100 口径的实际档位分布 —— 它到底是一把几档的尺子？"""
from __future__ import annotations

import collections
import statistics as st
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
import program_r53 as P  # noqa: E402


def main():
    doc = P.load()
    by_round = {}
    for rnd in ("R123", "R126", "R136", "R131", "R133", "R135"):
        vals = [v["score"] for v in doc["data"].get(rnd, {}).values()
                if isinstance(v, dict) and v.get("score")]
        if vals:
            by_round[rnd] = vals
    allv = [x for vs in by_round.values() for x in vs]
    cnt = collections.Counter(allv)
    print(f"  1–100 口径共 {len(allv)} 个读数，出现 {len(cnt)} 个不同档位：")
    for val, n in sorted(cnt.items()):
        print(f"    {val:>3} 分：{n:>3} 次  {'█' * min(n, 40)}")
    print(f"\n  档位数 / 读数 = {len(cnt)}/{len(allv)}；"
          f"若为连续刻度，期望档位数接近读数数")
    groups = {
        "real_刘": [v["score"] for v in doc["data"].get("R126", {}).values()
                    if isinstance(v, dict) and k(a=v) is None] if False else [],
    }
    del groups
    for tag, rnd in (("real_刘", "R126"), ("d_uneven", "R126"), ("meta", "R126")):
        vals = [v["score"] for k, v in doc["data"].get(rnd, {}).items()
                if isinstance(v, dict) and v.get("score") and k.startswith(tag + "|")]
        if vals:
            print(f"  {tag:<10} n={len(vals)} 档位={sorted(set(vals))} 均值={st.mean(vals):.1f}")


def k(**kw):  # 占位，避免上面的写法报错
    return None


if __name__ == "__main__":
    main()
