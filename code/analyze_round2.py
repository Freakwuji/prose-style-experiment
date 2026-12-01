# -*- coding: utf-8 -*-
"""第 2 轮：对话场景结构性干预评估（三臂对比，仅场景 A）。

主结局在跑数之前就定死：**三轴复合分的单份均值**（对话场景）。
理由：本轮不是找新轴，是修一个已确认的缺口（对白段占比与「的」密度双双低于模式 p5）。
所以主结局用综合分；同时把两根被诊断的轴作为过程指标报出，解释分数怎么动的。

公平性：三臂 N 不同（bon=8、anchor=6、r2=6），一律按 N=6 对齐后比「六选一」，
bon 批用全部 C(8,6) 子集求均值。
"""
import json
import statistics as st
import sys
from itertools import combinations
from pathlib import Path

ROOT = Path(r"D:\My World\Study\项目\文风")
sys.path.insert(0, str(ROOT / "code"))

import corpus_pools as cp                                   # noqa: E402
from split_liucixin import SRC, split_works                  # noqa: E402
from metrics import n_chars, paragraphs, metrics             # noqa: E402
from narrative_dims import FUNCWORDS, funcword_vector, narr_dims  # noqa: E402

RES = ROOT / "results"
OUT = RES / "round2_dialogue.json"
LO, HI = 700, 1300
CAP = 3.0
PROF = json.loads((RES / "score_profile_v3.json").read_text(encoding="utf-8"))
SEL = list(PROF["feats"])
ARMS = ["samples_bon", "samples_anchor", "samples_r2", "samples_r3", "samples_r5"]


def windows(text):
    buf = ""
    for p in paragraphs(text):
        buf = (buf + "\n" + p) if buf else p
        if n_chars(buf) >= LO:
            if n_chars(buf) <= HI:
                yield buf
            buf = ""


def feats(text):
    d = narr_dims(text)
    d.update(metrics(text))
    d["fv"] = funcword_vector(text)
    d["fw_delta"] = sum(abs(d["fv"][w] - PROF["funcword_center"][w]) / PROF["funcword_scale"][w]
                        for w in FUNCWORDS) / len(FUNCWORDS)
    return d


def score(r):
    zs = [min(PROF["sign"][k] * (r[k] - PROF["center"][k]) / PROF["scale"][k], CAP) for k in SEL]
    return sum(zs) / len(zs)


def main() -> int:
    pools = json.loads((RES / "corpus_pools.json").read_text(encoding="utf-8"))["pools"]
    _, works, _ = split_works(SRC.read_text(encoding="utf-8-sig", errors="replace"))
    by = {w["num"]: w for w in works}
    ref = []
    for n in pools["reference"]["nums"]:
        body, _ = cp.clean(by[n]["body"], n)
        ref.extend(feats(w) for w in windows(body))

    dl = sorted(r["dialogue_line_share"] for r in ref)
    hi_cut = dl[len(dl) // 3 * 2]
    mode = [r for r in ref if r["dialogue_line_share"] >= hi_cut]
    band = {}
    for k in SEL + ["dialogue_line_share", "simile_per1k"]:
        xs = sorted(r[k] for r in mode)
        band[k] = (xs[len(xs) // 20], xs[-max(1, len(xs) // 20)])
    print(f"对话模式（对白占比 ≥ {hi_cut:.1f}）n={len(mode)}")

    arms = {}
    for a in ARMS:
        rows = []
        for p in sorted((RES / a).glob("a_*.md")):
            if p.name.startswith("_"):
                continue
            r = feats(p.read_text(encoding="utf-8", errors="replace"))
            r["file"] = p.name
            r["score"] = score(r)
            rows.append(r)
        arms[a] = rows

    print("\n=== 主结局：三轴复合分（场景 A，N 对齐到 6）===")
    res = {"primary": {}, "process": {}, "mode_n": len(mode),
           "mode_cut": round(hi_cut, 2),
           "band": {k: [round(v[0], 3), round(v[1], 3)] for k, v in band.items()}}
    for a in ARMS:
        rows = arms[a]
        xs = [r["score"] for r in rows]
        mu = sum(xs) / len(xs)
        b6 = (max(c) for c in combinations(xs, 6)) if len(xs) > 6 else [max(xs)]
        b6m = sum(b6) / (len(list(combinations(xs, 6))) if len(xs) > 6 else 1)
        inb = [r for r in rows if all(band[k][0] <= r[k] <= band[k][1] for k in SEL)]
        print(f"  {a:<16} n={len(xs):>2} 单份均值 {mu:+.3f}  六选一 {b6m:+.3f}  "
              f"带内 {len(inb)}/{len(xs)}")
        res["primary"][a] = {"n": len(xs), "single": round(mu, 4),
                             "best6": round(b6m, 4), "n_in_band": len(inb)}

    print("\n=== 过程指标（诊断轴 + 明喻）===")
    print(f"  {'臂':<16}{'的/1k':>9}{'对白%':>9}{'段长':>8}{'句长':>8}{'明喻':>8}")
    for a in ARMS:
        rows = arms[a]
        v = {k: sum(r[k] for r in rows) / len(rows)
             for k in ("de_per1k", "dialogue_line_share", "para_mean_len",
                       "mean_sent_len", "simile_per1k")}
        print(f"  {a:<16}{v['de_per1k']:>9.2f}{v['dialogue_line_share']:>9.2f}"
              f"{v['para_mean_len']:>8.1f}{v['mean_sent_len']:>8.2f}{v['simile_per1k']:>8.3f}")
        res["process"][a] = {k: round(x, 3) for k, x in v.items()}
    print(f"  {'模式中心':<16}{sum(r['de_per1k'] for r in mode)/len(mode):>9.2f}"
          f"{sum(r['dialogue_line_share'] for r in mode)/len(mode):>9.2f}"
          f"{sum(r['para_mean_len'] for r in mode)/len(mode):>8.1f}"
          f"{sum(r['mean_sent_len'] for r in mode)/len(mode):>8.2f}"
          f"{sum(r['simile_per1k'] for r in mode)/len(mode):>8.3f}")

    print("\n=== 逐份明细（r2）===")
    for r in sorted(arms["samples_r2"], key=lambda x: -x["score"]):
        oob = [k for k in SEL if not (band[k][0] <= r[k] <= band[k][1])]
        print(f"  {r['file']:<10}{r['score']:>8.3f}  的={r['de_per1k']:>6.2f} "
              f"对白={r['dialogue_line_share']:>5.1f} 明喻={r['simile_per1k']:>5.2f}  出带:{','.join(oob) or '无'}")

    OUT.write_text(json.dumps(res, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\n-> {OUT}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
