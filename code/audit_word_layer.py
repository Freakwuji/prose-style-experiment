# -*- coding: utf-8 -*-
"""零生成审计：刘慈欣参照池 vs 全部 AI 样本，在同一把尺子上比词法/标点/篇章三层。

用途：在生成任何新样本之前，先确认「哪几条判据真的有区分力」，
避免又出现「我自挑的轴对方根本不偏」这种事后才发现的问题。

只读。输出 results/style_lc.json。
"""
import json
import statistics as st
import sys
from pathlib import Path

ROOT = Path(r"D:\My World\Study\项目\文风")
sys.path.insert(0, str(ROOT / "code"))

import corpus_pools as cp                      # noqa: E402
from split_liucixin import SRC, split_works     # noqa: E402
from style_dims import style_dims, NEW_DIMS, BASE_DIMS  # noqa: E402

DIMS = BASE_DIMS + NEW_DIMS
RES = ROOT / "results"
OUT = RES / "style_lc.json"


def load_reference() -> list:
    text = SRC.read_text(encoding="utf-8-sig", errors="replace")
    _, works, _ = split_works(text)
    by = {w["num"]: w for w in works}
    pools = json.loads((RES / "corpus_pools.json").read_text(encoding="utf-8"))
    nums = pools["pools"]["reference"]["nums"]
    rows = []
    for n in nums:
        body, _ = cp.clean(by[n]["body"], n)
        d = style_dims(body)
        d["id"] = f"W{n:02d}"
        rows.append(d)
    return rows


def load_ai() -> list:
    rows = []
    for d in sorted(RES.glob("samples*")):
        if not d.is_dir():
            continue
        for f in sorted(d.glob("*.md")):
            if f.name.startswith("_"):
                continue
            txt = f.read_text(encoding="utf-8", errors="replace")
            if len(txt) < 200:
                continue
            m = style_dims(txt)
            m["id"] = f"{d.name}/{f.stem}"
            rows.append(m)
    return rows


def agg(rows, dim):
    xs = [r[dim] for r in rows if dim in r]
    if not xs:
        return None
    q = st.quantiles(xs, n=4) if len(xs) >= 4 else [xs[0], st.median(xs), xs[-1]]
    return {"n": len(xs), "mean": round(sum(xs) / len(xs), 4), "sd": round(st.pstdev(xs), 4),
            "median": round(st.median(xs), 4), "p25": round(q[0], 4), "p75": round(q[2], 4),
            "min": round(min(xs), 4), "max": round(max(xs), 4)}


def main() -> int:
    ref = load_reference()
    ai = load_ai()
    print(f"reference works={len(ref)}  AI samples={len(ai)}")

    out = {"reference": {"n": len(ref), "ids": [r["id"] for r in ref]},
           "ai": {"n": len(ai)}, "dims": {}}
    print(f"\n{'维度':<24}{'刘慈欣 mean(sd)':>22}{'AI 中位[IQR]':>26}{'AI>刘均值':>10}{'d':>7}")
    for dim in DIMS:
        a, b = agg(ref, dim), agg(ai, dim)
        if not a or not b:
            continue
        d = (b["mean"] - a["mean"]) / (a["sd"] or 1e-9)
        over = sum(1 for r in ai if r.get(dim, 0) > a["mean"]) / len(ai)
        out["dims"][dim] = {"reference": a, "ai": b, "cohen_d": round(d, 3),
                            "ai_share_above_ref_mean": round(over, 3)}
        print(f"{dim:<24}{a['mean']:>12.3f}({a['sd']:.3f})   "
              f"{b['median']:>10.3f}[{b['p25']:.3f},{b['p75']:.3f}]   "
              f"{over:>9.2%}{d:>7.2f}")

    OUT.write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\n-> {OUT}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
