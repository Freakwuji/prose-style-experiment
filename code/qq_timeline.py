"""P71：**生成过程的时间线**——同一配置各批的 `|d|` 随时间排布，检验"块级 regime"（`plans/325`）。纯本地。"""
from __future__ import annotations

import json
import sys
from collections import defaultdict
from datetime import datetime
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
from qq_feat_cache import feats_tag  # noqa: E402

POOL = ROOT / "results" / "pool_n19"
HUMAN = ROOT / "results" / "qq_human_vs_gen2.json"
OUT = ROOT / "results" / "qq_timeline.json"
MIN_N = 100


def parse_dt(s: str):
    try:
        return datetime.strptime(s[:19], "%Y-%m-%dT%H:%M:%S")
    except Exception:
        return None


def main() -> int:
    d = json.loads(HUMAN.read_text(encoding="utf-8"))
    byw = defaultdict(list)
    for r in d["human"]:
        byw[r["w"]].append(r["x"])
    H = np.array([x for v in byw.values() for x in v], float)
    mu, sd = H.mean(0), H.std(0, ddof=1)
    rows = []
    for p in sorted(POOL.iterdir()):
        if not p.is_dir():
            continue
        fs = sorted(p.glob("*.meta.json"))
        if not fs:
            continue
        try:
            j = json.loads(fs[0].read_text(encoding="utf-8-sig"))
        except Exception:
            continue
        n = len(list(p.glob("*.md")))
        if n < MIN_N:
            continue
        when = parse_dt(str(j.get("generated_at", "")))
        if when is None:
            continue
        try:
            M = feats_tag(p.name)
        except Exception:
            continue
        if len(M) == 0:
            continue
        z = (M.mean(0) - mu) / sd
        rows.append({"tag": p.name, "skel": j.get("skel"), "fill": j.get("fill"),
                     "n": n, "t": when.isoformat(), "l2": round(float(np.linalg.norm(z)), 4),
                     "S1_z": round(float(z[2]), 4), "Bc_z": round(float(z[5]), 4)})
    rows.sort(key=lambda r: r["t"])
    print("%-22s %-7s %-22s %4s %6s %6s %6s" % ("批", "骨架", "填充(前22)", "n", "|d|", "S1_z", "Bc_z"))
    for r in rows:
        print("%-22s %-7s %-22s %4d %6.3f %+6.2f %+6.2f"
              % (r["tag"], (r["skel"] or "?")[:7], str(r["fill"])[:22], r["n"], r["l2"],
                 r["S1_z"], r["Bc_z"]))
    # 同配置（skel+fill）多批者，看组内随时间的台阶
    fam = defaultdict(list)
    for r in rows:
        fam[(r["skel"], r["fill"])].append(r)
    print("\n=== 同配置多批（≥2）的时间相邻差 ===")
    res = {"rows": rows, "families": {}}
    for k, v in fam.items():
        if len(v) < 2:
            continue
        print("%s / %s" % (k[0], str(k[1])[:40]))
        for a, b in zip(v, v[1:]):
            dl = b["l2"] - a["l2"]
            print("   %s → %s  |d| %.3f → %.3f (%+.3f)  S1 %.2f→%.2f  Bc %.2f→%.2f"
                  % (a["t"][11:16], b["t"][11:16], a["l2"], b["l2"], dl,
                     a["S1_z"], b["S1_z"], a["Bc_z"], b["Bc_z"]))
        res["families"]["%s|%s" % (k[0], k[1])] = [
            {kk: vv for kk, vv in r.items()} for r in v]
    # 全体的相邻时间差幅（不同配置混合，只看量级）
    steps = []
    for k, v in fam.items():
        for a, b in zip(v, v[1:]):
            steps.append(abs(b["l2"] - a["l2"]))
    if steps:
        print("\n同配置相邻差 |Δ|d||：均值 %.3f 中位 %.3f 最大 %.3f  n=%d"
              % (float(np.mean(steps)), float(np.median(steps)), float(np.max(steps)), len(steps)))
        res["_step_stats"] = {"mean": round(float(np.mean(steps)), 4),
                              "median": round(float(np.median(steps)), 4),
                              "max": round(float(np.max(steps)), 4), "n": len(steps)}
    OUT.write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
    print("已写 %s" % OUT.name)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
