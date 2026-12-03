# -*- coding: utf-8 -*-
"""第十四轮五轮（R66–R70）：集中造长句——人写的长句是「少数几段里连成串」，不是均匀合出来的。

`plans/123` R61：c18b 的 >60 字句只有 0.3%，人写 4.9%（16 倍差）；R62 的均匀合并只能把 p90 抬到 41。
本批试「集中造长句」：选 1–2 个连续短句最多的段落，把 3 句连成 60–85 字长句。

  R66 人写长句的结构（>60 字句里含几个分句/逗号，连着几句）
  R67 集中造长句（每稿 n_sites=1/2/3 处，每处并 3 句）→ 四条验收
  R68 三件套：靶向 8 对 + 局部合并 b=4 + 集中造长句
  R69 上限：造多少处会把句长 p90 顶过 90、把 Δ 打坏
  R70 交付 plans/124 + 参数表

用法：python -X utf8 code/long_forge.py --round all --json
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

import hard_pack as HP               # noqa: E402
import rewrite_spec as RS            # noqa: E402
import short_merge as SM             # noqa: E402
from cohesion import hz, split_sents  # noqa: E402

SEED = 20261203
OUT = ROOT / "results" / "long_forge.json"


def quant(v: list[float], p: float) -> float:
    v = sorted(v)
    return v[int(p * (len(v) - 1))]


def check(t: str) -> dict:
    return RS.check(t)


def paragraphs(t: str) -> list[list[str]]:
    out = []
    for p in re.split(r"\n\s*\n|\n", t):
        if len(hz(p)) >= 10:
            out.append(split_sents(p))
    return out


def forge(t: str, n_sites: int = 2, k: int = 3, cap: int = 85) -> str:
    """在连续短句最多的段落里，把 k 句并成一句（用「，」连），每处结果不超过 cap 字。"""
    paras = paragraphs(t)
    # 给每段算「可合并的连续短句窗口数」
    scored = []
    for pi, ss in enumerate(paras):
        best = 0
        for i in range(len(ss) - k + 1):
            win = ss[i:i + k]
            ls = [len(hz(x)) for x in win]
            if max(ls) < 30 and sum(ls) <= cap:
                best = max(best, sum(ls))
        if best:
            scored.append((best, pi))
    scored.sort(reverse=True)
    for _ in range(n_sites):
        if not scored:
            break
        _, pi = scored.pop(0)
        ss = paras[pi]
        done = False
        for i in range(len(ss) - k + 1):
            win = ss[i:i + k]
            ls = [len(hz(x)) for x in win]
            if max(ls) < 30 and sum(ls) <= cap:
                merged = "，".join(x.rstrip("。！？") for x in win) + "。"
                ss[i:i + k] = [merged]
                done = True
                break
        if not done:
            continue
    return "\n".join("".join(ss) for ss in paras)


def long_share(t: str) -> dict:
    L = [len(hz(s)) for s in split_sents(t)]
    longs = [s for s in split_sents(t) if len(hz(s)) > 60]
    return {"p90": quant(L, 0.9), "long_pct": round(100.0 * len(longs) / max(len(L), 1), 1),
            "n_long": len(longs),
            "long_commas": round(st.mean([s.count("，") for s in longs]), 1) if longs else 0.0}


def r66(drafts: list[str], humans: list[str]) -> dict:
    print("== R66 人写长句的结构：长句里连了几个分句")
    for name, texts in (("c18b", drafts), ("人写", humans[:100])):
        longs = [s for t in texts for s in split_sents(t) if len(hz(s)) > 60]
        commas = [s.count("，") for s in longs] or [0]
        print("   %-5s >60字段 %d 个｜平均分句数（逗号+1） %.1f｜中位 %d｜最长 %d 字"
              % (name, len(longs), st.mean(commas) + 1, quant(commas, 0.5) + 1,
                 max([len(hz(s)) for s in longs]) if longs else 0))
    c = [s for t in drafts for s in split_sents(t) if len(hz(s)) > 60]
    h = [s for t in humans[:100] for s in split_sents(t) if len(hz(s)) > 60]
    return {"c18b_mean_clauses": round(st.mean([s.count("，") for s in c]) + 1, 1) if c else 0,
            "human_mean_clauses": round(st.mean([s.count("，") for s in h]) + 1, 1) if h else 0,
            "c18b_n_long": len(c), "human_n_long": len(h)}


def r67(drafts: list[str]) -> dict:
    print("\n== R67 集中造长句：每稿 n_sites 处")
    res = {}
    for n in (0, 1, 2, 3):
        texts = [t if n == 0 else forge(t, n) for t in drafts]
        rows = [check(t) for t in texts]
        pct = {q: round(100.0 * sum(1 for r in rows if r[q]) / len(rows), 1)
               for q in ("o3", "sp", "delta", "s1", "all")}
        ls = [long_share(t) for t in texts]
        res[str(n)] = {"pct": pct, "long_pct": round(st.mean([x["long_pct"] for x in ls]), 1),
                       "sent_p90_median": round(st.median([r["sent_p90"] for r in rows]))}
        print("   n=%d：O3long %.0f%%｜句长 %.0f%%｜Δ %.0f%%｜S1 %.0f%%｜全过 %.0f%%"
              "（>60字占比 %.1f%%，句长p90中位 %.0f）"
              % (n, pct["o3"], pct["sp"], pct["delta"], pct["s1"], pct["all"],
                 res[str(n)]["long_pct"], res[str(n)]["sent_p90_median"]))
    return res


def r68(drafts: list[str]) -> dict:
    print("\n== R68 三件套：靶向 8 对 + 局部合并 b=4 + 集中造长句 n")
    res = {}
    for n in (0, 1, 2):
        rng = random.Random(SEED)
        texts = []
        for t in drafts:
            x = RS.targeted(t, 8, rng)
            x = SM.merge_short(x, 4)
            if n:
                x = forge(x, n)
            texts.append(x)
        rows = [check(t) for t in texts]
        pct = {q: round(100.0 * sum(1 for r in rows if r[q]) / len(rows), 1)
               for q in ("o3", "sp", "delta", "s1", "all")}
        res[str(n)] = pct
        print("   n=%d：O3long %.0f%%｜句长 %.0f%%｜Δ %.0f%%｜S1 %.0f%%｜全过 %.0f%%"
              % (n, pct["o3"], pct["sp"], pct["delta"], pct["s1"], pct["all"]))
    return res


def r69(drafts: list[str]) -> dict:
    print("\n== R69 上限：造太多处会怎样（句长 p90>90 / Δ 退化）")
    res = {}
    for n in (1, 2, 3, 4):
        texts = [forge(t, n) for t in drafts]
        rows = [check(t) for t in texts]
        over = sum(1 for r in rows if r["sent_p90"] > 90)
        res[str(n)] = {"over90": over, "delta_median": round(st.median([r["delta"] for r in rows])),
                       "o3_median": round(st.median([r["O3long"] for r in rows]))}
        print("   n=%d：句长p90>90 的稿 %d 篇｜Δ 中位 %+d｜O3long 中位 %d"
              % (n, over, res[str(n)]["delta_median"], res[str(n)]["o3_median"]))
    return res


def r70(r66res, r67res, r68res, r69res) -> dict:
    print("\n== R70 交付：参数表")
    best = max(r68res, key=lambda k: r68res[k]["all"])
    print("   三件套最佳 n=%s：全过 %.0f%%（靶向8+b=4 单用是 %.0f%%）"
          % (best, r68res[best]["all"], r68res["0"]["all"]))
    print("   参数：靶向 8 对；局部合并 4 次（段内、<25字对、合并≤55）；集中造长句 %s 处（每处3句、≤85字）"
          % best)
    print("   红线：句长 p90 不许 >90；O3long 不许 <100；Δ 不许 >−19")
    return {"best_n": best, "combo_all_pct": r68res[best]["all"],
            "params": {"targeted_pairs": 8, "merge_budget": 4, "forge_sites": int(best)},
            "redlines": {"sent_p90": 90, "o3_min": 100, "delta_max": -19}}


def main() -> int:
    ap = __import__("argparse").ArgumentParser()
    ap.add_argument("--round", default="all")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    drafts = HP.c18().get("pool_c18b", [])[:12]
    humans = [x["human"] for x in HP.specs()][:200]
    print("c18b %d 篇｜人写锚 %d 段\n" % (len(drafts), len(humans)))
    cur = json.loads(OUT.read_text(encoding="utf-8")) if OUT.exists() else {}
    r66res = r66(drafts, humans)
    r67res = r67(drafts)
    r68res = r68(drafts)
    r69res = r69(drafts)
    r70res = r70(r66res, r67res, r68res, r69res)
    cur.update({"r66": r66res, "r67": r67res, "r68": r68res, "r69": r69res, "r70": r70res,
                "meta": {"seed": SEED, "n_drafts": len(drafts)}})
    if a.json:
        OUT.write_text(json.dumps(cur, ensure_ascii=False, indent=1), encoding="utf-8", newline="")
        print("\n→ results/long_forge.json")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
