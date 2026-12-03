# -*- coding: utf-8 -*-
"""第九轮五轮（R41–R45）：「顺序依赖度」是不是比 O3long 更好的单一判据。

R39 发现打乱顺序能让机器稿更容易过闸门——因为打乱几乎不改变「词汇层面的衔接假象」，
却毁掉了人写稿真正的顺序依赖。于是定义一个价廉的副判据：

    Δ = O3long(原文) − O3long(打乱后)

人写靠顺序承接 ⇒ 打乱后断裂更多 ⇒ Δ 更负；机器稿本来就靠词汇粘连 ⇒ Δ 接近 0 甚至反号。

R41 Δ 的分布与人机分离度；R42 阈值与 ROC、与 O3long 的两特征组合；
R43 题包验证；R44 对抗（merge/link 不改顺序，看 Δ 是否稳）；R45 交付。

用法：python -X utf8 code/order_score.py --round all --json
"""
from __future__ import annotations

import json
import random
import statistics as st
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import cohesion_repair as CR         # noqa: E402
import gate_gameability as GG        # noqa: E402
import gate_final as GF              # noqa: E402
import hard_pack as HP               # noqa: E402
import mix_dose as M                 # noqa: E402
from cohesion import hz, split_sents  # noqa: E402

SEED = 20261203
OUT = ROOT / "results" / "order_score.json"
K = 5          # 每稿打乱 K 次取中位，降噪


def quant(v: list[float], p: float) -> float:
    v = sorted(v)
    return v[int(p * (len(v) - 1))]


def o3(t: str) -> float:
    return HP.o3long(t)


def delta(t: str, k: int = K) -> float:
    """Δ = 原 O3long − 打乱后 O3long 的中位（越负=越依赖顺序）。"""
    base = o3(t)
    rng = random.Random(SEED)
    vals = []
    for _ in range(k):
        ss = split_sents(t)
        rng.shuffle(ss)
        vals.append(o3("".join(ss)))
    return base - st.median(vals)


def r41(humans: list[str], machines: list[str]) -> dict:
    print("== R41 顺序依赖度 Δ = O3long(原) − O3long(打乱)")
    hd = [delta(t) for t in humans]
    md = [delta(t) for t in machines]
    a = HP.auc(md, hd)
    print("   人写：Δ 中位 %+.0f（p10 %+.0f，p90 %+.0f）" % (st.median(hd), quant(hd, 0.1), quant(hd, 0.9)))
    print("   机器：Δ 中位 %+.0f（p10 %+.0f，p90 %+.0f）" % (st.median(md), quant(md, 0.1), quant(md, 0.9)))
    print("   AUC(机器 Δ > 人写 Δ) = %.3f ⇒ %s" % (a, "可用" if a >= 0.85 else "分离度有限"))
    return {"human": {"median": round(st.median(hd)), "p10": round(quant(hd, 0.1)),
                      "p90": round(quant(hd, 0.9))},
            "machine": {"median": round(st.median(md)), "p10": round(quant(md, 0.1)),
                        "p90": round(quant(md, 0.9))},
            "auc": round(a, 3)}


def r42(humans: list[str], machines: list[str]) -> dict:
    print("\n== R42 阈值与两特征组合（Δ 与 O3long）")
    hd = [delta(t) for t in humans]
    md = [delta(t) for t in machines]
    ho = [o3(t) for t in humans]
    mo = [o3(t) for t in machines]
    # 规则：像人 = Δ ≤ t_d 且 O3long ≤ t_o
    best = None
    grid = [(quant(hd, q), quant(ho, q)) for q in (0.80, 0.90, 0.95, 0.99)]
    rows = []
    for q in (0.80, 0.90, 0.95, 0.99):
        td, to = quant(hd, q), quant(ho, q)
        hp = 100.0 * sum(1 for d, v in zip(hd, ho) if d <= td and v <= to) / len(hd)
        mp = 100.0 * sum(1 for d, v in zip(md, mo) if d <= td and v <= to) / len(md)
        rows.append({"q": q, "thr_delta": round(td), "thr_o3": round(to),
                     "human_pass": round(hp, 1), "machine_pass": round(mp, 1)})
        print("   q=%.2f  Δ≤%+.0f 且 O3long≤%.0f：人写 %.1f%%｜机器 %.1f%%"
              % (q, td, to, hp, mp))
    # 归一化两特征的 AUC
    def cval(d, v, td, to):
        return max(d / 1e6 if False else 0, 0)
    a_d = HP.auc(md, hd)
    a_o = HP.auc(mo, ho)
    # 简单平均 z（用各自人写中位/尺度）
    def z(d, v, dm, ds, om, os_):
        return 0.5 * ((d - dm) / ds + (v - om) / os_)
    dm, ds = st.median(hd), max((quant(hd, 0.75) - quant(hd, 0.25)) / 1.349, 1.0)
    om, os_ = st.median(ho), max((quant(ho, 0.75) - quant(ho, 0.25)) / 1.349, 1.0)
    hz_ = [z(d, v, dm, ds, om, os_) for d, v in zip(hd, ho)]
    mz_ = [z(d, v, dm, ds, om, os_) for d, v in zip(md, mo)]
    a_c = HP.auc(mz_, hz_)
    print("   单特征 AUC：Δ %.3f｜O3long %.3f｜两特征等权 z 平均 %.3f" % (a_d, a_o, a_c))
    return {"rows": rows, "auc_delta": round(a_d, 3), "auc_o3": round(a_o, 3),
            "auc_combo": round(a_c, 3), "scale": {"delta": [round(dm, 1), round(ds, 1)],
                                                 "o3": [round(om, 1), round(os_, 1)]}}


def r43() -> dict:
    print("\n== R43 题包验证：难例题的 Δ 应该更像人写")
    packs = GF.pack_texts()
    res = {}
    for tag, d in packs.items():
        ds = [delta(t) for t in d["mix"]]
        line = "   %-10s 机侧 Δ 中位 %+6.0f（p10 %+6.0f）" % (tag, st.median(ds), quant(ds, 0.1))
        res[tag] = {"mix_median": round(st.median(ds))}
        if d["hum"]:
            dh = [delta(t) for t in d["hum"]]
            res[tag]["hum_median"] = round(st.median(dh))
            line += "｜人侧 %+6.0f" % st.median(dh)
        print(line)
    return res


def r44(humans: list[str], machines: list[str]) -> dict:
    print("\n== R44 对抗：merge/link 不改顺序，Δ 应该稳（这正是它比 O3long 强的地方）")
    res = {}
    for name in ("原稿", "合并句对", "句首加连接", "长句拆两半"):
        fn = GG.TRANS[name]
        md = [delta(fn(t)) for t in machines[:80]]
        res[name] = round(st.median(md))
        print("   %-14s 机器稿 Δ 中位 %+6.0f" % (name, st.median(md)))
    spread = max(res.values()) - min(res.values())
    print("   → 跨变换极差 %.0f（O3long 在 same 变换下会从 860 掉到 0，见 plans/115 R24）"
          % spread)
    return {"by_transform": res, "spread": round(spread)}


def r45(r41res, r42res, r43res, r44res) -> dict:
    print("\n== R45 交付")
    rec = {"delta_def": "O3long(orig) - median O3long(shuffled x%d)" % K,
           "auc_delta": r41res["auc"], "auc_o3long": r42res["auc_o3"],
           "auc_combo": r42res["auc_combo"],
           "human_median": r41res["human"]["median"], "machine_median": r41res["machine"]["median"],
           "adversarial_spread": r44res["spread"]}
    print("   Δ 单特征 AUC %.3f（O3long %.3f，两特征组合 %.3f）"
          % (rec["auc_delta"], rec["auc_o3long"], rec["auc_combo"]))
    print("   人写 Δ 中位 %+d｜机器 %+d" % (rec["human_median"], rec["machine_median"]))
    print("   建议：把 Δ 作为「顺序承接」副判据（阈值见 R42 网格），O3long 仍作主判据")
    return rec


def main() -> int:
    ap = __import__("argparse").ArgumentParser()
    ap.add_argument("--round", default="all")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    humans = [x["human"] for x in HP.specs()][:200]
    machines = [m["text"] for m in M.machine_texts(M.scene_of_id())][:200]
    print("人写锚 %d｜wave3 机器稿 %d｜每稿打乱 %d 次\n" % (len(humans), len(machines), K))
    cur = json.loads(OUT.read_text(encoding="utf-8")) if OUT.exists() else {}
    r41res = r41(humans, machines)
    r42res = r42(humans, machines)
    r43res = r43()
    r44res = r44(humans, machines)
    r45res = r45(r41res, r42res, r43res, r44res)
    cur.update({"r41": r41res, "r42": r42res, "r43": r43res, "r44": r44res, "r45": r45res,
                "meta": {"seed": SEED, "k_shuffle": K, "n_human": len(humans),
                         "n_machine": len(machines)}})
    if a.json:
        OUT.write_text(json.dumps(cur, ensure_ascii=False, indent=1), encoding="utf-8", newline="")
        print("\n→ results/order_score.json")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
