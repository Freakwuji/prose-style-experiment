# -*- coding: utf-8 -*-
"""第八轮五轮（R36–R40）：把「O3long 主判据 + 守卫 + 轴分布校验」合成一个可执行闸门，并在交付题包上验证。

R31–R35 结论：13 轴单独不足以分人机（5% FPR 下 64–80% 机器稿通过），只能当分布校验。
本脚本把闸门写成复合规则，并用题包检验它是否有意义：

  R36 O3long 单轴的可行阈值区间（人写上界 vs 机器下界，看重叠多宽）
  R37 复合闸门 ROC：TPR/FPR 工作点
  R38 在交付题包上验证：hard_v*（M50/M20）、xauth_v*、c18b
  R39 对抗复验：merge/link/打乱 后闸门是否挡住
  R40 交付：阈值表（plans/118）

用法：python -X utf8 code/gate_final.py --round all --json
"""
from __future__ import annotations

import json
import statistics as st
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import cohesion_repair as CR         # noqa: E402
import gate_gameability as GG        # noqa: E402
import gate_score as GS              # noqa: E402
import hard_pack as HP               # noqa: E402
import mix_dose as M                 # noqa: E402
from cohesion import hz              # noqa: E402

SEED = 20261203
OUT = ROOT / "results" / "gate_final.json"


def quant(v: list[float], p: float) -> float:
    v = sorted(v)
    return v[int(p * (len(v) - 1))]


def feats(t: str, prof: dict) -> dict | None:
    mm = CR.metrics(t)
    ax = GS.score(t, prof, "A")
    if ax is None:
        return None
    return {"O3long": mm["O3long"], "S1": mm["S1"], "sent_p90": mm["sent_p90"], "ax": ax,
            "n_cjk": mm["n_cjk"]}


def r36(fh: list[dict], fm: list[dict]) -> dict:
    print("== R36 O3long 单轴：人写上界 vs 机器下界，重叠多宽")
    h = [f["O3long"] for f in fh]
    m = [f["O3long"] for f in fm]
    res = {"human": {"median": round(st.median(h)), "p90": round(quant(h, 0.9)),
                     "p95": round(quant(h, 0.95)), "max": round(max(h))},
           "machine": {"median": round(st.median(m)), "p5": round(quant(m, 0.05)),
                       "p10": round(quant(m, 0.1)), "min": round(min(m))},
           "auc": round(HP.auc(m, h), 3)}
    print("   人写：中位 %d｜p90 %d｜p95 %d｜max %d" % (res["human"]["median"], res["human"]["p90"],
                                                   res["human"]["p95"], res["human"]["max"]))
    print("   机器：中位 %d｜p5 %d｜p10 %d｜min %d" % (res["machine"]["median"], res["machine"]["p5"],
                                                   res["machine"]["p10"], res["machine"]["min"]))
    print("   AUC %.3f｜阈值若取人写 p95=%d：机器稿有 %.1f%% 低于它（即假通过）"
          % (res["auc"], res["human"]["p95"],
             100.0 * sum(1 for x in m if x <= res["human"]["p95"]) / len(m)))
    return res


def gate_pass(f: dict, thr: dict) -> bool:
    return (f["O3long"] <= thr["o3"] and f["S1"] <= thr["s1"]
            and f["sent_p90"] <= thr["sp"] and f["ax"] <= thr["ax"]
            and f["n_cjk"] >= 250)


def r37(fh: list[dict], fm: list[dict]) -> dict:
    print("\n== R37 复合闸门：O3long ≤ p95 且 S1 ≤ p95 且 句长p90 ≤ p95 且 轴距离 ≤ p95")
    thr = {"o3": quant([f["O3long"] for f in fh], 0.95), "s1": quant([f["S1"] for f in fh], 0.95),
           "sp": quant([f["sent_p90"] for f in fh], 0.95), "ax": quant([f["ax"] for f in fh], 0.95)}
    print("   阈值：O3long≤%d、S1≤%.0f、句长p90≤%.0f、轴距离≤%.2f"
          % (thr["o3"], thr["s1"], thr["sp"], thr["ax"]))
    hp = 100.0 * sum(1 for f in fh if gate_pass(f, thr)) / len(fh)
    mp = 100.0 * sum(1 for f in fm if gate_pass(f, thr)) / len(fm)
    # 逐条件拆开看是哪个条件在起作用
    parts = {}
    for k, key in (("O3long", "o3"), ("S1", "s1"), ("句长p90", "sp"), ("轴距离", "ax")):
        parts[k] = {"human": round(100.0 * sum(1 for f in fh if f[{"O3long": "O3long", "S1": "S1",
                                                                 "句长p90": "sent_p90", "轴距离": "ax"}[k]] <= thr[key]) / len(fh), 1),
                    "machine": round(100.0 * sum(1 for f in fm if f[{"O3long": "O3long", "S1": "S1",
                                                                     "句长p90": "sent_p90", "轴距离": "ax"}[k]] <= thr[key]) / len(fm), 1)}
    print("   人写通过 %.1f%%｜机器稿通过 %.1f%%（13 轴多数决是 51.5%%）" % (hp, mp))
    print("   逐条件（人写%% / 机器%%）：" + "｜".join("%s %.0f/%.0f" % (k, v["human"], v["machine"])
                                                for k, v in parts.items()))
    # ROC：把四个条件归一成最大超标倍数
    def cval(f):
        return max(f["O3long"] / max(thr["o3"], 1), f["S1"] / max(thr["s1"], 1e-9),
                   f["sent_p90"] / max(thr["sp"], 1), f["ax"] / max(thr["ax"], 1e-9))
    hs = [cval(f) for f in fh]
    ms = [cval(f) for f in fm]
    auc = HP.auc(ms, hs)
    print("   归一化超标倍数的 AUC = %.3f" % auc)
    ok = (hp - mp)
    print("   → 人机差距 %.1f 点（13 轴多数决是 24 点）⇒ %s"
          % (ok, "比现有闸门更能分" if ok > 24 else "不比现有闸门更能分"))
    return {"thr": {k: round(v, 2) for k, v in thr.items()}, "human_pass": round(hp, 1),
            "machine_pass": round(mp, 1), "auc_max_over": round(auc, 3), "parts": parts}


def pack_texts() -> dict:
    """交付题包里的机侧/人侧文本。"""
    out = {}
    for tag in ("hard_v01", "hard_v02", "hard_v03", "hard_v04", "xauth_v01", "xauth_v02",
                "xauth_v03", "xauth_v04"):
        d = "xauth" if tag.startswith("xauth") else "hard"
        f = ROOT / "results" / ("eval_specs_%s" % d) / ("%s.json" % tag)
        if not f.exists():
            continue
        spec = json.loads(f.read_text(encoding="utf-8"))
        mix, hum = [], []
        for pr in spec["pairs"]:
            a, b = pr["a"], pr["b"]
            arm = a["arm"]
            if arm == "人类":
                hum.append(a["text"])
                mix.append(b["text"])
            else:
                hum.append(b["text"])
                mix.append(a["text"])
        out[tag] = {"mix": mix, "hum": hum}
    c18b = HP.c18().get("pool_c18b", [])[:12]
    if c18b:
        out["c18b"] = {"mix": c18b, "hum": []}
    return out


def r38(prof: dict, thr: dict) -> dict:
    print("\n== R38 在交付题包上验证闸门")
    packs = pack_texts()
    res = {}
    for tag, d in packs.items():
        fm = [feats(t, prof) for t in d["mix"]]
        fm = [x for x in fm if x]
        mp = 100.0 * sum(1 for f in fm if gate_pass(f, thr)) / max(len(fm), 1)
        line = "   %-10s 机侧 %2d 段：通过 %5.1f%%（O3long 中位 %.0f）" % (
            tag, len(fm), mp, st.median([f["O3long"] for f in fm]) if fm else 0)
        fh = [feats(t, prof) for t in d["hum"]]
        fh = [x for x in fh if x]
        if fh:
            hp = 100.0 * sum(1 for f in fh if gate_pass(f, thr)) / len(fh)
            line += "｜人侧通过 %.1f%%" % hp
            res[tag] = {"n_mix": len(fm), "mix_pass": round(mp, 1), "hum_pass": round(hp, 1)}
        else:
            res[tag] = {"n_mix": len(fm), "mix_pass": round(mp, 1)}
        print(line)
    return res


def r39(prof: dict, thr: dict, machines: list[str]) -> dict:
    print("\n== R39 对抗复验：零成本变换后还能过闸门吗")
    res = {}
    for name, fn in GG.TRANS.items():
        fm = [feats(fn(t), prof) for t in machines[:100]]
        fm = [x for x in fm if x]
        p = 100.0 * sum(1 for f in fm if gate_pass(f, thr)) / max(len(fm), 1)
        res[name] = round(p, 1)
        print("   %-14s 通过 %5.1f%%" % (name, p))
    return res


def tune(fh: list[dict], fm: list[dict]) -> dict:
    """按四个条件的统一分位 q 扫阈值，报人写/机器稿通过率，选人写 ≥90% 的最严档。"""
    print("\n== R40a 阈值网格（四条件用同一分位 q）")
    print("   %5s %10s %10s %12s" % ("q", "人写通过", "机器稿通过", "阈值(O3/S1/SP/AX)"))
    rows = []
    for q in (0.85, 0.90, 0.95, 0.99):
        thr = {"o3": quant([f["O3long"] for f in fh], q), "s1": quant([f["S1"] for f in fh], q),
               "sp": quant([f["sent_p90"] for f in fh], q), "ax": quant([f["ax"] for f in fh], q)}
        hp = 100.0 * sum(1 for f in fh if gate_pass(f, thr)) / len(fh)
        mp = 100.0 * sum(1 for f in fm if gate_pass(f, thr)) / len(fm)
        rows.append({"q": q, "human_pass": round(hp, 1), "machine_pass": round(mp, 1),
                     "thr": {k: round(v, 2) for k, v in thr.items()}})
        print("   %5.2f %9.1f%% %9.1f%%   %d/%.0f/%.0f/%.2f"
              % (q, hp, mp, thr["o3"], thr["s1"], thr["sp"], thr["ax"]))
    ok = [r for r in rows if r["human_pass"] >= 90]
    best = min(ok, key=lambda r: r["machine_pass"]) if ok else min(rows, key=lambda r: r["machine_pass"])
    print("   → 人写>=90%% 约束下的推荐档：q=%.2f（人写 %.1f%%、机器 %.1f%%）"
          % (best["q"], best["human_pass"], best["machine_pass"]))
    return {"rows": rows, "best": best}


def r40(r36res, r37res, r38res, r39res) -> dict:
    print("\n== R40 交付：复合闸门阈值表")
    tbl = {"O3long_max": r37res["thr"]["o3"], "S1_max": round(r37res["thr"]["s1"]),
           "sent_p90_max": round(r37res["thr"]["sp"]), "axis_distance_max": r37res["thr"]["ax"],
           "min_cjk": 250}
    print("   %s" % json.dumps(tbl, ensure_ascii=False))
    print("   人写通过 %.1f%%｜机器稿通过 %.1f%%｜归一化超标 AUC %.3f"
          % (r37res["human_pass"], r37res["machine_pass"], r37res["auc_max_over"]))
    worst = max(r39res.items(), key=lambda kv: kv[1])
    print("   对抗：最差变换「%s」通过 %.1f%%" % (worst[0], worst[1]))
    mm = {k: v for k, v in r38res.items() if k.startswith("hard") or k.startswith("xauth")}
    if mm:
        print("   题包：M50 通过率 %s｜M20 通过率 %s"
              % ([v["mix_pass"] for k, v in mm.items() if "v01" in k or "v02" in k],
                 [v["mix_pass"] for k, v in mm.items() if "v03" in k or "v04" in k]))
    return {"table": tbl, "human_pass": r37res["human_pass"], "machine_pass": r37res["machine_pass"],
            "auc": r37res["auc_max_over"], "adversarial_worst": worst, "packs": r38res}


def main() -> int:
    ap = __import__("argparse").ArgumentParser()
    ap.add_argument("--round", default="all")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    humans = [x["human"] for x in HP.specs()][:200]
    machines = [m["text"] for m in M.machine_texts(M.scene_of_id())][:200]
    prof = GS.make_profile([GS.axes(t) for t in humans if GS.axes(t)])
    print("人写锚 %d｜wave3 机器稿 %d\n" % (len(humans), len(machines)))
    fh = [feats(t, prof) for t in humans]
    fh = [x for x in fh if x]
    fm = [feats(t, prof) for t in machines]
    fm = [x for x in fm if x]
    cur = json.loads(OUT.read_text(encoding="utf-8")) if OUT.exists() else {}
    r36res = r36(fh, fm)
    r37res = r37(fh, fm)
    r38res = r38(prof, {"o3": r37res["thr"]["o3"], "s1": r37res["thr"]["s1"],
                        "sp": r37res["thr"]["sp"], "ax": r37res["thr"]["ax"]})
    r39res = r39(prof, {"o3": r37res["thr"]["o3"], "s1": r37res["thr"]["s1"],
                        "sp": r37res["thr"]["sp"], "ax": r37res["thr"]["ax"]}, machines)
    tuneres = tune(fh, fm)
    r40res = r40(r36res, r37res, r38res, r39res)
    r40res["tune"] = tuneres
    cur.update({"r36": r36res, "r37": r37res, "r38": r38res, "r39": r39res, "r40": r40res,
                "meta": {"seed": SEED, "n_human": len(fh), "n_machine": len(fm)}})
    if a.json:
        OUT.write_text(json.dumps(cur, ensure_ascii=False, indent=1), encoding="utf-8", newline="")
        print("\n→ results/gate_final.json")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
