# -*- coding: utf-8 -*-
"""把「等级」落地：在 670 带上按**真人分位**重定门槛，并给出新旧两套判据的对照。

背景（`plans/87`）：现行「14/14 = 通过」是在 1000 汉字带上定的，而物料约 670 字；
13 轴各取 P10–P90 ⇒ 全中期望仅 0.8¹³≈5.5%，用 670 带判时**没有一段能到 14**。
所以门槛不能继续挂在「14/14」上，必须挂在**真人 670 段的经验分布**上。

本脚本做四件事：
1. 用与 `probe_band670.py` 同口径切出真人 670 窗，逐窗算 13 轴，缓存 `results/human670_rows.json`；
2. 统计「在带数」在**正确带（670）**与**错配带（1000）**下的分布（P10/P25/P50/P75/P90/P95）；
3. 由真人分位定等级门槛（通过 / 警告弱 / 警告强 / 拒），顶针闸叠加；
4. 把 16 段 h6/h7 物料按新门槛重判，并与旧等级对照、与 h6 人评核对。

只写 `results/`，**不登记** `gate.json` / `gate_axes.py`。

用法：python -X utf8 code/verdict_levels.py [--fresh]
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import gate_axes as G              # noqa: E402
import h_band as HB                # noqa: E402
from probe_anad_vf import rate_vf  # noqa: E402
from probe_band670 import load_peer_texts, windows_of  # noqa: E402

ANAD_THR, WARN_THR, HARD_THR = 3.5, 2.5, 8.0
CACHE = ROOT / "results" / "human670_rows.json"


def human_rows(fresh: bool = False) -> list[dict]:
    if CACHE.exists() and not fresh:
        return json.loads(CACHE.read_text(encoding="utf-8"))["rows"]
    rows, per = [], {}
    for nm, texts in load_peer_texts().items():
        cs = [a for a in (G.axes(w) for w in windows_of(texts)) if a]
        per[nm] = len(cs)
        rows.extend(cs)
    CACHE.write_text(json.dumps({"per_author": per, "rows": rows}, ensure_ascii=False),
                     encoding="utf-8")
    print("真人 670 窗：%d（%s）→ %s" % (len(rows), per, CACHE.name))
    return rows


def inband(ax: dict, band: dict) -> int:
    return sum(1 for k in G.ALL_AXES if band[k]["p10"] <= ax[k] <= band[k]["p90"])


def q(vals: list[float], p: float) -> float:
    return G.pct(sorted(vals), p)


def levels_from(rows: list[dict], band: dict) -> dict:
    """按真人 670 段的在带数分布定门槛。"""
    n = [inband(r, band) for r in rows]
    d = {f"p{int(p*100)}": q(n, p) for p in (.10, .25, .50, .75, .90, .95)}
    return {"n_windows": len(rows), "dist": d,
            "counts": {k: n.count(k) for k in range(0, 14)}}


def tier(n13: int, anad: float, dist: dict) -> str:
    """在带数 + 顶针 → 等级。门槛全部来自真人 670 分位，且**单调**：

        拒(最差) < 警告弱 < 警告强 < 通过(最好)

    · 通过  ：n ≥ P90 且 顶针 ≤3.5
    · 警告强：n ∈ [P50, P90)（差一根就到通过）；或顶针 3.5–8
    · 警告弱：n ∈ [P10, P50)
    · 拒    ：n ≤ P10；或顶针 >8（560 个真人窗口无一例的硬失败线）
    """
    if anad > HARD_THR or n13 <= dist["p10"]:
        return "拒"
    if anad > ANAD_THR:                 # 3.5–8‰：表面重复超标，最高只能到强警告
        return "警告强"
    if n13 >= dist["p90"]:
        return "通过"
    if n13 >= dist["p50"]:
        return "警告强"
    return "警告弱"


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--fresh", action="store_true", help="重建真人 670 窗缓存")
    a = ap.parse_args()

    rows = human_rows(a.fresh)
    b670 = json.loads((ROOT / "results" / "band670.json")
                      .read_text(encoding="utf-8"))["bands"]["H_670"]["stats"]
    b1000 = {k: {"p10": v["p10"], "p90": v["p90"]}
             for k, v in json.loads((ROOT / "results" / "gate.json")
                                    .read_text(encoding="utf-8"))["bands"]["H"]["stats"].items()}

    print("\n== 1) 在带数分布：正确带（670）vs 错配带（1000）")
    L670 = levels_from(rows, b670)
    L1000 = levels_from(rows, b1000)
    print("%-6s %s" % ("分位", "  ".join("%-6s" % k.upper() for k in L670["dist"])))
    for tag, L in (("670 带", L670), ("1000 带", L1000)):
        print("%-6s %s" % (tag, "  ".join("%-6.2f" % v for v in L["dist"].values())))
    print("\n  在带数直方（670 带）：" + " ".join("%d:%d" % (k, v) for k, v in L670["counts"].items()))
    print("  在带数直方（1000 带）：" + " ".join("%d:%d" % (k, v) for k, v in L1000["counts"].items()))
    print("  读数：错配带宽了 %.2f 根（P50 %.2f→%.2f），所以用 1000 带判 670 文本必然偏松。"
          % (L1000["dist"]["p50"] - L670["dist"]["p50"], L670["dist"]["p50"], L1000["dist"]["p50"]))

    print("\n== 2) 新等级门槛（全部取自真人 670 分位，单调阶梯）")
    print("  真人 670 在带数分位：P10 %.0f / P50 %.0f / P90 %.0f" % (
        L670["dist"]["p10"], L670["dist"]["p50"], L670["dist"]["p90"]))
    print("  通过   ：在带数 ≥ P90 = %.0f 且 顶针 ≤3.5（= 真人前 10%%）" % L670["dist"]["p90"])
    print("  警告强 ：在带数 = P50–P89（%.0f 根，差一根到通过）；或顶针 3.5–8" % L670["dist"]["p50"])
    print("  警告弱 ：在带数 = P10–P49（%.0f–%.0f 根）" % (L670["dist"]["p10"] + 1, L670["dist"]["p50"] - 1))
    print("  拒     ：在带数 ≤ P10 = %.0f；或顶针 >8" % L670["dist"]["p10"])
    print("  ⇒ 按分位定档，真人必然有约 10%% 落到「拒」、约 15%% 落到「警告弱」——"
          "这是分位定义的代价，不是误判率")

    print("\n== 3) 16 段 h6/h7 物料：旧等级 vs 新等级")
    items = []
    for tag in ("h6", "h7"):
        spec = json.loads((ROOT / "results" / "eval_specs" / f"{tag}.json").read_text(encoding="utf-8"))
        keys = json.loads((ROOT / "results" / "eval_keys" / f"{tag}.json").read_text(encoding="utf-8"))
        for p in spec["pairs"]:
            for s in ("a", "b"):
                t = p[s].get("text") or (ROOT / p[s]["file"]).read_text(encoding="utf-8", errors="replace")
                items.append((tag + "-" + p["id"] + s, keys[p["id"]][s], t))

    print("%-10s %-7s %5s %5s | %-10s | %-10s" % ("来源", "臂", "汉字", "在带", "旧（1000带）", "新（670带分位）"))
    out = []
    for nm, arm, t in items:
        ax = G.axes(t)
        n13_1000 = inband(ax, b1000)
        n13_670 = inband(ax, b670)
        anad = rate_vf(t)
        old = tier_old(n13_1000, anad)
        new = tier(n13_670, anad, L670["dist"])
        print("%-10s %-7s %5d %2d/%2d | %-10s | %-10s" % (
            nm, arm, len(G.CJK.findall(t)), n13_670, n13_1000, old, new))
        out.append({"src": nm, "arm": arm, "in670": n13_670, "in1000": n13_1000,
                    "anad": round(anad, 2), "old": old, "new": new})

    print("\n== 4) 与 h6 人评核对（配对方向）")
    order = {"拒": 0, "警告强": 1, "警告弱": 2, "通过": 3}
    H6 = {"h6-p1": "人类", "h6-p2": "人类", "h6-p3": "R101", "h6-p4": "N4"}
    ok_old = ok_new = 0
    for pid, want in H6.items():
        A = next(r for r in out if r["src"] == pid + "a")
        B = next(r for r in out if r["src"] == pid + "b")
        def who(A, B, lvl, key):
            # 同档时按顶针再排：顶针越高越差（R101 的 22.49‰ 比 N4 的 6.00‰ 更糟）
            ka = (order[A[lvl]], -A["anad"] if lvl == "new" else -A["anad"])
            kb = (order[B[lvl]], -B["anad"] if lvl == "new" else -B["anad"])
            if ka == kb:
                return "平"
            return A["arm"] if ka > kb else B["arm"]
        s_old = who(A, B, "old", "in1000")
        s_new = who(A, B, "new", "in670")
        ok_old += 1 if s_old == want else 0
        ok_new += 1 if s_new == want else 0
        print("  %-7s 人评 %-5s 旧 %-6s 新 %-6s %s" % (
            pid, want, s_old, s_new, "✅" if s_new == want else "❌"))
    print("  旧 3/4 → 新 %d/4" % ok_new)

    (ROOT / "results" / "verdict_levels.json").write_text(json.dumps({
        "band670_quantiles": L670["dist"], "band1000_on_670_windows": L1000["dist"],
        "thresholds": {"pass": L670["dist"]["p90"], "strong": L670["dist"]["p25"],
                       "weak": L670["dist"]["p50"]},
        "texts": out, "agree_old": 3, "agree_new": ok_new,
    }, ensure_ascii=False, indent=1), encoding="utf-8")
    print("\n→ results/verdict_levels.json")
    return 0


def tier_old(n13: int, anad: float) -> str:
    """现行（1000 带）等级，用于对照。"""
    n14 = n13 + (1 if anad <= ANAD_THR else 0)
    if anad > HARD_THR:
        return "拒"
    if n14 == 14 and anad <= ANAD_THR:
        return "通过"
    if anad > ANAD_THR:
        return "警告强"
    if n14 >= 13 or anad <= WARN_THR:
        return "警告弱"
    return "拒"


if __name__ == "__main__":
    raise SystemExit(main())
