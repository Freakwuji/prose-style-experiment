# -*- coding: utf-8 -*-
"""衔接—顶针的权衡曲线：把所有人写稿/机器稿放在 (O3, C3) 平面里看。

论点：机器能到「不衔接」也能到「机械衔接」，但两者之间的**那个角**（O3 低且 C3 也低）
只有人占着。图存 results/fig_cohesion_tradeoff.png（英文标注，避免字体缺字）。
"""
import json
import sys
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
sys.path.insert(0, "code")
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.patheffects as pe
import statistics as st

import cohesion as K
import cue_detect as C
from build_pool_specs import human_anchors

ROOT = Path(".")


def one(t: str) -> tuple[float, float]:
    r = K.rates(t)
    cu = C.score(t) or {}
    c3 = float((cu.get("C3") or {}).get("rate", 0) or 0)
    return r["O3"], c3


GROUPS = [
    ("Human anchors (n=%d)", [t if isinstance(t, str) else t[1] for t in human_anchors()], "#1f4e9c", "o"),
    ("N13 (n=%d)", [f.read_text(encoding="utf-8-sig") for f in sorted(ROOT.glob("results/pool_200/s*n13_*.md"))], "#b0b0b0", "."),
    ("N14 (n=%d)", [f.read_text(encoding="utf-8-sig") for f in sorted(ROOT.glob("results/pool_200/s*n14_*.md"))], "#d0b060", "."),
    ("C-a cohesion-first (n=%d)", [f.read_text(encoding="utf-8-sig") for f in sorted(ROOT.glob("results/pool_c18/s*c*.md"))], "#2e8b57", "s"),
    ("C-b retuned (n=%d)", [f.read_text(encoding="utf-8-sig") for f in sorted(ROOT.glob("results/pool_c18b/s*c*.md"))], "#8b0000", "^"),
]

fig, ax = plt.subplots(figsize=(7.6, 5.6), dpi=160)
summary = {}
for label, texts, color, marker in GROUPS:
    pts = [one(t) for t in texts]
    xs = [p[0] for p in pts]
    ys = [p[1] for p in pts]
    if marker == ".":
        ax.scatter(xs, ys, s=7, c=color, alpha=.45, linewidths=0, label=label % len(texts), zorder=1)
    else:
        ax.scatter(xs, ys, s=64, c=color, marker=marker, edgecolors="black", linewidths=.6,
                   label=label % len(texts), zorder=3)
    mx, my = st.median(xs), st.median(ys)
    summary[label % len(texts)] = {"o3": round(mx, 1), "c3": round(my, 1), "n": len(texts)}
    short = label.split(" (")[0]
    dx, dy = {"Human anchors": (-64, 10), "N13": (-30, -14), "N14": (8, -14),
              "C-a cohesion-first": (6, 12), "C-b retuned": (-72, 8)}.get(short, (7, 6))
    ax.annotate(short, (mx, my), textcoords="offset points", xytext=(dx, dy),
                fontsize=8, color=color, fontweight="bold",
                path_effects=[pe.withStroke(linewidth=2.6, foreground="white")], zorder=4)
    ax.scatter([mx], [my], s=200, facecolors="none", edgecolors=color, linewidths=1.4, zorder=2)

ax.set_xlabel("O3  no-shared-content between adjacent sentences  (per 1000 sentence pairs)  > worse")
ax.set_ylabel("C3  literal anaphora / wording repetition at clause boundary  (per 1000 clauses)  > worse")
ax.set_title("Lexical cohesion vs repetition: humans sit in a corner no device reaches", fontsize=10)
ax.legend(fontsize=7.5, loc="upper right", framealpha=.9)
ax.margins(x=.16, y=.10)
ax.grid(alpha=.25, linestyle=":")
hx, hy = st.median([one(t if isinstance(t, str) else t[1])[0] for t in human_anchors()]), \
         st.median([one(t if isinstance(t, str) else t[1])[1] for t in human_anchors()])
ax.axvline(hx, color="#1f4e9c", lw=.8, ls="--", alpha=.6)
ax.axhline(hy, color="#1f4e9c", lw=.8, ls="--", alpha=.6)
ax.text(hx + 12, hy + 1.2, "human median", fontsize=7, color="#1f4e9c")
out = ROOT / "results/fig_cohesion_tradeoff.png"
fig.tight_layout()
fig.savefig(out)
print("→", out)
for k, v in summary.items():
    print("  %-30s O3 %6.1f  C3 %5.1f  (n=%d)" % (k, v["o3"], v["c3"], v["n"]))
(ROOT / "results/cohesion_tradeoff.json").write_text(
    json.dumps(summary, ensure_ascii=False, indent=1), encoding="utf-8")
