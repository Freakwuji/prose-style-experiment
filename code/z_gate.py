# -*- coding: utf-8 -*-
"""第二十一轮五轮（R106–R110）：把「四条验收」换成同作者 z 分数。

plans/129 说全局阈值把 25–60% 的人写原文判不合格；plans/130 说句长下界实为长度检测器。
本批按建议重做验收：
  z_x = (x − 同书其余窗口均值)/同书其余窗口 sd（留一法）
  score = max(z_O3long, z_S1, |z_句长|, z_Δ)
  通过：score ≤ 1.645（单侧 p95）

  R106 人写在 z 口径下的全过率（留一法，每书 20 段）
  R107 机器稿在同一口径下的全过率（用各书的人类统计量）
  R108 判别力：score 的 AUC（人写 vs 机器），与全局阈值口径对比
  R109 长度绑定：300/500/700/900 字窗口下 z 口径的稳定性
  R110 交付 plans/132 + 是否采纳

用法：python -X utf8 code/z_gate.py --round all --json
"""
from __future__ import annotations

import json
import statistics as st
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import mix_dose as M                 # noqa: E402
import metric_sensitivity as MS      # noqa: E402
import multi_corpus as MC            # noqa: E402
import rewrite_spec as RS            # noqa: E402
from cohesion_repair import metrics as crm  # noqa: E402

SEED = 20261203
OUT = ROOT / "results" / "z_gate.json"
Z = 1.645


def feats(t: str) -> dict:
    m = crm(t)
    return {"o3": m["O3long"], "s1": m["S1"], "sp": m["sent_p90"], "delta": RS.delta(t, 3)}


def summarise(fs: list[dict]) -> dict:
    return {k: (st.mean([f[k] for f in fs]), st.pstdev([f[k] for f in fs]) or 1e-6)
            for k in ("o3", "s1", "sp", "delta")}


def zscore(f: dict, stat: dict) -> dict:
    return {k: (f[k] - stat[k][0]) / stat[k][1] for k in ("o3", "s1", "sp", "delta")}


def score(z: dict) -> float:
    return max(z["o3"], z["s1"], abs(z["sp"]), z["delta"])


def loo_z(fs: list[dict]) -> list[float]:
    out = []
    for i, f in enumerate(fs):
        stat = summarise([g for j, g in enumerate(fs) if j != i])
        out.append(score(zscore(f, stat)))
    return out


def r106(books: dict[str, list[str]], cache: dict) -> dict:
    print("== R106 人写在 z 口径下（留一法，score ≤ %.3f）" % Z)
    res = {}
    for name, texts in books.items():
        fs = cache[name]
        scores = loo_z(fs)
        pct = round(100.0 * sum(1 for s in scores if s <= Z) / len(scores), 1)
        res[name] = {"pass_pct": pct, "median_score": round(st.median(scores), 2)}
        print("   %-12s 全过 %5.1f%%｜score 中位 %.2f" % (name[:12], pct, res[name]["median_score"]))
    avg = round(st.mean([v["pass_pct"] for v in res.values()]), 1)
    print("   → 平均人写全过 %.1f%%（全局阈值口径是 40–75%%）" % avg)
    return {"per_book": res, "avg_pass": avg}


def r107(books: dict[str, list[str]], cache: dict) -> dict:
    print("\n== R107 机器稿用各书人类统计量算 z")
    machines = [m["text"] for m in M.machine_texts(M.scene_of_id())][:60]
    mfs = [feats(t) for t in machines]
    res = {}
    for name, fs in cache.items():
        stat = summarise(fs)
        scores = [score(zscore(f, stat)) for f in mfs]
        pct = round(100.0 * sum(1 for s in scores if s <= Z) / len(scores), 1)
        res[name] = pct
    avg = round(st.mean(res.values()), 1)
    print("   机器全过（按书）：%s" % "、".join("%s %.0f%%" % (k[:6], v) for k, v in res.items()))
    print("   → 平均 %.1f%%（人写 %.1f%%）" % (avg, r106res["avg_pass"] if "r106res" in globals() else -1))
    return {"per_book": res, "avg": avg}


def r108(books: dict[str, list[str]], cache: dict, r106res: dict, r107res: dict) -> dict:
    print("\n== R108 判别力：score 的 AUC（人写 vs 机器）")
    machines = [m["text"] for m in M.machine_texts(M.scene_of_id())][:60]
    mfs = [feats(t) for t in machines]
    aucs = {}
    for name, fs in cache.items():
        stat = summarise(fs)
        hs = loo_z(fs)
        ms = [score(zscore(f, stat)) for f in mfs]
        # 人写 score 低 = 好；AUC = P(human < machine)
        n = 0
        win = 0.0
        for h in hs:
            for m in ms:
                n += 1
                win += 1.0 if h < m else (0.5 if h == m else 0.0)
        aucs[name] = round(win / n, 3)
    avg = round(st.mean(aucs.values()), 3)
    print("   逐书 AUC：%s" % "、".join("%s %.3f" % (k[:6], v) for k, v in aucs.items()))
    print("   平均 AUC **%.3f**（对照：全局阈值全过率差 %.0f 点，O3long 单轴 AUC .967）"
          % (avg, r106res["avg_pass"] - r107res["avg"]))
    return {"per_book": aucs, "avg": avg}


def r109(books: dict[str, list[str]]) -> dict:
    print("\n== R109 长度绑定：不同窗口长度下 z 口径的人写全过率")
    path = MC.book_paths()[0]
    text = path.read_text(encoding="utf-8", errors="replace")
    res = {}
    for L in (300, 500, 700, 900):
        ws = MS.windows(text, L)
        fs = [feats(t) for t in ws]
        scores = loo_z(fs)
        pct = round(100.0 * sum(1 for s in scores if s <= Z) / len(scores), 1)
        res[str(L)] = pct
        print("   %4d 字：人写全过 %5.1f%%（score 中位 %.2f）"
              % (L, pct, st.median(scores)))
    print("   → z 口径下长度造成的差异 %s（全局阈值口径是 21–50%%）"
          % ("小" if max(res.values()) - min(res.values()) < 15 else "仍大"))
    return res


def r110(r106res, r107res, r108res, r109res) -> dict:
    print("\n== R110 是否采纳 z 口径")
    gap = r106res["avg_pass"] - r107res["avg"]
    print("   人写 %.1f%% vs 机器 %.1f%%（差 %.0f 点）｜AUC %.3f｜长度差异 %d 点"
          % (r106res["avg_pass"], r107res["avg"],
             gap, r108res["avg"], max(r109res.values()) - min(r109res.values())))
    ok = gap > 50 and r108res["avg"] > 0.85 and max(r109res.values()) - min(r109res.values()) < 15
    print("   → %s" % ("建议采纳（三条都满足）" if ok else "建议保留为辅助口径，主判据仍是 O3long"))
    return {"adopt": ok, "gap": round(gap, 1), "auc": r108res["avg"],
            "len_spread": max(r109res.values()) - min(r109res.values())}


def main() -> int:
    ap = __import__("argparse").ArgumentParser()
    ap.add_argument("--round", default="all")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    global r106res
    books = MC.load(20)
    cache = {name: [feats(t) for t in texts] for name, texts in books.items()}
    print("作者 %d 位 × %d 段\n" % (len(books), len(next(iter(books.values())))))
    cur = json.loads(OUT.read_text(encoding="utf-8")) if OUT.exists() else {}
    r106res = r106(books, cache)
    r107res = r107(books, cache)
    r108res = r108(books, cache, r106res, r107res)
    r109res = r109(books)
    r110res = r110(r106res, r107res, r108res, r109res)
    cur.update({"r106": r106res, "r107": r107res, "r108": r108res, "r109": r109res, "r110": r110res,
                "meta": {"seed": SEED, "z": Z}})
    if a.json:
        OUT.write_text(json.dumps(cur, ensure_ascii=False, indent=1), encoding="utf-8", newline="")
        print("\n→ results/z_gate.json")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
