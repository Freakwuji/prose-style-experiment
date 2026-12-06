"""窗口分块重分析：**以"窗口"为单位**做配对检验，避免把同窗口的多批当独立样本（`plans/327`）。"""
from __future__ import annotations

import json
import sys
from datetime import datetime
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
TIMELINE = ROOT / "results" / "qq_timeline.json"
OUT = ROOT / "results" / "qq_block_test.json"


def fam_labels(fill: str) -> str | None:
    if fill == "base":
        return "空fill"
    keys = set(str(fill).split(","))
    if keys == {"charhook", "holdobj", "nobare", "nb2", "lema3", "seam2"}:
        return "lean6"
    if "long2" in keys and len(keys) == 9:
        return "9键"
    return None


def load() -> dict[str, list[tuple[datetime, float]]]:
    d = json.loads(TIMELINE.read_text(encoding="utf-8"))
    out: dict[str, list] = {}
    for k, rows in d["families"].items():
        skel, fill = k.split("|", 1)
        if skel != "state":
            continue
        lab = fam_labels(fill)
        if lab is None:
            continue
        for r in rows:
            try:
                t = datetime.strptime(r["t"][:19], "%Y-%m-%dT%H:%M:%S")
            except Exception:
                continue
            out.setdefault(lab, []).append((t, float(r["l2"])))
    for v in out.values():
        v.sort()
    return out


def blocks(data, a, b, gap_h=3.0):
    """把 a/b 两族按时间聚成块，返回块内各自的均值。"""
    pts = [(t, "A", v) for t, v in data[a]] + [(t, "B", v) for t, v in data[b]]
    pts.sort()
    groups, cur = [], [pts[0]] if pts else []
    for p in pts[1:]:
        if (p[0] - cur[-1][0]).total_seconds() / 3600 <= gap_h:
            cur.append(p)
        else:
            groups.append(cur)
            cur = [p]
    if cur:
        groups.append(cur)
    out = []
    for g in groups:
        av = [v for _, s, v in g if s == "A"]
        bv = [v for _, s, v in g if s == "B"]
        if av and bv:
            out.append((g[0][0], g[-1][0], float(np.mean(av)), float(np.mean(bv)), len(av), len(bv)))
    return out


def main() -> int:
    data = load()
    for k, v in sorted(data.items()):
        print("%-8s %2d 批  均值 %.3f" % (k, len(v), np.mean([x for _, x in v])))
    res = {}
    gap_h = float(sys.argv[1]) if len(sys.argv) > 1 else 1.0
    for a, b in (("空fill", "lean6"), ("lean6", "9键")):
        print("\n=== %s vs %s（窗口分块，gap≤%.2fh）===" % (a, b, gap_h))
        bl = blocks(data, a, b, gap_h)
        ds = []
        for t0, t1, ma, mb, na, nb in bl:
            d = mb - ma
            ds.append(d)
            print("  块 %s–%s  %s=%.3f(n%d)  %s=%.3f(n%d)  Δ=%+.3f"
                  % (t0.strftime("%m-%d %H:%M"), t1.strftime("%H:%M"), a, ma, na, b, mb, nb, d))
        ds = np.array(ds)
        if len(ds) >= 2:
            se = ds.std(ddof=1) / np.sqrt(len(ds))
            t = ds.mean() / se
            try:
                from scipy import stats
                p = float(2 * stats.t.sf(abs(t), len(ds) - 1))
            except Exception:
                p = float("nan")
            print("  ⇒ %d 块：Δ 均值 %+.3f  SD %.3f  SE %.3f  t=%.2f  p=%.4f"
                  % (len(ds), ds.mean(), ds.std(ddof=1), se, t, p))
            res["%s->%s" % (a, b)] = {"n_blocks": int(len(ds)), "mean": float(ds.mean()),
                                      "sd": float(ds.std(ddof=1)), "se": float(se),
                                      "t": float(t), "p": p,
                                      "blocks": [round(float(x), 4) for x in ds]}
        else:
            print("  ⇒ 只有 %d 个可用块" % len(ds))
            res["%s->%s" % (a, b)] = {"n_blocks": int(len(ds)), "blocks": [round(float(x), 4) for x in ds]}
        print("  （naive 族均值口径会把同窗口多批当独立样本，n 虚高 ⇒ 本节以块为单位）")
    OUT.write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
    print("\n已写 %s" % OUT.name)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
