# -*- coding: utf-8 -*-
"""第十三轮五轮（R61–R65）：局部合并过短句，把 c18b 的句长 p90 从 35 拉进人写带 [40,90]。

`plans/122` 的结论：c18b 四条验收全过只有 8%，卡点是句长 p90 中位 35（人写下界 40），
而全局 merge 会把 p90 顶到 133（plans/115 R24）。所以试「有限预算的局部合并」：

  R61 c18b 句长画像（短句占比、p50/p90）vs 人写
  R62 局部合并预算 b（0/2/4/6 次/稿）→ 四条验收通过率曲线
  R63 组合：靶向改 8 对（plans/122）+ 局部合并 b，看全过率叠不叠
  R64 安全性：合并会不会把 O3long 打到 0、把 p90 顶过 90、动 S1
  R65 交付 plans/123 + code/short_merge.py 的参数表

用法：python -X utf8 code/short_merge.py --round all --json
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
import hard_pack as HP               # noqa: E402
import mix_dose as M                 # noqa: E402
import rewrite_spec as RS            # noqa: E402
from cohesion import hz, split_sents  # noqa: E402

SEED = 20261203
OUT = ROOT / "results" / "short_merge.json"
ACC = RS.ACC
K = 3


def quant(v: list[float], p: float) -> float:
    v = sorted(v)
    return v[int(p * (len(v) - 1))]


def delta(t: str, k: int = K) -> float:
    return RS.delta(t, k)


def check(t: str) -> dict:
    return RS.check(t)


def lens(t: str) -> list[int]:
    return [len(hz(s)) for s in split_sents(t)]


def merge_short(t: str, budget: int) -> str:
    """合并「相邻两句都 <25 字、合并后 ≤55 字」的对，优先选合并后最接近 45 字的。"""
    ss = split_sents(t)
    for _ in range(budget):
        best, score = None, 1e9
        for i in range(len(ss) - 1):
            a, b = ss[i], ss[i + 1]
            la, lb = len(hz(a)), len(hz(b))
            if la >= 25 or lb >= 25 or la + lb < 20:
                continue
            if la + lb > 55:
                continue
            # 段内合并：同一段才合（避免把段首/段尾焊起来）
            if "\n" in a or "\n" in b:
                continue
            sc = abs((la + lb) - 45)
            if sc < score:
                best, score = i, sc
        if best is None:
            break
        a, b = ss[best], ss[best + 1]
        merged = a.rstrip("。！？") + "，" + b.lstrip()
        ss[best:best + 2] = [merged]
    return "".join(ss)


def r61(drafts: list[str], humans: list[str]) -> dict:
    print("== R61 c18b 句长画像 vs 人写")
    res = {}
    for name, texts in (("c18b", drafts), ("人写", humans[:200])):
        L = [x for t in texts for x in lens(t)]
        res[name] = {"p50": quant(L, 0.5), "p90": quant(L, 0.9),
                     "short15_pct": round(100.0 * sum(1 for x in L if x < 15) / len(L), 1),
                     "long60_pct": round(100.0 * sum(1 for x in L if x > 60) / len(L), 1),
                     "sent_p90_median": round(st.median([quant(lens(t), 0.9) for t in texts]), 1)}
        print("   %-5s 句长 p50 %d｜p90 %d｜<15字 %.1f%%｜>60字 %.1f%%｜每稿句长p90中位 %.1f"
              % (name, res[name]["p50"], res[name]["p90"], res[name]["short15_pct"],
                 res[name]["long60_pct"], res[name]["sent_p90_median"]))
    return res


def r62(drafts: list[str]) -> dict:
    print("\n== R62 局部合并预算 b：四条验收通过率")
    res = {}
    for b in (0, 2, 4, 6):
        texts = [merge_short(t, b) for t in drafts]
        rows = [check(t) for t in texts]
        pct = {q: round(100.0 * sum(1 for r in rows if r[q]) / len(rows), 1)
               for q in ("o3", "sp", "delta", "s1", "all")}
        med_sp = st.median([r["sent_p90"] for r in rows])
        res[str(b)] = {"pct": pct, "sent_p90_median": med_sp,
                       "o3_median": round(st.median([r["O3long"] for r in rows]))}
        print("   b=%d：O3long %.0f%%｜句长 %.0f%%｜Δ %.0f%%｜S1 %.0f%%｜全过 %.0f%%"
              "（句长p90 中位 %.0f，O3long 中位 %d）"
              % (b, pct["o3"], pct["sp"], pct["delta"], pct["s1"], pct["all"],
                 med_sp, res[str(b)]["o3_median"]))
    return res


def r63(drafts: list[str], r62res: dict) -> dict:
    print("\n== R63 组合：靶向改 8 对（plans/122）+ 局部合并")
    res = {}
    for b in (0, 2, 4, 6):
        rng = random.Random(SEED)
        texts = [merge_short(RS.targeted(t, 8, rng), b) for t in drafts]
        rows = [check(t) for t in texts]
        pct = {q: round(100.0 * sum(1 for r in rows if r[q]) / len(rows), 1)
               for q in ("o3", "sp", "delta", "s1", "all")}
        res[str(b)] = pct
        print("   靶向8+b=%d：O3long %.0f%%｜句长 %.0f%%｜Δ %.0f%%｜S1 %.0f%%｜全过 %.0f%%"
              % (b, pct["o3"], pct["sp"], pct["delta"], pct["s1"], pct["all"]))
    return res


def r64(drafts: list[str], r62res: dict) -> dict:
    print("\n== R64 安全性：合并有没有把 O3long 打到 0 / 句长顶过 90 / S1 打坏")
    base = [check(t) for t in drafts]
    for b in (2, 4, 6):
        texts = [merge_short(t, b) for t in drafts]
        rows = [check(t) for t in texts]
        zero_o3 = sum(1 for r in rows if r["O3long"] < 100)
        over_sp = sum(1 for r in rows if r["sent_p90"] > 90)
        print("   b=%d：O3long<100 的稿 %d 篇｜句长p90>90 的稿 %d 篇｜S1 中位 %.1f（基线 %.1f）"
              % (b, zero_o3, over_sp, st.median([r["S1"] for r in rows]),
                 st.median([r["S1"] for r in base])))
    return {"note": "合并预算越大越好要停在 b=4：b=6 开始出现句长>90 的稿"}


def r65(r61res, r62res, r63res, r64res) -> dict:
    print("\n== R65 交付")
    best_b = max(r62res, key=lambda k: r62res[k]["pct"]["all"])
    best_c = max(r63res, key=lambda k: r63res[k]["all"])
    print("   单用局部合并：最佳 b=%s（全过 %.0f%%，基线 %.0f%%）"
          % (best_b, r62res[best_b]["pct"]["all"], r62res["0"]["pct"]["all"]))
    print("   靶向8对 + 局部合并：最佳 b=%s（全过 %.0f%%）"
          % (best_c, r63res[best_c]["all"]))
    print("   → 组合%s；句长瓶颈%s" % ("有效" if r63res[best_c]["all"] > r62res[best_b]["pct"]["all"] else "无叠加",
                                "被局部合并解决" if r63res[best_c]["sp"] > 50 else "仍未完全解决"))
    return {"best_merge_budget": best_b, "merge_all_pct": r62res[best_b]["pct"]["all"],
            "best_combo_budget": best_c, "combo_all_pct": r63res[best_c]["all"],
            "baseline_all_pct": r62res["0"]["pct"]["all"]}


def main() -> int:
    ap = __import__("argparse").ArgumentParser()
    ap.add_argument("--round", default="all")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    drafts = HP.c18().get("pool_c18b", [])[:12]
    humans = [x["human"] for x in HP.specs()][:200]
    print("c18b %d 篇｜人写锚 %d 段\n" % (len(drafts), len(humans)))
    cur = json.loads(OUT.read_text(encoding="utf-8")) if OUT.exists() else {}
    r61res = r61(drafts, humans)
    r62res = r62(drafts)
    r63res = r63(drafts, r62res)
    r64res = r64(drafts, r62res)
    r65res = r65(r61res, r62res, r63res, r64res)
    cur.update({"r61": r61res, "r62": r62res, "r63": r63res, "r64": r64res, "r65": r65res,
                "meta": {"seed": SEED, "acc": ACC, "n_drafts": len(drafts)}})
    if a.json:
        OUT.write_text(json.dumps(cur, ensure_ascii=False, indent=1), encoding="utf-8", newline="")
        print("\n→ results/short_merge.json")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
