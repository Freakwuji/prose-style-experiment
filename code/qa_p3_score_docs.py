# -*- coding: utf-8 -*-
"""`plans/391`：`edge_cv` 达人类下沿的文档是什么、有没有代价。

首次运行生成缓存 `results/qa_p3_docs.json`（73 臂 × 每臂前 200 篇的 9 轴 + edge_cv）。

用法：python -X utf8 code/qa_p3_score_docs.py
"""
from __future__ import annotations

import json
import re
import statistics as st
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import band_twoside as BS         # noqa: E402
import qa_p3_cvgate as G          # noqa: E402

SEPS = "，、；：,;:"
FLOOR = 0.496
CACHE = ROOT / "results" / "qa_p3_docs.json"
SCENE_RE = re.compile(r"^s(\d+)c\d+\.md$")
AX = ["len", "Bc", "C", "C2", "C3", "O3", "O3c", "S1", "ci"]


def build():
    rows = []
    for d in sorted((ROOT / "results" / "pool_n19").glob("a_*")):
        if not d.is_dir():
            continue
        fs = [f for f in sorted(d.glob("s*c*.md")) if ".skel" not in f.name and ".meta" not in f.name]
        if len(fs) < 60:
            continue
        mp = next(iter(d.glob("*.meta.json")), None)
        fill = ""
        if mp:
            try:
                fill = str(json.loads(mp.read_text(encoding="utf-8-sig")).get("fill", ""))[:120]
            except Exception:
                fill = ""
        for f in fs[:200]:
            t = f.read_text(encoding="utf-8-sig")
            try:
                feat = BS.feat(t)
            except Exception:
                continue
            m = SCENE_RE.match(f.name)
            rows.append(dict(arm=d.name, scene=int(m.group(1)) if m else 0, fill=fill,
                             ecv=G.edge_cv(t, SEPS), **{k: feat[k] for k in AX}))
    CACHE.write_text(json.dumps({"n": len(rows), "floor": FLOOR, "rows": rows},
                                ensure_ascii=False), encoding="utf-8")
    return rows


def mde2(a, b):
    n1, n2 = len(a), len(b)
    s1 = st.stdev(a) if n1 > 1 else 0.0
    s2 = st.stdev(b) if n2 > 1 else 0.0
    return 2.8 * (s1 * s1 / n1 + s2 * s2 / n2) ** 0.5


def main() -> int:
    if CACHE.exists():
        rows = json.loads(CACHE.read_text(encoding="utf-8"))["rows"]
        print("读缓存 %d 篇" % len(rows))
    else:
        rows = build()
        print("已建缓存 %d 篇 → %s" % (len(rows), CACHE.name))

    hi = [r for r in rows if r["ecv"] >= FLOOR]
    lo = [r for r in rows if r["ecv"] < FLOOR]
    print("高分 n=%d（%.2f%%） 其余 n=%d" % (len(hi), 100 * len(hi) / len(rows), len(lo)))

    print("\n=== J1 代价：别的轴是否更差 ===")
    for k in ("C3", "len", "O3c", "S1", "C", "Bc", "ci"):
        a = [r[k] for r in hi]
        b = [r[k] for r in lo]
        d = st.mean(a) - st.mean(b)
        m = mde2(a, b)
        print("  %-4s 高 %8.2f ／ 其余 %8.2f ⇒ Δ=%+7.2f MDE %6.2f z=%5.1f %s"
              % (k, st.mean(a), st.mean(b), d, m, abs(d) / m if m else 0,
                 "**显著**" if abs(d) > m else ""))
    inb = lambda r: 39.13 <= r["O3c"] <= 78.26
    ph, pl = sum(1 for r in hi if inb(r)) / len(hi), sum(1 for r in lo if inb(r)) / len(lo)
    print("  O3c 在带内比例：高 %.1f%% ／ 其余 %.1f%%" % (100 * ph, 100 * pl))
    d3 = st.mean([r["C3"] for r in hi]) - st.mean([r["C3"] for r in lo])
    m3 = mde2([r["C3"] for r in hi], [r["C3"] for r in lo])
    print("  J1 ⇒ %s" % ("拿节奏换顶针（C3 显著更高）" if d3 > m3 else
                         ("其他轴未见代价（C3 未超 MDE）" if abs(d3) <= m3 else "C3 显著更低（反向）")))

    print("\n=== J2 来源集中度 ===")
    byar = {}
    for r in hi:
        byar[r["arm"]] = byar.get(r["arm"], 0) + 1
    tot = {}
    for r in rows:
        tot[r["arm"]] = tot.get(r["arm"], 0) + 1
    top = sorted(byar.items(), key=lambda kv: -kv[1])[:6]
    for arm, k in top:
        print("  %-24s %3d/%3d = %5.1f%%（占全部高分的 %4.1f%%）"
              % (arm, k, tot[arm], 100 * k / tot[arm], 100 * k / len(hi)))
    share = top[0][1] / len(hi)
    print("  J2：最高臂份额 %.1f%% ⇒ %s" % (100 * share,
          "单配置现象" if share > 0.5 else "分散在多配置"))

    print("\n=== J3 场景 ===")
    for s in sorted({r["scene"] for r in rows}):
        g = [r for r in rows if r["scene"] == s]
        print("  场景 %-2s n=%4d 高分 %3d = %5.1f%%" % (s, len(g), sum(1 for r in g if r["ecv"] >= FLOOR),
              100 * sum(1 for r in g if r["ecv"] >= FLOOR) / len(g)))
    print("  全池 %.1f%%" % (100 * len(hi) / len(rows)))

    print("\n=== 配方串（高分占比 top）===")
    byf = {}
    for r in hi:
        key = "含long2" if "long2" in r["fill"] else ("含short2" if "short2" in r["fill"] else "其他")
        byf[key] = byf.get(key, 0) + 1
    print("  " + "  ".join("%s %d" % (k, v) for k, v in sorted(byf.items(), key=lambda kv: -kv[1])))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
