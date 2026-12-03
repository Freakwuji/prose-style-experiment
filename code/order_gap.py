# -*- coding: utf-8 -*-
"""第十轮五轮（R46–R50）：把「顺序依赖」诊断落到可执行的改写清单。

R41–R45 结论：Δ = O3long(原) − O3long(打乱) 能诊断「顺承是否承载信息」，但不能当闸门。
本批把它变成生成侧能用东西：

  R46 c18b 12 稿逐段 Δ：缺口在哪些段（给原文摘要）
  R47 定位验证：把缺口段的句子换成人写同场景段，Δ / O3long 会不会回落 → 缺口是否局部可修
  R48 200 篇机器稿：Δ 与三类承接线索（连接词 / 代词 / 时间词）的关系 → 哪类线索最缺
  R49 生成侧规则：由 R48 得出 3 条可执行规则（写进 prompts/order_carry_patch.md）
  R50 交付：plans/120

用法：python -X utf8 code/order_gap.py --round all --json
"""
from __future__ import annotations

import json
import random
import re
import statistics as st
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import hard_pack as HP              # noqa: E402
import mix_dose as M                # noqa: E402
from cohesion import hz, split_sents  # noqa: E402

SEED = 20261203
OUT = ROOT / "results" / "order_gap.json"
K = 5

CONN = re.compile(r"但是|但|然而|因此|所以|于是|而且|并且|接着|然后|随后|这时|此时|"
                  r"因为|由于|尽管|虽然|不过|可是|只是|况且|何况|结果|终于|反而|于是乎")
PRON = re.compile(r"^(他|她|它|他们|她们|它们|这|那|此|其|我|你)")
TIME = re.compile(r"后来|片刻|半晌|过了|次日|翌日|当晚|翌晨|天亮|天黑|与此同时|在此之前|此后|之前|之后")


def quant(v: list[float], p: float) -> float:
    v = sorted(v)
    return v[int(p * (len(v) - 1))]


def o3(t: str) -> float:
    return HP.o3long(t)


def delta(t: str, k: int = K) -> float:
    base = o3(t)
    rng = random.Random(SEED)
    vals = []
    for _ in range(k):
        ss = split_sents(t)
        rng.shuffle(ss)
        vals.append(o3("".join(ss)))
    return base - st.median(vals)


def paras(t: str) -> list[str]:
    return [p.strip() for p in re.split(r"\n\s*\n|\n", t) if len(hz(p)) >= 10]


def r46() -> dict:
    print("== R46 c18b 12 稿逐段 Δ：顺序缺口定位")
    drafts = HP.c18().get("pool_c18b", [])[:12]
    res = {}
    for i, t in enumerate(drafts):
        ps = paras(t)
        ds = []
        for p in ps:
            if len(hz(p)) < 60 or len(split_sents(p)) < 3:
                ds.append(None)
            else:
                ds.append(delta(p, k=3))
        valid = [(j, d) for j, d in enumerate(ds) if d is not None]
        valid.sort(key=lambda x: -x[1])
        top = valid[:2]
        res["draft_%02d" % (i + 1)] = {"n_para": len(ps), "top_gap_paras": [
            {"para": j, "delta": round(d), "head": ps[j][:26]} for j, d in top]}
        print("   稿%02d（%d 段）：缺口段 %s"
              % (i + 1, len(ps), "｜".join("第%d段Δ%+d「%s」" % (j, d, ps[j][:18]) for j, d in top)))
    return res


def r47() -> dict:
    print("\n== R47 定位验证：把缺口段换成人写同场景段，Δ / O3long 是否回落")
    drafts = HP.c18().get("pool_c18b", [])[:12]
    specs = HP.specs()
    rng = random.Random(SEED)
    base_d, new_d, base_o, new_o = [], [], [], []
    for i, t in enumerate(drafts):
        ps = paras(t)
        scored = []
        for j, p in enumerate(ps):
            if len(hz(p)) >= 60 and len(split_sents(p)) >= 3:
                scored.append((delta(p, k=3), j))
        if not scored:
            continue
        scored.sort(reverse=True)
        j = scored[0][1]
        donor = rng.choice([s["human"] for s in specs])
        dparas = paras(donor)
        donor_para = None
        for dp in dparas:
            if len(hz(dp)) >= 60 and len(split_sents(dp)) >= 3:
                donor_para = dp
                break
        if not donor_para:
            continue
        new = t.replace(ps[j], donor_para)
        base_d.append(delta(t, k=3))
        new_d.append(delta(new, k=3))
        base_o.append(o3(t))
        new_o.append(o3(new))
    res = {"n": len(base_d), "delta_before": round(st.median(base_d)),
           "delta_after": round(st.median(new_d)),
           "o3_before": round(st.median(base_o)), "o3_after": round(st.median(new_o))}
    print("   替换 %d 稿的最差段：Δ 中位 %+d → %+d｜O3long 中位 %.0f → %.0f"
          % (res["n"], res["delta_before"], res["delta_after"], res["o3_before"], res["o3_after"]))
    print("   → 缺口是%s的" % ("局部可修（换一段就回落）" if res["delta_after"] < res["delta_before"] - 40
                            else "整篇性的（换一段不够）"))
    return res


def cues(t: str) -> dict:
    n = max(len(hz(t)), 1)
    sents = split_sents(t)
    return {"conn_per1k": round(1000 * len(CONN.findall(t)) / n, 1),
            "pron_start_pct": round(100 * sum(1 for s in sents if PRON.match(s.strip())) / max(len(sents), 1), 1),
            "time_per1k": round(1000 * len(TIME.findall(t)) / n, 1)}


def r48(machines: list[str], humans: list[str]) -> dict:
    print("\n== R48 Δ 与三类承接线索：哪类线索最能解释顺序依赖")
    md = [delta(t, k=3) for t in machines]
    hd = [delta(t, k=3) for t in humans]
    mc = [cues(t) for t in machines]
    hc = [cues(t) for t in humans]
    keys = ["conn_per1k", "pron_start_pct", "time_per1k"]

    def corr(x, y):
        n = len(x)
        mx, my = st.mean(x), st.mean(y)
        sx = (sum((a - mx) ** 2 for a in x) / n) ** 0.5
        sy = (sum((b - my) ** 2 for b in y) / n) ** 0.5
        return sum((a - mx) * (b - my) for a, b in zip(x, y)) / n / (sx * sy) if sx and sy else 0.0

    res = {}
    for k in keys:
        r_m = corr([c[k] for c in mc], md)
        r_h = corr([c[k] for c in hc], hd)
        res[k] = {"corr_machine": round(r_m, 3), "corr_human": round(r_h, 3),
                  "machine_median": round(st.median([c[k] for c in mc]), 1),
                  "human_median": round(st.median([c[k] for c in hc]), 1)}
        print("   %-14s 机器中位 %6.1f｜人写中位 %6.1f｜相关(机器) %+.3f｜相关(人写) %+.3f"
              % (k, res[k]["machine_median"], res[k]["human_median"], r_m, r_h))
    best = max(keys, key=lambda k: abs(res[k]["corr_machine"]))
    print("   → 与 Δ 相关最强的是 %s（%+.3f）" % (best, res[best]["corr_machine"]))
    return {"by_cue": res, "best": best}


def r49(r48res: dict, r47res: dict) -> dict:
    print("\n== R49 生成侧三条规则（据 R48 的相关方向）")
    rule = []
    c = r48res["by_cue"]
    if c["conn_per1k"]["corr_machine"] < 0:
        rule.append("连接词越少 Δ 越大：句间关系要显式写出（但是/于是/因为），别指望并列句自己承接")
    else:
        rule.append("连接词已够：问题在别处，优先补指代链")
    if c["pron_start_pct"]["corr_machine"] < 0:
        rule.append("句首代词越多 Δ 越小：让后句用「他/这/那」回指前句的主语或宾语（不是指天空/空气）")
    if c["time_per1k"]["corr_machine"] < 0:
        rule.append("时间词越密 Δ 越小：给动作加「片刻后/与此同时/过了半刻」这类相对时间锚")
    else:
        rule.append("时间词不是主因，别硬塞「片刻后」，会变成新的套话")
    for i, s in enumerate(rule, 1):
        print("   规则%d：%s" % (i, s))
    print("   注：R47 显示缺口%s，所以规则要整篇执行，不能只改一段。"
          % ("局部可修" if r47res["delta_after"] < r47res["delta_before"] - 40 else "整篇性"))
    return {"rules": rule}


def r50(r46res, r47res, r48res, r49res) -> dict:
    print("\n== R50 交付")
    print("   产物：prompts/order_carry_patch.md（三条规则 + 自查口径 Δ）")
    print("   自查：写完一章算 Δ，人写带 Δ ≤ %+d（人写 p90，见 R41）；Δ ≥ 0 视为不合格"
          % 0)
    return {"prompt_file": "prompts/order_carry_patch.md", "delta_human_p90": 0,
            "rules": r49res["rules"], "localizable": r47res["delta_after"] < r47res["delta_before"] - 40}


def main() -> int:
    ap = __import__("argparse").ArgumentParser()
    ap.add_argument("--round", default="all")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    humans = [x["human"] for x in HP.specs()][:200]
    machines = [m["text"] for m in M.machine_texts(M.scene_of_id())][:200]
    print("人写锚 %d｜wave3 机器稿 %d\n" % (len(humans), len(machines)))
    cur = json.loads(OUT.read_text(encoding="utf-8")) if OUT.exists() else {}
    r46res = r46()
    r47res = r47()
    r48res = r48(machines, humans)
    r49res = r49(r48res, r47res)
    r50res = r50(r46res, r47res, r48res, r49res)
    cur.update({"r46": r46res, "r47": r47res, "r48": r48res, "r49": r49res, "r50": r50res,
                "meta": {"seed": SEED, "k_shuffle": K, "n_human": len(humans),
                         "n_machine": len(machines)}})
    if a.json:
        OUT.write_text(json.dumps(cur, ensure_ascii=False, indent=1), encoding="utf-8", newline="")
        print("\n→ results/order_gap.json")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
