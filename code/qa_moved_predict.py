# -*- coding: utf-8 -*-
"""`plans/622`：`A186` 的双峰里，「改得动」（|ΔO3c| >= 10）由什么预测？——把盘上所有 weave3 剂量汇总（0 calls）。"""
import json
import math
import statistics as st
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
import band_twoside as BS  # noqa: E402
import gen_pool_n19 as G   # noqa: E402

LO = 39.13
rows = []
for mp in sorted((ROOT / "results" / "pool_n19").glob("*/*.meta.json")):
    try:
        m = json.loads(mp.read_text(encoding="utf-8"))
    except Exception:
        continue
    if "o3c_before" not in m or "o3c_after" not in m:
        continue
    kind = "weave3" if m.get("weave3") else ("weave2" if m.get("weave2") else ("targeted" if m.get("targeted") else "other"))
    md = mp.parent / mp.name.replace(".meta.json", "")
    cjk = None
    if md.exists():
        try:
            cjk = G.CJK(md.read_text(encoding="utf-8-sig"))
        except Exception:
            cjk = None
    rows.append({
        "arm": mp.parent.name, "name": mp.name.split(".")[0], "kind": kind,
        "before": m["o3c_before"], "after": m["o3c_after"],
        "delta": m["o3c_after"] - m["o3c_before"],
        "deficit": m.get("deficit", LO - m["o3c_before"]),
        "n_mid": m.get("n_mid"), "cjk": cjk,
        "moved": 1 if abs(m["o3c_after"] - m["o3c_before"]) >= 10 else 0,
        "entered": 1 if LO <= m["o3c_after"] <= 78.26 else 0,
    })

print("总剂量记录 %d 条；按工序：%s" % (len(rows), {k: sum(1 for r in rows if r["kind"] == k) for k in sorted({r["kind"] for r in rows})}))

w3 = [r for r in rows if r["kind"] in ("weave3", "targeted")]
print("\n=== weave3/targeted：%d 条 ===" % len(w3))
print("改得动率 %.1f%%（%d/%d）；回带率 %.1f%%" % (
    100 * sum(r["moved"] for r in w3) / len(w3), sum(r["moved"] for r in w3), len(w3),
    100 * sum(r["entered"] for r in w3) / len(w3)))
print("ΔO3c 中位 %+.2f 均值 %+.2f ｜ >0 的占 %.0f%%" % (
    st.median([r["delta"] for r in w3]), st.mean([r["delta"] for r in w3]),
    100 * sum(1 for r in w3 if r["delta"] > 0) / len(w3)))


def terc(name, key):
    vals = [r for r in w3 if r[key] is not None]
    vals.sort(key=lambda r: r[key])
    n = len(vals)
    if n < 6:
        print("\n-- 跳过 %s（样本 %d）" % (name, n))
        return
    cut1, cut2 = vals[n // 3][key], vals[2 * n // 3][key]
    print("\n-- 按 %s 三分位（切点 %.2f / %.2f）" % (name, cut1, cut2))
    for lo_i, hi_i, lab in ((0, n // 3, "低"), (n // 3, 2 * n // 3, "中"), (2 * n // 3, n, "高")):
        seg = vals[lo_i:hi_i]
        if not seg:
            continue
        p = sum(r["moved"] for r in seg) / len(seg)
        print("   %s（%s %5.1f–%5.1f，n=%2d）：改得动 %.0f%% ｜回带 %.0f%% ｜Δ中位 %+.1f"
              % (lab, name, seg[0][key], seg[-1][key], len(seg), 100 * p,
                 100 * sum(r["entered"] for r in seg) / len(seg), st.median([r["delta"] for r in seg])))


terc("缺口", "deficit")
terc("中段句对数 n_mid", "n_mid")
terc("字数", "cjk")


def pb(key):
    vals = [(r[key], r["moved"]) for r in w3 if r[key] is not None]
    n = len(vals)
    mx = sum(v[0] for v in vals) / n
    my = sum(v[1] for v in vals) / n
    sx = math.sqrt(sum((v[0] - mx) ** 2 for v in vals) / n)
    sy = math.sqrt(sum((v[1] - my) ** 2 for v in vals) / n)
    if sx == 0 or sy == 0:
        return 0.0
    return sum((v[0] - mx) * (v[1] - my) for v in vals) / n / (sx * sy)


print("\n-- 点二列相关（与「改得动」）")
for k in ("deficit", "n_mid", "cjk"):
    print("   r(%s) = %+.3f" % (k, pb(k)))

by_arm = {}
for r in w3:
    by_arm.setdefault(r["arm"], []).append(r)
print("\n-- 按臂（n>=5）")
for a, seg in sorted(by_arm.items(), key=lambda kv: -len(kv[1])):
    if len(seg) < 5:
        continue
    print("   %-18s n=%2d 改得动 %3.0f%% 回带 %3.0f%% Δ中位 %+.1f" % (
        a, len(seg), 100 * sum(r["moved"] for r in seg) / len(seg),
        100 * sum(r["entered"] for r in seg) / len(seg), st.median([r["delta"] for r in seg])))
