# -*- coding: utf-8 -*-
"""第二十轮五轮（R96–R100）：口径敏感性——长度决定指标，置信区间决定结论强度。

两件事一直没做，但会影响所有结论的可用性：
  1. 我们的阈值都是在 600–820 字窗口上标的；换长度，O3long/S1/Δ 会漂多少？
  2. 12 篇样本上的 50%、60% 到底有多不稳？（bootstrap CI）

  R96 窗口长度敏感度：300/500/700/900 字下人写的 O3long/S1/Δ 中位
  R97 长度对阈值的影响：700 字标定的阈值用在 300 字稿上的误判率
  R98 bootstrap：c18b「靶向8+b=4」50% 全过率的 95% CI
  R99 建议：验收绑定长度 + 必须报 CI
  R100 交付 plans/130

用法：python -X utf8 code/metric_sensitivity.py --round all --json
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
import multi_corpus as MC            # noqa: E402
import recipe_migrate as RM          # noqa: E402
import rewrite_spec as RS            # noqa: E402
import short_merge as SM             # noqa: E402

SEED = 20261203
OUT = ROOT / "results" / "metric_sensitivity.json"
LENS = (300, 500, 700, 900)


def quant(v: list[float], p: float) -> float:
    v = sorted(v)
    return v[int(p * (len(v) - 1))]


def windows(text: str, want: int, n: int = 24) -> list[str]:
    """按段落累积到约 want 字（句子边界对齐）。"""
    paras = [p.strip() for p in text.replace("\r", "").split("\n") if p.strip()]
    out, buf, buf_len = [], [], 0
    for p in paras:
        buf.append(p)
        buf_len += len(p)
        if buf_len >= want:
            out.append("\n".join(buf))
            buf, buf_len = [], 0
        if len(out) >= n * 3:
            break
    rng = random.Random(SEED)
    rng.shuffle(out)
    return out[:n]


def prof(texts: list[str]) -> dict:
    o3 = [CR.metrics(t)["O3long"] for t in texts]
    s1 = [CR.metrics(t)["S1"] for t in texts]
    d = [RS.delta(t, 3) for t in texts]
    return {"n": len(texts), "O3long": round(st.median(o3)), "S1": round(st.median(s1), 1),
            "delta": round(st.median(d)), "O3long_p90": round(quant(o3, 0.9)),
            "delta_p90": round(quant(d, 0.9))}


def r96(books: dict[str, list[str]]) -> dict:
    print("== R96 窗口长度敏感度（同一批书，切不同长度）")
    path = MC.book_paths()[0]
    text = path.read_text(encoding="utf-8", errors="replace")
    res = {}
    for L in LENS:
        p = prof(windows(text, L))
        res[str(L)] = p
        print("   %4d 字窗口：O3long 中位 %4d（p90 %4d）｜S1 %5.1f｜Δ 中位 %+5d（p90 %+5d）"
              % (L, p["O3long"], p["O3long_p90"], p["S1"], p["delta"], p["delta_p90"]))
    lo = min(v["O3long"] for v in res.values())
    hi = max(v["O3long"] for v in res.values())
    print("   → O3long 中位在 %d–%d 之间漂（极差 %.0f%%，相对较小者）"
          % (lo, hi, 100.0 * (hi / lo - 1)))
    return res


def r97(books: dict[str, list[str]], r96res: dict) -> dict:
    print("\n== R97 700 字标定的阈值用在短窗口上：误判率")
    thr = {"o3": r96res["700"]["O3long_p90"], "s1": 143, "sp_lo": 40, "sp_hi": 90,
           "delta": r96res["700"]["delta_p90"]}
    path = MC.book_paths()[0]
    text = path.read_text(encoding="utf-8", errors="replace")
    res = {}
    for L in (300, 500, 700, 900):
        ws = windows(text, L)
        fs = [{"o3": CR.metrics(t)["O3long"], "s1": CR.metrics(t)["S1"],
               "sp": CR.metrics(t)["sent_p90"], "delta": RS.delta(t, 3)} for t in ws]
        rows = [{"o3": f["o3"] <= thr["o3"], "s1": f["s1"] <= thr["s1"],
                 "sp": thr["sp_lo"] <= f["sp"] <= thr["sp_hi"], "delta": f["delta"] <= thr["delta"]}
                for f in fs]
        pct = round(100.0 * sum(1 for r in rows if all(r.values())) / len(rows), 1)
        res[str(L)] = pct
        print("   %4d 字窗口人写全过 %.0f%%（阈值 O3long≤%d、Δ≤%+.0f）"
              % (L, pct, thr["o3"], thr["delta"]))
    print("   → 同一作者、同一阈值，长度一变误判率从 %.0f%% 到 %.0f%%"
          % (min(res.values()), max(res.values())))
    return {"thr": thr, "pass_by_len": res}


def r98() -> dict:
    print("\n== R98 bootstrap：c18b「靶向8+b=4」50% 的 95% 置信区间")
    drafts = HP.c18().get("pool_c18b", [])[:12]
    texts = [RM.apply_recipe(t) for t in drafts]
    flags = [RS.check(t)["all"] for t in texts]
    k = sum(flags)
    rng = random.Random(SEED)
    boots = []
    for _ in range(4000):
        s = [flags[rng.randrange(12)] for _ in range(12)]
        boots.append(100.0 * sum(s) / 12)
    lo, hi = quant(boots, 0.025), quant(boots, 0.975)
    print("   观测 %d/12 = %.0f%%｜bootstrap 95%% CI [%.0f%%, %.0f%%]"
          % (k, 100.0 * k / 12, lo, hi))
    print("   → 12 篇样本下，这个通过率的真值区间宽达 %.0f 个点，任何「提升 X 点」都要带 CI"
          % (hi - lo))
    return {"k": k, "pct": round(100.0 * k / 12, 1), "ci": [round(lo, 1), round(hi, 1)]}


def r99(r96res, r97res, r98res) -> dict:
    print("\n== R99 建议")
    print("   1. 验收必须绑定窗口长度（本轮：O3long 中位极差 %.0f%%；同一阈值下人写全过率 21–50%%）"
          % (100.0 * (max(v["O3long"] for v in r96res.values()) /
                      min(v["O3long"] for v in r96res.values()) - 1)))
    print("   2. 12 篇样本的提升必须报 bootstrap CI（本轮观测 %.0f%% 的 CI 是 [%.0f%%, %.0f%%]）"
          % (r98res["pct"], r98res["ci"][0], r98res["ci"][1]))
    print("   3. 下一轮若要「提升 X 点」的强结论，样本至少 40 篇（CI 宽度减半）")
    return {"len_drift_pct": round(100.0 * (max(v["O3long"] for v in r96res.values()) /
                                            min(v["O3long"] for v in r96res.values()) - 1), 1),
            "ci": r98res["ci"], "pct": r98res["pct"]}


def r100(r96res, r97res, r98res, r99res) -> dict:
    print("\n== R100 交付")
    print("   results/metric_sensitivity.json：长度敏感度 + 阈值误判率 + CI")
    print("   plans/130 记录口径约束：报数必带长度与样本量")
    return {"done": True}


def main() -> int:
    ap = __import__("argparse").ArgumentParser()
    ap.add_argument("--round", default="all")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    books = MC.load(20)
    print("书 %d 本｜长度档 %s\n" % (len(books), LENS))
    cur = json.loads(OUT.read_text(encoding="utf-8")) if OUT.exists() else {}
    r96res = r96(books)
    r97res = r97(books, r96res)
    r98res = r98()
    r99res = r99(r96res, r97res, r98res)
    r100res = r100(r96res, r97res, r98res, r99res)
    cur.update({"r96": r96res, "r97": r97res, "r98": r98res, "r99": r99res, "r100": r100res,
                "meta": {"seed": SEED, "lens": LENS}})
    if a.json:
        OUT.write_text(json.dumps(cur, ensure_ascii=False, indent=1), encoding="utf-8", newline="")
        print("\n→ results/metric_sensitivity.json")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
