"""族级重分析：把关键 `|d|` 对比改成"同配置多批均值 ± SE"（`plans/327`）。

动机：`plans/325/326` 证明单批/单对不可信 ⇒ 改用族均值，n 即该配置的实际批数。
"""
from __future__ import annotations

import json
import math
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
TIMELINE = ROOT / "results" / "qq_timeline.json"
OUT = ROOT / "results" / "qq_family_test.json"


def label(skel: str, fill: str) -> str:
    keys = set(str(fill).split(","))
    known = ["dense", "charhook", "nobare", "nb2", "holdobj", "zeroana", "lema3", "seam2", "long2"]
    hits = [k for k in known if k in keys]
    if fill == "base":
        return "空fill"
    if set(hits) == {"charhook", "holdobj", "nobare", "nb2", "lema3", "seam2"}:
        return "lean6"
    if set(hits) == {"dense", "charhook", "nobare", "nb2", "holdobj", "zeroana", "lema3", "seam2"}:
        return "8键"
    if "long2" in hits and len(hits) == 9:
        return "9键"
    return "+".join(hits) if hits else str(fill)[:24]


def main() -> int:
    d = json.loads(TIMELINE.read_text(encoding="utf-8"))
    fam = {}
    for k, rows in d["families"].items():
        skel, fill = k.split("|", 1)
        if skel != "state":
            continue
        lab = label(skel, fill)
        x = np.array([r["l2"] for r in rows], float)
        if lab in fam:  # 同标签多条目（填充串细节不同）合并
            fam[lab]["x"] = np.concatenate([fam[lab]["x"], x])
        else:
            fam[lab] = {"x": x, "n": 0}
        fam[lab]["n"] = len(fam[lab]["x"])
    print("%-14s %3s %8s %8s %10s" % ("配置", "n", "均值", "SD", "SE"))
    for k, v in sorted(fam.items(), key=lambda kv: kv[1]["x"].mean()):
        x = v["x"]
        sd = x.std(ddof=1) if len(x) > 1 else float("nan")
        se = sd / np.sqrt(len(x)) if len(x) > 1 else float("nan")
        print("%-14s %3d %8.3f %8.3f %10.3f" % (k, len(x), x.mean(), sd, se))
    print("\n=== 关键对比（族均值口径） ===")
    pairs = [("空fill", "lean6"), ("lean6", "8键"), ("lean6", "9键"), ("8键", "9键"),
             ("lean6", "+nobare"), ("lean6", "+holdobj"), ("8键", "9键")]
    res = {}
    seen = set()
    for a, b in pairs:
        if a not in fam or b not in fam or (a, b) in seen:
            continue
        seen.add((a, b))
        xa, xb = fam[a]["x"], fam[b]["x"]
        sa = xa.std(ddof=1) if len(xa) > 1 else np.nan
        sb = xb.std(ddof=1) if len(xb) > 1 else np.nan
        sds = [s for s in (sa, sb) if np.isfinite(s)]
        if not sds:
            continue
        sd_pool = float(np.sqrt(np.mean(np.square(sds))))
        se = sd_pool * np.sqrt(1 / len(xa) + 1 / len(xb))
        delta = float(xb.mean() - xa.mean())
        z = delta / se if se > 0 else float("nan")
        p = float(2 * (1 - 0.5 * (1 + math.erf(abs(z) / np.sqrt(2))))) if np.isfinite(z) else float("nan")
        res["%s->%s" % (a, b)] = {"n_a": len(xa), "n_b": len(xb), "mean_a": float(xa.mean()),
                                  "mean_b": float(xb.mean()), "delta": delta,
                                  "sd_pool": sd_pool, "se": float(se), "z": float(z), "p": p}
        print("%-10s → %-8s  Δ=%+7.3f  SE=%.3f  z=%+6.2f  p=%.4f  (n=%d/%d)"
              % (a, b, delta, se, z, p, len(xa), len(xb)))
    OUT.write_text(json.dumps({"families": {k: {"n": len(v["x"]), "mean": float(v["x"].mean()),
                                                "sd": float(v["x"].std(ddof=1)) if len(v["x"]) > 1 else None}
                                              for k, v in fam.items()},
                               "tests": res}, ensure_ascii=False, indent=1), encoding="utf-8")
    print("\n已写 %s" % OUT.name)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
