# -*- coding: utf-8 -*-
"""第七轮五轮（R31–R35）：用「分位数距离」重做闸门，并与带内计数、13 轴多数决比判别力。

R26–R30 结论：13 轴多数决对机器稿 51.5% 直接放行（人写 75.5–77.4%），
且 7 根 p10=0 的轴在「带内计数」下是免费票。本脚本试三种距离口径：

  A 均值 |z|（13 轴）
  B 最大 4 个 |z| 的均值（只罚最越界的几根）
  C |z|>2.5 的轴数（离散计数）

z 的尺度 = max(IQR/1.349, 地板)；地板取 1.0（百分数轴）/ 0.05（比例轴），避免 0 方差炸尺度。

R31 三种口径的 人机 AUC；R32 阈值与通过率；R33 抗变换；R34 跨语料阈值可移植性；R35 交付。

用法：python -X utf8 code/gate_score.py --round all --json
"""
from __future__ import annotations

import json
import statistics as st
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import gate_gameability as GG        # noqa: E402
import hard_pack as HP               # noqa: E402
import mix_dose as M                 # noqa: E402
import multi_corpus as MC            # noqa: E402
from gate_axes import axes           # noqa: E402

SEED = 20261203
OUT = ROOT / "results" / "gate_score.json"
STATS = GG.STATS
AXES = GG.AXES
FREE = GG.FREE_AXES


def quant(v: list[float], p: float) -> float:
    v = sorted(v)
    return v[int(p * (len(v) - 1))]


def scale_floor(ax: str) -> float:
    return 1.0 if STATS[ax]["median"] >= 5 else 0.05


def make_profile(rows: list[dict]) -> dict:
    """从一批人写窗口（13 轴字典）拟出 med 与鲁棒尺度。"""
    med, sc = {}, {}
    for ax in AXES:
        vals = [r[ax] for r in rows if ax in r]
        if len(vals) < 5:
            continue
        med[ax] = st.median(vals)
        iqr = quant(vals, 0.75) - quant(vals, 0.25)
        sc[ax] = max(iqr / 1.349, scale_floor(ax))
    return {"med": med, "scale": sc}


def zs(v: dict, prof: dict) -> list[float]:
    return [abs(v[ax] - prof["med"][ax]) / prof["scale"][ax] for ax in AXES
            if ax in v and ax in prof["med"]]


def score_sub(t: str, prof: dict, sub: list[str]) -> float | None:
    """只对 sub 里的轴取 |z| 均值（用于剔除可归零轴）。"""
    v = axes(t)
    if not v:
        return None
    z = [abs(v[ax] - prof["med"][ax]) / prof["scale"][ax] for ax in sub
         if ax in v and ax in prof["med"]]
    return round(st.mean(z), 3) if z else None


def score(t: str, prof: dict, variant: str = "A") -> float | None:
    v = axes(t)
    if not v:
        return None
    z = zs(v, prof)
    if not z:
        return None
    if variant == "A":
        return round(st.mean(z), 3)
    if variant == "B":
        k = min(4, len(z))
        return round(st.mean(sorted(z, reverse=True)[:k]), 3)
    return float(sum(1 for x in z if x > 2.5))          # C：计数


VARIANTS = {"A": "均值|z|", "B": "最大4个|z|均值", "C": "|z|>2.5 的轴数"}


def count_in(v: dict) -> int:
    return sum(1 for ax in AXES if ax in v and STATS[ax]["p10"] <= v[ax] <= STATS[ax]["p90"])


def r31(humans: list[str], machines: list[str]) -> dict:
    print("== R31 三种距离口径 vs 13 轴多数决：判别力（人机 AUC）")
    prof = make_profile([axes(t) for t in humans if axes(t)])
    h13 = [count_in(axes(t)) for t in humans if axes(t)]
    m13 = [count_in(axes(t)) for t in machines if axes(t)]
    a13 = HP.auc([-x for x in m13], [-x for x in h13])   # 带内数越少越像机器
    print("   13 轴带内数（越少越像机器）：AUC %.3f" % a13)
    res = {"profile": {"med": {k: round(v, 3) for k, v in prof["med"].items()},
                       "scale": {k: round(v, 3) for k, v in prof["scale"].items()}},
           "gate13_count": {"auc": round(a13, 3)}, "variants": {}}
    for var, name in VARIANTS.items():
        hs = [score(t, prof, var) for t in humans]
        hs = [x for x in hs if x is not None]
        ms = [score(t, prof, var) for t in machines]
        ms = [x for x in ms if x is not None]
        a = HP.auc(ms, hs)
        res["variants"][var] = {"name": name, "auc": round(a, 3),
                                "human": {"median": round(st.median(hs), 2), "p90": round(quant(hs, 0.9), 2),
                                          "p95": round(quant(hs, 0.95), 2)},
                                "machine": {"median": round(st.median(ms), 2),
                                            "p10": round(quant(ms, 0.1), 2)}}
        print("   %s %-14s AUC %.3f｜人写 中位 %.2f p95 %.2f｜机器 中位 %.2f"
              % (var, name, a, st.median(hs), quant(hs, 0.95), st.median(ms)))
    best = max(res["variants"].items(), key=lambda kv: kv[1]["auc"])
    print("   → 最佳口径 %s（AUC %.3f），比 13 轴带内数高 %+.3f"
          % (best[0], best[1]["auc"], best[1]["auc"] - a13))
    res["best"] = best[0]
    return res


def r32(humans: list[str], machines: list[str], r31res: dict) -> dict:
    var = r31res["best"]
    prof = {"med": r31res["profile"]["med"], "scale": r31res["profile"]["scale"]}
    print("\n== R32 阈值与通过率（口径 %s，阈值取人写 p90/p95）" % VARIANTS[var])
    res = {"variant": var}
    for tag in ("p90", "p95"):
        thr = r31res["variants"][var]["human"][tag]
        hp = 100.0 * sum(1 for t in humans if (score(t, prof, var) or 1e9) <= thr) / len(humans)
        mp = 100.0 * sum(1 for t in machines if (score(t, prof, var) or 1e9) <= thr) / len(machines)
        res[tag] = {"thr": thr, "human_pass": round(hp, 1), "machine_pass": round(mp, 1)}
        print("   阈值 %s=%.2f：人写通过 %.1f%%｜机器稿通过 %.1f%%" % (tag, thr, hp, mp))
    return res


def r33(machines: list[str], r31res: dict, thr: float) -> dict:
    var = r31res["best"]
    prof = {"med": r31res["profile"]["med"], "scale": r31res["profile"]["scale"]}
    print("\n== R33 抗变换（口径 %s，阈值 %.2f）" % (VARIANTS[var], thr))
    res = {}
    for name, fn in GG.TRANS.items():
        sc = [score(fn(t), prof, var) for t in machines]
        sc = [x for x in sc if x is not None]
        p = 100.0 * sum(1 for x in sc if x <= thr) / len(sc)
        res[name] = {"median_score": round(st.median(sc), 2), "pass_pct": round(p, 1)}
        print("   %-14s 分数中位 %6.2f｜通过 %5.1f%%" % (name, st.median(sc), p))
    base = res["原稿"]["pass_pct"]
    worse = max(((n, v) for n, v in res.items() if n != "原稿"), key=lambda kv: kv[1]["pass_pct"])
    print("   → 原稿 %.1f%%；最差变换「%s」%.1f%% ⇒ %s"
          % (base, worse[0], worse[1]["pass_pct"],
             "没有变换能提高通过率" if worse[1]["pass_pct"] <= base + 2 else "有变换提高了通过率"))
    return {"by_transform": res, "worst": worse[0]}


def r34(machines: list[str], books: dict, var: str) -> dict:
    print("\n== R34 阈值可移植性：每部书各自拟 med/scale，再看机器稿通过率")
    res = {}
    for name, ws in books.items():
        rows = [axes(t) for t in ws]
        rows = [x for x in rows if x]
        if len(rows) < 10:
            continue
        prof = make_profile(rows)
        hs = [score(t, prof, var) for t in ws]
        hs = [x for x in hs if x is not None]
        thr = quant(hs, 0.95)
        ms = [score(t, prof, var) for t in machines[:200]]
        ms = [x for x in ms if x is not None]
        p = 100.0 * sum(1 for x in ms if x <= thr) / len(ms)
        res[name] = {"thr": round(thr, 3), "human_p95": round(thr, 3), "machine_pass": round(p, 1)}
        print("   %-16s 自身阈值 %6.3f ⇒ 机器稿通过 %5.1f%%" % (name[:16], thr, p))
    vals = [v["machine_pass"] for v in res.values()]
    print("   → 跨语料机器稿通过率 %.1f%%–%.1f%%（越窄越可移植）" % (min(vals), max(vals)))
    res["_range"] = [round(min(vals), 1), round(max(vals), 1)]
    return res


def r35(r31res, r32res, r33res, r34res) -> dict:
    var = r31res["best"]
    thr = r32res["p95"]["thr"]
    rec = {"variant": VARIANTS[var], "threshold_p95": thr,
           "human_pass": r32res["p95"]["human_pass"], "machine_pass": r32res["p95"]["machine_pass"],
           "auc": r31res["variants"][var]["auc"],
           "gate13_auc": r31res["gate13_count"]["auc"],
           "guards": {"sent_p90_max": 90, "S1_max": 90, "n_cjk_min": 300},
           "portability_range": r34res.get("_range")}
    print("\n== R35 交付")
    print("   口径：%s（阈值 ≤ %.2f）" % (VARIANTS[var], thr))
    print("   人写通过 %.1f%%｜机器稿通过 %.1f%%｜人机 AUC %.3f（13 轴带内数是 %.3f）"
          % (rec["human_pass"], rec["machine_pass"], rec["auc"], rec["gate13_auc"]))
    print("   守卫：句长 p90 ≤ 90、S1 ≤ 90、汉字 ≥ 300")
    print("   换语料重拟阈值后机器稿通过率区间：%s%%" % rec["portability_range"])
    # 剔除可归零轴（删引号能把 quote_pct/quote_len 打到人写中位 0，白拿分）
    sub = [a for a in AXES if a not in ("quote_pct", "quote_len")]
    prof = {"med": r31res["profile"]["med"], "scale": r31res["profile"]["scale"]}
    hs = [score_sub(t, prof, sub) for t in HUMANS_CACHE[0]]
    hs = [x for x in hs if x is not None]
    ms = [score_sub(t, prof, sub) for t in HUMANS_CACHE[1]]
    ms = [x for x in ms if x is not None]
    a_sub = HP.auc(ms, hs)
    thr_sub = quant(hs, 0.95)
    mp = 100.0 * sum(1 for x in ms if x <= thr_sub) / len(ms)
    print("   剔除可归零轴（quote_pct/quote_len）后：AUC %.3f，人写 p95 %.2f，机器稿通过 %.1f%%"
          % (a_sub, thr_sub, mp))
    tp = {}
    for name, fn in GG.TRANS.items():
        sc = [score_sub(fn(t), prof, sub) for t in HUMANS_CACHE[1]]
        sc = [x for x in sc if x is not None]
        tp[name] = round(100.0 * sum(1 for x in sc if x <= thr_sub) / len(sc), 1)
    print("   各变换通过率：" + "、".join("%s %.0f%%" % (k, v) for k, v in tp.items()))
    rec["subset_removed_zeroable"] = {"axes": sub, "auc": round(a_sub, 3),
                                      "thr": round(thr_sub, 3), "machine_pass": round(mp, 1),
                                      "transform_pass": tp}
    return rec


HUMANS_CACHE: tuple[list[str], list[str]] = ([], [])


def main() -> int:
    ap = __import__("argparse").ArgumentParser()
    ap.add_argument("--round", default="all")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    humans = [x["human"] for x in HP.specs()][:200]
    machines = [m["text"] for m in M.machine_texts(M.scene_of_id())][:200]
    HUMANS_CACHE = (humans, machines)  # noqa: F841
    globals()["HUMANS_CACHE"] = (humans, machines)
    books = MC.load(40)
    print("人写锚 %d｜wave3 机器稿 %d｜六部语料 %d 部\n" % (len(humans), len(machines), len(books)))
    cur = json.loads(OUT.read_text(encoding="utf-8")) if OUT.exists() else {}
    r31res = r31(humans, machines)
    r32res = r32(humans, machines, r31res)
    r33res = r33(machines, r31res, r32res["p95"]["thr"])
    r34res = r34(machines, books, r31res["best"])
    r35res = r35(r31res, r32res, r33res, r34res)
    cur.update({"r31": r31res, "r32": r32res, "r33": r33res, "r34": r34res, "r35": r35res,
                "meta": {"seed": SEED, "axes": AXES, "free_axes": FREE,
                         "n_human": len(humans), "n_machine": len(machines)}})
    if a.json:
        OUT.write_text(json.dumps(cur, ensure_ascii=False, indent=1), encoding="utf-8", newline="")
        print("\n→ results/gate_score.json")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
