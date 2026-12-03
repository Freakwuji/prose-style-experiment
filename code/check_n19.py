# -*- coding: utf-8 -*-
"""N19 五轮里最优的 r5（state/dense）对照校验：六轴不退化 + O3c 判别力 + 样本引用。"""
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

hum = [t if isinstance(t, str) else t[1] for t in human_anchors()]
n13 = [read(f) for f in sorted(ROOT.glob("results/pool_200/s*n13_*.md"))]
r5 = [read(f) for f in sorted(ROOT.glob("results/pool_n19/r5/s*c*.md"))]
assert r5, "r5 稿子不在"

print("== 六轴（缺陷，越大越差；N19-r5 vs N13，同场景口径）")
print("  %-6s %8s %8s %8s" % ("轴", "r5", "N13(全)", "变化"))
for ax in D.AXES:
    a = st.median([D.rates(t)[ax] for t in r5])
    b = st.median([D.rates(t)[ax] for t in n13])
    print("  %-6s %8.2f %8.2f %+8.2f" % (ax, a, b, a - b))

o5 = [K.char_overlap(t)["O3c"] for t in r5]
o13 = [K.char_overlap(t)["O3c"] for t in n13]
oh = [K.char_overlap(t)["O3c"] for t in hum]
print("\n== O3c 判别力")
print("  r5 %d 份 中位 %.1f ｜ N13 %d 份 %.1f ｜ 人锚 %d 段 %.1f"
      % (len(o5), st.median(o5), len(o13), st.median(o13), len(oh), st.median(oh)))
a1 = C.auc(o5, o13)
lo1, hi1 = C.boot_ci(o5, o13)
print("  r5 > N13：AUC %.3f（CI %.3f–%.3f，p=%.4g）" % (a1, lo1, hi1, C.perm_p(o5, o13)))
a2 = C.auc(oh, o5)
print("  人锚 > r5：AUC %.3f（越接近 1 说明人还是明显更好）" % a2)

# 逐份 O3c 是否都超过 N13 的 p90
p90 = sorted(o13)[int(.9 * len(o13))]
print("  r5 超过 N13 第 90 百分位（%.1f）的份数：%d/%d" % (p90, sum(1 for x in o5 if x > p90), len(o5)))

print("\n== r5 样例（s1c02 开头三段）")
txt = read(sorted(ROOT.glob("results/pool_n19/r5/s1c0*.md"))[1])
paras = [p for p in txt.split("\n") if p.strip()]
for p in paras[:3]:
    print("  " + p[:160])

# ---- 图：把 r5 加进权衡图
def pts(texts):
    out = []
    for t in texts:
        cu = C.score(t) or {}
        out.append((K.rates(t)["O3"], float((cu.get("C3") or {}).get("rate", 0) or 0),
                    K.char_overlap(t)["O3c"]))
    return out

fig, ax = plt.subplots(figsize=(7.8, 5.8), dpi=160)
GROUPS = [("Human anchors", pts(hum), "#1f4e9c", "o"),
          ("N13 device", pts(n13), "#b0b0b0", "."),
          ("N19 r1 chain/base", pts([read(f) for f in sorted(ROOT.glob("results/pool_n19/r1/s*c*.md"))]), "#2e8b57", "s"),
          ("N19 r5 state/dense", pts(r5), "#8b0000", "^")]
for label, P, color, mk in GROUPS:
    xs = [p[0] for p in P]; ys = [p[1] for p in P]
    size = 7 if mk == "." else 70
    ax.scatter(xs, ys, s=size, c=color, marker=mk, alpha=.5 if mk == "." else .95,
               edgecolors=None if mk == "." else "black", linewidths=.6, label="%s (n=%d)" % (label, len(P)))
    mx, my = st.median(xs), st.median(ys)
    ax.scatter([mx], [my], s=210, facecolors="none", edgecolors=color, linewidths=1.5)
    # 标签一律放在点云左侧空白（x<600 无点），各自错开，引线水平牵过去
    offs = {"Human anchors": (-168, 12), "N19 r5 state/dense": (-150, -14),
            "N19 r1 chain/base": (-128, 10), "N13 device": (-104, -12)}
    dx, dy = offs[label]
    lc = "#595959" if label == "N13 device" else color
    ax.annotate(label, xy=(mx, my), textcoords="offset points", xytext=(dx, dy), fontsize=8,
                color=lc, fontweight="bold",
                path_effects=[pe.withStroke(linewidth=2.8, foreground="white")],
                arrowprops=dict(arrowstyle="-", color=lc, lw=.9, shrinkA=2, shrinkB=4))
ax.set_xlabel("O3  no shared content between adjacent sentences (per 1000 pairs)  > worse")
ax.set_ylabel("C3  wording repetition at clause boundary (per 1000 clauses)  > worse")
ax.set_title("Two-stage generation (skeleton then fill) leaves the old trade-off line", fontsize=10)
ax.legend(fontsize=7.5, loc="upper right", framealpha=.9)
ax.margins(x=.14, y=.12)
ax.set_ylim(-8, 46)
ax.set_xlim(540, 1030)
ax.grid(alpha=.25, linestyle=":")
fig.tight_layout()
fig.savefig(ROOT / "results/fig_n19_tradeoff.png")
print("\n→ results/fig_n19_tradeoff.png")
json.dump({"r5_o3c_median": round(st.median(o5), 1), "n13_o3c_median": round(st.median(o13), 1),
           "human_o3c_median": round(st.median(oh), 1),
           "auc_r5_vs_n13": round(a1, 3), "ci": [round(lo1, 3), round(hi1, 3)],
           "auc_human_vs_r5": round(a2, 3), "r5_above_n13_p90": sum(1 for x in o5 if x > p90)},
          open("results/n19_r5_check.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print("→ results/n19_r5_check.json")
