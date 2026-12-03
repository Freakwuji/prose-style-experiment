# -*- coding: utf-8 -*-
"""第十二轮五轮（R56–R60）：把「按句对重写」变成可交付的靶向清单 + 覆盖下界实验。

前面结论：机械补接无效（plans/115）、规则只能整篇执行（plans/120）、c18b 改写一轮后
衔接断仍 33%、顺序不承载 50%（plans/121）。那如果只改「最该改的那几对句子」，够不够？

  R56 c18b 12 稿的验收基线（四条硬指标逐条通过率）
  R57 靶向上界实验：替换 top-k 断点句对（k=3/5/8/12），四条验收的通过率曲线
  R58 需要改多少对才够（曲线拐点）
  R59 交付 results/rewrite_specs_c18b/：每稿 top-8 句对清单（含原文与建议类型）
  R60 交付 plans/122

用法：python -X utf8 code/rewrite_spec.py --round all --json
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

import cohesion_repair as CR         # noqa: E402
import cohesion as C                 # noqa: E402
import hard_pack as HP               # noqa: E402
import mix_dose as M                 # noqa: E402
from cohesion import split_sents     # noqa: E402

SEED = 20261203
OUT = ROOT / "results" / "rewrite_spec.json"
SPEC_DIR = ROOT / "results" / "rewrite_specs_c18b"
ACC = {"o3": 824, "sp_lo": 40, "sp_hi": 90, "delta": -19, "s1": 143}
K = 3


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


def check(t: str) -> dict:
    mm = CR.metrics(t)
    d = delta(t)
    return {"o3": mm["O3long"] <= ACC["o3"], "sp": ACC["sp_lo"] <= mm["sent_p90"] <= ACC["sp_hi"],
            "delta": d <= ACC["delta"], "s1": mm["S1"] <= ACC["s1"],
            "all": all([mm["O3long"] <= ACC["o3"], ACC["sp_lo"] <= mm["sent_p90"] <= ACC["sp_hi"],
                        d <= ACC["delta"], mm["S1"] <= ACC["s1"]]),
            "O3long": round(mm["O3long"]), "sent_p90": mm["sent_p90"], "delta": round(d),
            "S1": round(mm["S1"], 1)}


def broken_pairs(t: str) -> list[tuple[int, str, str]]:
    """返回 [(i, 前句, 后句)]：相邻两句都够长、但无共同实词二元组。"""
    ss = split_sents(t)
    out = []
    for i in range(len(ss) - 1):
        a, b = ss[i], ss[i + 1]
        if len(C.hz(a)) < 10 or len(C.hz(b)) < 10:
            continue
        ba, bb = C.bigrams(C.content(a)), C.bigrams(C.content(b))
        if not (ba & bb):
            out.append((i, a, b))
    return out


def donor_sents(rng: random.Random, n: int = 60) -> list[str]:
    specs = HP.specs()
    pool = []
    for s in specs[:40]:
        pool.extend(split_sents(s["human"]))
    rng.shuffle(pool)
    return pool[:n]


def targeted(t: str, k: int, rng: random.Random) -> str:
    """替换最靠前的 k 个断点句对的后句：选与后句长度接近、且与前句有共同二元组的供体句。"""
    ss = split_sents(t)
    br = broken_pairs(t)[:k]
    donors = donor_sents(rng)
    for i, a, _b in br:
        ba = C.bigrams(C.content(a))
        best, score = None, -1
        for d in donors:
            if len(C.hz(d)) < 10:
                continue
            s = len(ba & C.bigrams(C.content(d)))
            s -= abs(len(C.hz(d)) - len(C.hz(ss[i + 1]))) / 40.0
            if s > score:
                best, score = d, s
        if best:
            ss[i + 1] = best
    return "".join(ss)


def r56(drafts: list[str]) -> dict:
    print("== R56 c18b 12 稿的验收基线（四条硬指标）")
    rows = [check(t) for t in drafts]
    pct = {k: round(100.0 * sum(1 for r in rows if r[k]) / len(rows), 1)
           for k in ("o3", "sp", "delta", "s1", "all")}
    print("   O3long≤%d %.0f%%｜句长p90∈[%d,%d] %.0f%%｜Δ≤%d %.0f%%｜S1≤%d %.0f%%｜四条全过 %.0f%%"
          % (ACC["o3"], pct["o3"], ACC["sp_lo"], ACC["sp_hi"], pct["sp"],
             ACC["delta"], pct["delta"], ACC["s1"], pct["s1"], pct["all"]))
    print("   中位：O3long %d｜句长p90 %d｜Δ %+d｜S1 %.0f"
          % (st.median([r["O3long"] for r in rows]), st.median([r["sent_p90"] for r in rows]),
             st.median([r["delta"] for r in rows]), st.median([r["S1"] for r in rows])))
    return {"pct": pct, "n": len(rows)}


def r57(drafts: list[str]) -> dict:
    print("\n== R57 靶向上界实验：只改 top-k 断点句对（供体=人写句），四条验收能否通过")
    res = {}
    for k in (0, 3, 5, 8, 12):
        rng = random.Random(SEED)
        texts = [t if k == 0 else targeted(t, k, rng) for t in drafts]
        rows = [check(t) for t in texts]
        pct = {q: round(100.0 * sum(1 for r in rows if r[q]) / len(rows), 1)
               for q in ("o3", "sp", "delta", "s1", "all")}
        res[str(k)] = {"pct": pct, "median": {"O3long": round(st.median([r["O3long"] for r in rows])),
                                              "sent_p90": st.median([r["sent_p90"] for r in rows]),
                                              "delta": round(st.median([r["delta"] for r in rows]))}}
        print("   k=%2d：O3long %.0f%%｜句长 %.0f%%｜Δ %.0f%%｜S1 %.0f%%｜全过 %.0f%%（中位 O3 %d，Δ %+d）"
              % (k, pct["o3"], pct["sp"], pct["delta"], pct["s1"], pct["all"],
                 res[str(k)]["median"]["O3long"], res[str(k)]["median"]["delta"]))
    return res


def r58(r57res: dict) -> dict:
    print("\n== R58 拐点：改多少对才够")
    ks = sorted(r57res, key=lambda s: int(s))
    best = max(r57res.items(), key=lambda kv: kv[1]["pct"]["all"])
    print("   全过率最高 k=%s（%.0f%%）；k=0 是 %.0f%%" % (best[0], best[1]["pct"]["all"],
                                                   r57res["0"]["pct"]["all"]))
    plateau = None
    for a, b in zip(ks, ks[1:]):
        if r57res[b]["pct"]["all"] - r57res[a]["pct"]["all"] < 5:
            plateau = b
            break
    print("   → 边际收益低于 5 点的起点：k=%s ⇒ 只改 %s 对以内的句子，收益就到顶" % (plateau, plateau))
    return {"best_k": best[0], "best_all_pct": best[1]["pct"]["all"], "plateau_k": plateau}


def r59(drafts: list[str]) -> dict:
    print("\n== R59 交付靶向清单（每稿 top-8 断点句对）")
    SPEC_DIR.mkdir(parents=True, exist_ok=True)
    n = 0
    for idx, t in enumerate(drafts):
        br = broken_pairs(t)[:8]
        if not br:
            continue
        lines = ["# c18b 稿 %02d：靶向重写清单" % (idx + 1), "",
                 "验收：O3long≤%d、句长p90∈[%d,%d]、Δ≤%d、S1≤%d" % (
                     ACC["o3"], ACC["sp_lo"], ACC["sp_hi"], ACC["delta"], ACC["s1"]), ""]
        for j, (i, a, b) in enumerate(br, 1):
            lines += ["## 第 %d 对（第 %d/%d 句）" % (j, i + 1, i + 2), "",
                      "- 前句：%s" % a.strip(), "- 后句：%s" % b.strip(),
                      "- 建议：后句用「他/这/那」回指前句主语，或显式补因果/时间连接；"
                      "长度与原后句相当（±10 字）", ""]
        (SPEC_DIR / ("draft_%02d.md" % (idx + 1))).write_text("\n".join(lines), encoding="utf-8", newline="")
        n += 1
    (SPEC_DIR / "README.md").write_text(
        "# c18b 靶向重写清单\n\n"
        "来源：`plans/122` R59。每份清单列该稿前 8 个「长句对无共同实词二元组」的断点。\n"
        "用法：只重写清单里的后句，改完用 `code/rewrite_spec.py` 的四条验收复测。\n"
        "注意：R57 已证「只改 top-k 对」最多把全过率抬到某一点后不再涨，剩余部分需要整篇调句序。\n",
        encoding="utf-8", newline="")
    print("   → results/rewrite_specs_c18b/：%d 份清单 + README" % n)
    return {"n_specs": n, "dir": "results/rewrite_specs_c18b"}


def r60(r56res, r57res, r58res, r59res) -> dict:
    print("\n== R60 交付")
    print("   c18b 基线四条全过 %.0f%%；靶向改 k=%s 对后 %.0f%%"
          % (r56res["pct"]["all"], r58res["best_k"], r58res["best_all_pct"]))
    print("   结论：靶向清单能提高验收通过率但到 %s 对就封顶——剩下的是整篇句序问题"
          % r58res["plateau_k"])
    return {"baseline_all_pct": r56res["pct"]["all"], "best_k": r58res["best_k"],
            "best_all_pct": r58res["best_all_pct"], "plateau_k": r58res["plateau_k"],
            "specs": r59res["dir"]}


def main() -> int:
    ap = __import__("argparse").ArgumentParser()
    ap.add_argument("--round", default="all")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    drafts = HP.c18().get("pool_c18b", [])[:12]
    print("c18b 稿 %d 篇｜每稿打乱 %d 次\n" % (len(drafts), K))
    cur = json.loads(OUT.read_text(encoding="utf-8")) if OUT.exists() else {}
    r56res = r56(drafts)
    r57res = r57(drafts)
    r58res = r58(r57res)
    r59res = r59(drafts)
    r60res = r60(r56res, r57res, r58res, r59res)
    cur.update({"r56": r56res, "r57": r57res, "r58": r58res, "r59": r59res, "r60": r60res,
                "meta": {"seed": SEED, "acc": ACC, "k_shuffle": K, "n_drafts": len(drafts)}})
    if a.json:
        OUT.write_text(json.dumps(cur, ensure_ascii=False, indent=1), encoding="utf-8", newline="")
        print("\n→ results/rewrite_spec.json")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
