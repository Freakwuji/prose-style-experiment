# -*- coding: utf-8 -*-
"""第十一轮五轮（R51–R55）：失败模式分类学——机器稿到底是怎么「不像人」的。

前几轮各自发现一种破绽（衔接断、连接词多、句子焊死、顺序不承载），但没回答：
一篇稿通常同时犯几条？各占多少？哪条是主因？

  R51 四种失败模式的分类器（阈值全部来自人写分布）
  R52 各队列的模式占比与重叠（wave3 / c18b / 题包 M50·M20 / xauth）
  R53 模式与现有干预的关系：c18b 改善了哪几条、没改善哪几条
  R54 每模式的修法（映射到已做过的实验证据）
  R55 交付：plans/121

用法：python -X utf8 code/failure_modes.py --round all --json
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
import gate_final as GF              # noqa: E402
import gate_score as GS              # noqa: E402
import hard_pack as HP               # noqa: E402
import mix_dose as M                 # noqa: E402
from cohesion import split_sents     # noqa: E402

SEED = 20261203
OUT = ROOT / "results" / "failure_modes.json"
K = 3

# 人写阈值（来自 R36/R41/R23/R37）
THR = {"o3": 824, "s1": 143, "sent_p90_hi": 90, "sent_p90_lo": 40, "delta": 0, "ax": 1.5}


def quant(v: list[float], p: float) -> float:
    v = sorted(v)
    return v[int(p * (len(v) - 1))]


def delta(t: str, k: int = K) -> float:
    base = HP.o3long(t)
    rng = random.Random(SEED)
    vals = []
    for _ in range(k):
        ss = split_sents(t)
        rng.shuffle(ss)
        vals.append(HP.o3long("".join(ss)))
    return base - st.median(vals)


def classify(t: str, prof: dict) -> dict | None:
    mm = CR.metrics(t)
    d = delta(t)
    ax = GS.score(t, prof, "A")
    if ax is None:
        return None
    modes = {
        "衔接断": mm["O3long"] > THR["o3"],
        "连接词过多": mm["S1"] > THR["s1"],
        "句长异常": (mm["sent_p90"] > THR["sent_p90_hi"]) or (mm["sent_p90"] < THR["sent_p90_lo"]),
        "顺序不承载": d > THR["delta"],
        "分布越界": ax > THR["ax"],
    }
    return {"modes": modes, "n": sum(modes.values()), "O3long": mm["O3long"], "S1": mm["S1"],
            "sent_p90": mm["sent_p90"], "delta": d, "ax": ax}


def cohort_stats(name: str, texts: list[str], prof: dict) -> dict:
    rows = [classify(t, prof) for t in texts]
    rows = [r for r in rows if r]
    n = len(rows)
    pct = {k: round(100.0 * sum(1 for r in rows if r["modes"][k]) / n, 1) for k in rows[0]["modes"]}
    overlap = {str(i): round(100.0 * sum(1 for r in rows if r["n"] == i) / n, 1) for i in range(0, 6)}
    main = max(pct.items(), key=lambda kv: kv[1])
    print("   %-12s n=%3d｜%s｜平均犯 %.1f 条｜主因 %s(%.0f%%)"
          % (name, n, " ".join("%s %.0f%%" % (k, v) for k, v in pct.items()),
             st.mean([r["n"] for r in rows]), main[0], main[1]))
    print("                犯 0/1/2/3/4/5 条：%s"
          % " ".join("%s%%" % overlap[str(i)] for i in range(6)))
    return {"n": n, "pct": pct, "overlap": overlap, "mean_modes": round(st.mean([r["n"] for r in rows]), 2),
            "main": main[0]}


def r51(r52res: dict) -> dict:
    print("\n== R51 分类器口径（阈值全部来自人写分布）")
    for k, v in THR.items():
        print("   %-12s %s" % (k, v))
    print("   模式：衔接断(O3long>%d)｜连接词过多(S1>%d)｜句长异常(p90>%d 或 <40)｜顺序不承载(Δ>0)｜分布越界(轴距离>%.1f)"
          % (THR["o3"], THR["s1"], THR["sent_p90_hi"], THR["ax"]))
    return {"thresholds": THR, "modes": ["衔接断", "连接词过多", "句长异常", "顺序不承载", "分布越界"]}


def r52(prof: dict, humans: list[str], machines: list[str]) -> dict:
    print("\n== R52 各队列的失败模式构成")
    packs = GF.pack_texts()
    cohorts = {"人写锚": humans[:200], "wave3机器稿": machines[:200]}
    for tag, d in packs.items():
        cohorts[tag] = d["mix"]
    if packs.get("c18b"):
        cohorts["c18b"] = packs["c18b"]["mix"]
    res = {}
    for name, texts in cohorts.items():
        res[name] = cohort_stats(name, texts, prof)
    return res


def r53(r52res: dict) -> dict:
    print("\n== R53 c18b（改写一轮）相对 wave3 改善了哪几条")
    a = r52res.get("wave3机器稿", {}).get("pct", {})
    b = r52res.get("c18b", {}).get("pct", {})
    res = {}
    for k in a:
        res[k] = {"wave3": a[k], "c18b": b.get(k), "delta_pp": round((b.get(k, 0) - a[k]), 1)}
    for k, v in res.items():
        print("   %-8s wave3 %5.1f%% → c18b %5.1f%%（%+.1f 点）%s"
              % (k, v["wave3"], v["c18b"] or 0, v["delta_pp"],
                 "✔ 改善" if v["delta_pp"] < -10 else ("✘ 未动" if abs(v["delta_pp"]) <= 10 else "↔ 变差")))
    return res


def r54(r53res: dict) -> dict:
    print("\n== R54 每模式的修法（映射到已做过的实验，别再重复试错）")
    fix = {
        "衔接断": ("按句对整体重写（C-b 路径）。机械补接已证无效：加连接 S1 爆、合并句子 句长爆（plans/115 R22–R24）", "plans/112,115"),
        "连接词过多": ("别再加连接词；改为句首回指 + 把连接词放进后句而不是句首（plans/120 规则1/2）", "plans/120"),
        "句长异常": ("合并句子是作弊（O3long→0 但句长p90→133）；拆句只对 45+ 字长句做（plans/115 R24,116 R27）", "plans/115,116"),
        "顺序不承载": ("整篇调句序 + 指代链；换一段只能救一半（plans/120 R47）", "plans/119,120"),
        "分布越界": ("13 轴不可当主判据；阈值按语料重拟（plans/117 R34）", "plans/117"),
    }
    order = sorted(r53res.items(), key=lambda kv: kv[1]["delta_pp"])
    print("   按「c18b 未改善程度」排序，下一轮生成应优先修：")
    for k, v in order[:3]:
        print("   1) %s（c18b 仍 %.0f%%）→ %s" % (k, v["c18b"] or 0, fix[k][0]))
    return {"fix": {k: {"how": v[0], "evidence": v[1]} for k, v in fix.items()},
            "priority": [k for k, _ in order[:3]]}


def r55(r51res, r52res, r53res, r54res) -> dict:
    print("\n== R55 交付")
    print("   分类器 code/failure_modes.py；队列构成 results/failure_modes.json")
    print("   优先修：%s" % "、".join(r54res["priority"]))
    return {"priority": r54res["priority"],
            "wave3_mean_modes": r52res["wave3机器稿"]["mean_modes"],
            "c18b_mean_modes": r52res.get("c18b", {}).get("mean_modes")}


def main() -> int:
    ap = __import__("argparse").ArgumentParser()
    ap.add_argument("--round", default="all")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    humans = [x["human"] for x in HP.specs()][:200]
    machines = [m["text"] for m in M.machine_texts(M.scene_of_id())][:200]
    prof = GS.make_profile([GS.axes(t) for t in humans if GS.axes(t)])
    print("人写锚 %d｜wave3 机器稿 %d\n" % (len(humans), len(machines)))
    cur = json.loads(OUT.read_text(encoding="utf-8")) if OUT.exists() else {}
    r52res = r52(prof, humans, machines)
    r51res = r51(r52res)
    r53res = r53(r52res)
    r54res = r54(r53res)
    r55res = r55(r51res, r52res, r53res, r54res)
    cur.update({"r51": r51res, "r52": r52res, "r53": r53res, "r54": r54res, "r55": r55res,
                "meta": {"seed": SEED, "k_shuffle": K}})
    if a.json:
        OUT.write_text(json.dumps(cur, ensure_ascii=False, indent=1), encoding="utf-8", newline="")
        print("\n→ results/failure_modes.json")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
