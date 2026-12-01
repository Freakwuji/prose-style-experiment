# -*- coding: utf-8 -*-
"""按实测 AUC 选轴，再贪心组合，找出最强的子集。

做法：对每个候选轴单独算「留出池 vs AI 样本」的 AUC（留出池不参与任何估计），
再按方向统一后贪心前向加入，看复合分何时开始下降。避免又靠直觉定组合。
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
LO, HI = 700, 1300
CAP = 3.0

CANDS = ["de_per1k", "di_per1k", "mean_sent_len", "sent_len_cv", "share_le12", "share_gt35",
         "para_mean_len", "share_short_para", "dash_per1k", "quote_any_per1k", "dunhao_per1k",
         "num_unit_per1k", "exposition_para_share", "dialogue_line_share", "term_quote_share",
         "time_jump_per1k", "simile_per1k", "pause_para_share", "action_line_share"]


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
    d.update({k: metrics(text)[k] for k in CANDS if k in metrics(text)})
    d["fv"] = funcword_vector(text)
    return d


def auc(pos, neg):
    if not pos or not neg:
        return 0.5
    return sum(1 for p in pos for n in neg if p < n) / (len(pos) * len(neg))


def main() -> int:
    pools = json.loads((RES / "corpus_pools.json").read_text(encoding="utf-8"))["pools"]
    _, works, _ = split_works(SRC.read_text(encoding="utf-8-sig", errors="replace"))
    by = {w["num"]: w for w in works}

    def rows(nums):
        out = []
        for n in nums:
            body, _ = cp.clean(by[n]["body"], n)
            out.extend(feats(w) for w in windows(body))
        return out

    ref, held = rows(pools["reference"]["nums"]), rows(pools["heldout"]["nums"])
    ai = []
    for d in sorted(RES.glob("samples*")):
        if not d.is_dir():
            continue
        for f in sorted(d.glob("*.md")):
            if not f.name.startswith("_"):
                t = f.read_text(encoding="utf-8", errors="replace")
                if len(t) >= 200:
                    ai.append(feats(t))

    cw = {w: sum(r["fv"][w] for r in ref) / len(ref) for w in FUNCWORDS}
    sw = {w: (st.pstdev([r["fv"][w] for r in ref]) or 1e-6) for w in FUNCWORDS}
    for r in ref + held + ai:
        r["fw_delta"] = sum(abs(r["fv"][w] - cw[w]) / sw[w] for w in FUNCWORDS) / len(FUNCWORDS)
    CANDS_ALL = CANDS + ["fw_delta"]

    # 单轴 AUC：统一方向为「越小越像作者」。方向由留出池均值 vs AI 均值决定。
    print(f"{'轴':<24}{'留出均值':>10}{'AI均值':>10}{'方向':>6}{'AUC':>8}")
    dirs, singles = {}, {}
    for k in CANDS_ALL:
        mh = sum(r[k] for r in held) / len(held)
        ma = sum(r[k] for r in ai) / len(ai)
        sign = 1 if mh > ma else -1          # 越大越像 → 取负
        vh = [sign * r[k] for r in held]
        va = [sign * r[k] for r in ai]
        a = auc(vh, va)                        # 注意：这里 vh 应更小
        if a < 0.5:                            # 方向反了就翻回来（防御）
            sign, a = -sign, 1 - a
        dirs[k] = sign
        singles[k] = a
        print(f"{k:<24}{mh:>10.3f}{ma:>10.3f}{'正' if sign>0 else '负':>6}{a:>8.4f}")

    order = sorted(singles, key=lambda k: -singles[k])
    print(f"\n单轴排序: " + ", ".join(f"{k}({singles[k]:.3f})" for k in order[:8]))

    # 贪心前向
    mu = {k: (sum(r[k] for r in ref) / len(ref), st.pstdev([r[k] for r in ref]) or 1e-6)
          for k in CANDS_ALL}

    def score(rows_, sel):
        out = []
        for r in rows_:
            zs = [min(abs((r[k] - mu[k][0]) / mu[k][1]), CAP) for k in sel]
            out.append(sum(zs) / len(zs))
        return out

    print(f"\n{'加入顺序':<40}{'AUC':>8}")
    sel, best = [], (0.5, [])
    for k in order:
        sel = sel + [k]
        a = auc(score(held, sel), score(ai, sel))
        flag = ""
        if a > best[0]:
            best = (a, list(sel))
            flag = "  <- 新最优"
        print(f"{'+'.join(sel):<40}{a:>8.4f}{flag}")
        if len(sel) >= 8:
            break

    print(f"\n最优子集 ({best[0]:.4f}): {best[1]}")

    # 全组合搜索（限前 7 轴，2^7-1=127 种）
    top = order[:7]
    bestc = (0, None)
    for r_ in range(1, len(top) + 1):
        for combo in combinations(top, r_):
            a = auc(score(held, list(combo)), score(ai, list(combo)))
            if a > bestc[0]:
                bestc = (a, list(combo))
    print(f"前 7 轴全组合最优 ({bestc[0]:.4f}): {bestc[1]}")

    out = {"dirs": dirs, "singles": {k: round(v, 4) for k, v in singles.items()},
           "greedy_best": {"auc": round(best[0], 4), "feats": best[1]},
           "combo_best": {"auc": round(bestc[0], 4), "feats": bestc[1]},
           "center_scale": {k: {"center": round(mu[k][0], 4), "scale": round(mu[k][1], 4)}
                            for k in CANDS_ALL},
           "funcword_center": {k: round(v, 5) for k, v in cw.items()},
           "funcword_scale": {k: round(v, 5) for k, v in sw.items()},
           "n_ref": len(ref), "n_held": len(held), "n_ai": len(ai)}
    (RES / "feature_selection.json").write_text(
        json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")
    print("\n-> results/feature_selection.json")
    return 0


if __name__ == "__main__":
    sys.exit(main())
