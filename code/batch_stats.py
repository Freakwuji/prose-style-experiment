# -*- coding: utf-8 -*-
"""§四3 收尾分析：批的八轴命中率 + Wilson CI + 批间异质性（纯本地）。

用法：
    python -X utf8 code/batch_stats.py v66a v66b v66c
    python -X utf8 code/batch_stats.py v66a v66b v66c --relax-c3
    python -X utf8 code/batch_stats.py v66a v66b v66c --json results/batch_stats.json

口径：
  · 严格（默认）：干净稿 = C3==0 且 600≤篇幅≤900（沿用 plans/138）
  · 宽松（--relax-c3）：干净稿 = C3≤20 且 600≤篇幅≤900
    理由：人锚的 C3 阳性率是 25%（check_rounds 的 C3pos），「C3=0」比人还严。
"""
import json
import math
import statistics as st
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import cohesion as K            # noqa: E402
import cue_detect as C          # noqa: E402
import defect_axes as D         # noqa: E402
from check_rounds import ci_rate   # noqa: E402
from defect_axes import hz      # noqa: E402

H = {"O3c": 55.9, "O3": 636.2, "S1": 40.0, "C2": 128.1, "C": 1.39, "Bc": 1.99, "ci": 58.3}
COLS = ("O3c", "O3", "S1", "C2", "C", "Bc", "ci")
RELAX_C3 = "--relax-c3" in sys.argv


def feat(t: str) -> dict:
    g = lambda k: float(((C.score(t) or {}).get(k) or {}).get("rate", 0) or 0)  # noqa: E731
    from check_rounds import head_o3c
    o3c = head_o3c(t)
    return {"O3c": o3c if o3c is not None else K.char_overlap(t)["O3c"],
            "O3": K.rates(t)["O3"], "S1": K.rates(t)["S1"],
            "C2": g("C2"), "C3": g("C3"), "C": D.rates(t)["C"], "Bc": D.rates(t)["Bc"],
            "ci": ci_rate(t), "len": len(hz(t))}


def clean(f: dict) -> bool:
    if RELAX_C3:
        return f["C3"] <= 20 and 600 <= f["len"] <= 900
    return f["C3"] == 0 and 600 <= f["len"] <= 900


def one_side(f: dict) -> bool:
    return (45 <= f["O3c"] <= 68 and f["C2"] >= 90 and f["C"] <= 2.2
            and f["Bc"] <= 2.6 and 50 <= f["ci"] <= 68)


def two_side(f: dict) -> bool:
    return all(0.7 * v <= f[k] <= 1.4 * v for k, v in H.items())


def wilson(k: int, n: int) -> tuple:
    if n == 0:
        return (0.0, 0.0)
    z = 1.96
    p = k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return (max(0.0, c - h), min(1.0, c + h))


def main() -> int:
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    jout = None
    if "--json" in sys.argv:
        jout = Path(sys.argv[sys.argv.index("--json") + 1])
    out = {"relax_c3": RELAX_C3, "batches": {}, "per_scene": {}}
    mode = "宽松 C3≤20" if RELAX_C3 else "严格 C3=0"
    print("口径：%s\n" % mode)
    print("%-10s %5s %6s %6s %7s %7s %7s %7s %8s" % ("批", "n", "干净", "干净率", "单边", "双边",
                                                     "单边%", "双边%", "Bc中位"))
    tot = {"clean": 0, "one": 0, "two": 0}
    for tag in args:
        d = ROOT / "results" / "pool_n19" / tag
        files = sorted(d.glob("*.md")) if d.exists() else []
        if not files:
            print("%-10s  无稿" % tag)
            continue
        fs = [feat(p.read_text(encoding="utf-8-sig")) for p in files]
        cs = [f for f in fs if clean(f)]
        o = sum(1 for f in cs if one_side(f))
        tw = sum(1 for f in cs if two_side(f))
        lo1, hi1 = wilson(o, len(cs))
        lo2, hi2 = wilson(tw, len(cs))
        bc = st.median([f["Bc"] for f in cs]) if cs else float("nan")
        print("%-10s %5d %6d %5.0f%% %7d %7d %6.1f%% %6.1f%% %8.2f"
              % (tag, len(fs), len(cs), 100 * len(cs) / len(fs), o, tw,
                 100 * o / max(len(cs), 1), 100 * tw / max(len(cs), 1), bc))
        print("           └ 单边 95%%CI [%.1f, %.1f] ｜ 双边 95%%CI [%.1f, %.1f]"
              % (100 * lo1, 100 * hi1, 100 * lo2, 100 * hi2))
        out["batches"][tag] = {"n": len(fs), "clean": len(cs), "one": o, "two": tw,
                               "bc_med": round(bc, 3),
                               "ci_one": [round(100 * lo1, 1), round(100 * hi1, 1)],
                               "ci_two": [round(100 * lo2, 1), round(100 * hi2, 1)],
                               "med": {k: round(st.median([f[k] for f in cs]), 1) if cs else None
                                       for k in COLS}}
        tot["clean"] += len(cs)
        tot["one"] += o
        tot["two"] += tw
        per = {}
        for f, p in zip(fs, files):
            if not clean(f):
                continue
            s = p.name[1]
            per.setdefault(s, [0, 0])
            per[s][1] += 1
            per[s][0] += two_side(f)
        out["per_scene"][tag] = {k: v for k, v in sorted(per.items())}

    if tot["clean"]:
        lo, hi = wilson(tot["two"], tot["clean"])
        print("\n合计：干净 %d ｜ 单边 %d（%.1f%%）｜ 双边 %d（%.1f%%，95%%CI %.1f–%.1f%%）"
              % (tot["clean"], tot["one"], 100 * tot["one"] / tot["clean"],
                 tot["two"], 100 * tot["two"] / tot["clean"], 100 * lo, 100 * hi))
        out["pooled"] = {"clean": tot["clean"], "one": tot["one"], "two": tot["two"],
                         "two_pct": round(100 * tot["two"] / tot["clean"], 2),
                         "ci_two": [round(100 * lo, 1), round(100 * hi, 1)]}

    ks = [b["two"] for b in out["batches"].values()]
    ns = [b["clean"] for b in out["batches"].values()]
    if len(ks) >= 2 and sum(ns) > 0:
        p = sum(ks) / sum(ns)
        chi2 = (sum((k - p * n) ** 2 / (p * n) for k, n in zip(ks, ns) if p * n)
                if 0 < p < 1 else 0.0)
        print("批间异质性（双边）：chi2 = %.2f（df=%d，p_hat=%.3f）" % (chi2, len(ks) - 1, p))
        out["heterogeneity"] = {"chi2_two": round(chi2, 2), "df": len(ks) - 1,
                                "p_hat": round(p, 4)}
    if jout:
        jout.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
        print("→ %s" % jout)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
