# -*- coding: utf-8 -*-
"""回报 B：两次独立运行合并估计（r23 n=30 + r25 n=40，同一配置）→ 八项相似度剖面。

图为英文标签（matplotlib 无中文字体，避免缺字方块）。
相似度 = min/max：100% = 与该量上的人锚完全一致。另标「over / under」说明方向。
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
from build_pool_specs import human_anchors


def read(p):
    return p.read_text(encoding="utf-8-sig")


def m8(texts):
    o = []
    for t in texts:
        ss = K.split_sents(t)
        if len(ss) >= 20:
            o.append(K.char_overlap("".join(ss[:20]))["O3c"])
    return {
        "O3c": st.median(o) if o else None,
        "O3": st.median([K.rates(t)["O3"] for t in texts]),
        "S1": st.median([K.rates(t)["S1"] for t in texts]),
        "C3": st.median([float(((C.score(t) or {}).get("C3") or {}).get("rate", 0) or 0) for t in texts]),
        "C2": st.median([float(((C.score(t) or {}).get("C2") or {}).get("rate", 0) or 0) for t in texts]),
        "C6": st.median([float(((C.score(t) or {}).get("C6") or {}).get("rate", 0) or 0) for t in texts]),
        "C": st.median([D.rates(t)["C"] for t in texts]),
        "Bc": st.median([D.rates(t)["Bc"] for t in texts]),
    }


hum = m8([t if isinstance(t, str) else t[1] for t in human_anchors()])
n13 = m8([read(f) for f in sorted(Path("results/pool_200").glob("s*n13_*.md"))])
import sys as _sys
_tags = _sys.argv[1:] or ["r26", "r29", "r30"]
pool = [read(f) for t in _tags for f in sorted(Path("results/pool_n19", t).glob("s*c*.md"))]
dev = m8(pool)

KEYS = ["O3c", "O3", "S1", "C3", "C2", "C6", "C", "Bc"]
LABEL = {
    "O3c": "O3c  char chaining between sentences  (higher = more human)",
    "O3": "O3   adjacent sentences with no shared content  (lower better)",
    "S1": "S1   sentences opening with a connective  (lower better)",
    "C3": "C3   sentence-boundary anaphora  (lower better)",
    "C2": "C2   runs of short clauses  (higher = more human)",
    "C6": "C6   bare verb/adjective predicates  (lower better)",
    "C":  "C    simile rate  (lower better)",
    "Bc": "Bc   subjectless clauses  (lower better)",
}


def sim(a, h):
    """100% = identical to the human anchor. Zero-human measures: any occurrence scores 0."""
    if a is None or h is None:
        return 0.0
    if h == 0:
        return 100.0 if a == 0 else 0.0
    if a == 0:
        return 0.0
    return 100.0 * min(abs(a), abs(h)) / max(abs(a), abs(h))


def tag(a, h):
    if a is None or h is None:
        return ""
    if h == 0:
        return "clean" if a == 0 else "%d×" % (a / max(h, 0.1),) if False else "present"
    r = a / h
    if 0.85 <= r <= 1.15:
        return "on target"
    return "%.1fx over" % r if r > 1 else "%.2fx under" % r


print("%-5s %8s %8s %8s" % ("量", "human", "N13", "device"))
for k in KEYS:
    print("%-5s %8.1f %8.1f %8.1f" % (k, hum[k], n13[k], dev[k]))
print("\n相似度（100% = 与人锚一致）")
for k in KEYS:
    print("  %-5s N13 %5.1f%% ｜ 装置 %5.1f%%  （%s）" % (k, sim(n13[k], hum[k]), sim(dev[k], hum[k]), tag(dev[k], hum[k])))

fig, ax = plt.subplots(figsize=(8.4, 5.0), dpi=170)
ys = list(range(len(KEYS)))[::-1]
s13 = [sim(n13[k], hum[k]) for k in KEYS]
sd = [sim(dev[k], hum[k]) for k in KEYS]
ax.barh([y + .21 for y in ys], s13, height=.36, color="#c2c2c2", edgecolor="#8a8a8a",
        label="N13 baseline (100 drafts)")
ax.barh([y - .21 for y in ys], sd, height=.36, color="#2f6fb2", edgecolor="#1b4b7d",
        label="N19 device %s (%d drafts)" % ("+".join(_tags), len(pool)))
ax.axvline(100, color="#1f4e9c", ls="--", lw=1.1)
ax.text(101, ys[0] + .05, "human", fontsize=7, color="#1f4e9c", va="center", rotation=90)

for y, v, k in zip(ys, sd, KEYS):
    ax.text(v - 1.5, y - .21, "%.0f%%" % v, va="center", ha="right", fontsize=7, color="white", fontweight="bold")
    ax.text(max(v, s13[ys.index(y)]) + 2, y, "%s  ·  %.1f vs %.1f" % (tag(dev[k], hum[k]), dev[k], hum[k]),
            va="center", fontsize=6.6, color="#333")
ax.set_yticks(ys)
ax.set_yticklabels([LABEL[k] for k in KEYS], fontsize=7.6)
ax.set_xlim(0, 152)
ax.set_xlabel("similarity to the human anchor on this measure   (100% = identical)", fontsize=8)
ax.set_title("Two-stage device after 25 rounds: eight measures vs a human anchor", fontsize=9.2)
ax.text(0.0, 1.02, "grey = one-shot baseline (100 drafts), blue = device (70 drafts); right text = device vs human raw values",
        transform=ax.transAxes, fontsize=7.2, color="#444")
ax.legend(fontsize=7.5, loc="center right", bbox_to_anchor=(1.0, 0.30), framealpha=.95)
ax.grid(axis="x", alpha=.25, linestyle=":")
fig.tight_layout()
fig.savefig("results/fig_device_profile.png")
json.dump({"human": hum, "n13": n13, "device": dev, "tags": _tags, "n": len(pool),
           "similarity": {k: {"n13": round(sim(n13[k], hum[k]), 1), "device": round(sim(dev[k], hum[k]), 1),
                              "tag": tag(dev[k], hum[k])} for k in KEYS}},
          open("results/device_profile.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print("\n→ results/fig_device_profile.png ｜ results/device_profile.json")
