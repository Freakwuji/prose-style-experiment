# -*- coding: utf-8 -*-
"""五轮（r6–r10）的三难图：O3c（咬合）↑ × S1（承接词）→ 人位 × C（比喻）颜色。

论点：要把 O3c 推上去，模型只有两条捷径——**明喻**（C 轴升高，见 r5）或**承接词**（S1 冲高，见 r8/r10）。
人两条都不用：S1 40、O3c 55.9、C 1.4。这个角落没有任何一轮到达。
"""
import json
import statistics as st
import sys
from pathlib import Path

ROOT = Path(".")
sys.path.insert(0, "code")
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import cohesion as K
import cue_detect as C
import defect_axes as D
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.patheffects as pe
from build_pool_specs import human_anchors


def read(p):
    return p.read_text(encoding="utf-8-sig")


def head_o3c(t, n=20):
    ss = K.split_sents(t)
    return K.char_overlap("".join(ss[:n]))["O3c"] if len(ss) >= n else None


hum = [t if isinstance(t, str) else t[1] for t in human_anchors()]
n13 = [read(f) for f in sorted(Path("results/pool_200").glob("s*n13_*.md"))]

rows = []
for tag, label in [("人锚", "human"), ("N13", "N13")] + [
        ("r%d" % i, "r%d" % i) for i in range(1, 11)]:
    if tag == "人锚":
        texts = hum
    elif tag == "N13":
        texts = n13
    else:
        d = Path("results/pool_n19") / tag
        if not d.exists():
            continue
        texts = [read(f) for f in sorted(d.glob("s*c*.md"))]
    if not texts:
        continue
    o = [head_o3c(t) for t in texts]
    o = [x for x in o if x is not None]
    rows.append({"tag": tag, "label": label, "n": len(texts), "n_head": len(o),
                 "o3c": st.median(o) if o else None,
                 "s1": st.median([K.rates(t)["S1"] for t in texts]),
                 "c": st.median([D.rates(t)["C"] for t in texts]),
                 "c3": st.median([float(((C.score(t) or {}).get("C3") or {}).get("rate", 0) or 0)
                                  for t in texts])})
json.dump(rows, open("results/n19_threeway.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)

fig, ax = plt.subplots(figsize=(7.8, 5.8), dpi=160)
cmap = plt.get_cmap("YlOrRd")
vmax = max(r["c"] for r in rows) or 1
for r in rows:
    if r["o3c"] is None:
        continue
    is_h = r["tag"] == "人锚"
    is_base = r["tag"] == "N13"
    if is_h:
        ax.scatter([r["s1"]], [r["o3c"]], s=340, marker="*", c="#1f4e9c",
                   edgecolors="black", linewidths=.7, zorder=5)
    else:
        ax.scatter([r["s1"]], [r["o3c"]], s=95 if not is_base else 60,
                   c=[cmap(min(1.0, r["c"] / vmax))], edgecolors="#333", linewidths=.6, zorder=4)
    dy = 2.6 if not is_h else -5.0
    ax.annotate(r["label"], (r["s1"], r["o3c"]), textcoords="offset points",
                xytext=(7, dy if r["tag"] not in ("r5", "r8") else dy + 2.4), fontsize=8,
                color="#1f4e9c" if is_h else "#333", fontweight="bold" if is_h else "normal",
                path_effects=[pe.withStroke(linewidth=2.4, foreground="white")])

# 人目标位（S1 40、O3c 55.9）用虚线十字标出
ax.axhline(55.9, color="#1f4e9c", ls="--", lw=.7, alpha=.55)
ax.axvline(40.0, color="#1f4e9c", ls="--", lw=.7, alpha=.55)
ax.text(46, 58.6, "human corner: O3c 55.9 · S1 40 · C 1.4  (star, off colour scale)",
        fontsize=7.5, color="#1f4e9c",
        path_effects=[pe.withStroke(linewidth=2.4, foreground="white")])

ax.set_xlabel("S1  sentences opening with a connective (per 1000 sentences)  > more 'and then' glue",
              fontsize=8.5)
ax.set_ylabel("O3c  content-character chaining, first 20 sentences  > more human-like", fontsize=8.5)
ax.set_title("Lexical chaining is bought with either connectives (S1) or similes (C, colour) — never free", fontsize=9.5)
ax.grid(alpha=.25, linestyle=":")
ax.margins(x=.10, y=.10)
sm = plt.cm.ScalarMappable(cmap=cmap, norm=plt.Normalize(0, vmax))
fig.colorbar(sm, ax=ax, shrink=.8, pad=.02, label="C axis: simile rate (per 1000 characters)")
fig.tight_layout()
fig.savefig(Path("results/fig_n19_threeway.png"))
print("→ results/fig_n19_threeway.png ｜ results/n19_threeway.json")
for r in rows:
    print("  %-6s n=%2d/%2d  O3c %s  S1 %6.1f  C %.1f  C3 %.1f"
          % (r["label"], r["n_head"], r["n"], ("%.1f" % r["o3c"]) if r["o3c"] else "—",
             r["s1"], r["c"], r["c3"]))
