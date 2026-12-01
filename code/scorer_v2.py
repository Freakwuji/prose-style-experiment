# -*- coding: utf-8 -*-
"""评分器 v2：定向线性评分（高 = 更像作者）。

v1 用 |z| 的均值，把 AI 的偏离方向混在一起，复合分反而低于单轴。改为：
  1) 中心/尺度只用参照池（20 篇）估计；
  2) 每轴的方向由「参照池均值 vs AI 样本均值」决定，定向后 z 值越高越像作者；
  3) 分数 = 定向 z 的等权均值（可截断）。
  4) 逐批留一：每次留出一个旧批次，看判别力是否稳定（防对某一批过拟合）。

诚实限定必须随结果一起保存：这个判别器是「与作者比、与**我们自己的历史产出**比」训练出来的，
不能假定它适用于任意 AI 文本。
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
from metrics import n_chars, paragraphs, metrics, MAIN_METRICS  # noqa: E402
from narrative_dims import FUNCWORDS, funcword_vector, narr_dims  # noqa: E402

RES = ROOT / "results"
LO, HI = 700, 1300
CAP = 3.0

CANDS = ["de_per1k", "di_per1k", "mean_sent_len", "sent_len_cv", "share_le12", "share_gt35",
         "para_mean_len", "share_short_para", "dash_per1k", "quote_any_per1k", "dunhao_per1k",
         "num_unit_per1k", "exposition_para_share", "dialogue_line_share", "term_quote_share",
         "time_jump_per1k", "simile_per1k", "pause_para_share", "action_line_share", "fw_delta"]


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
    m = metrics(text)
    d.update({k: m[k] for k in CANDS if k in m})
    d["fv"] = funcword_vector(text)
    return d


def auc(pos, neg):
    return sum(1 for p in pos for n in neg if p > n) / (len(pos) * len(neg))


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

    ai_all = []
    for d in sorted(RES.glob("samples*")):
        if not d.is_dir():
            continue
        for f in sorted(d.glob("*.md")):
            if not f.name.startswith("_"):
                t = f.read_text(encoding="utf-8", errors="replace")
                if len(t) >= 200:
                    r = feats(t)
                    r["batch"] = d.name
                    ai_all.append(r)

    cw = {w: sum(r["fv"][w] for r in ref) / len(ref) for w in FUNCWORDS}
    sw = {w: (st.pstdev([r["fv"][w] for r in ref]) or 1e-6) for w in FUNCWORDS}
    for r in ref + held + ai_all:
        r["fw_delta"] = sum(abs(r["fv"][w] - cw[w]) / sw[w] for w in FUNCWORDS) / len(FUNCWORDS)

    center = {k: sum(r[k] for r in ref) / len(ref) for k in CANDS}
    scale = {k: (st.pstdev([r[k] for r in ref]) or 1e-6) for k in CANDS}
    ai_mean = {k: sum(r[k] for r in ai_all) / len(ai_all) for k in CANDS}
    sign = {k: (1.0 if center[k] > ai_mean[k] else -1.0) for k in CANDS}

    def z(r, k):
        return sign[k] * (r[k] - center[k]) / scale[k]

    single = {k: auc([z(r, k) for r in held], [z(r, k) for r in ai_all]) for k in CANDS}
    print(f"{'轴':<24}{'方向':>6}{'AUC(定向)':>10}")
    for k in sorted(single, key=lambda x: -single[x]):
        print(f"{k:<24}{'高=像' if sign[k]>0 else '低=像':>6}{single[k]:>10.4f}")

    order = sorted(single, key=lambda x: -single[x])

    def score_rows(rs, sel):
        return [sum(min(z(r, k), CAP) for k in sel) / len(sel) for r in rs]

    print(f"\n{'子集':<52}{'AUC':>8}")
    best = (0.5, [])
    for i in range(1, len(order) + 1):
        sel = order[:i]
        a = auc(score_rows(held, sel), score_rows(ai_all, sel))
        mark = ""
        if a > best[0]:
            best, mark = (a, sel), "  <-"
        print(f"{'+'.join(sel):<52}{a:>8.4f}{mark}")
        if i >= 10:
            break

    # 前 6 轴全组合
    top6 = order[:6]
    bc = (0, None)
    for r_ in range(1, 7):
        for combo in combinations(top6, r_):
            sel = list(combo)
            a = auc(score_rows(held, sel), score_rows(ai_all, sel))
            if a > bc[0]:
                bc = (a, sel)
    print(f"\n前 6 轴全组合最优 ({bc[0]:.4f}): {bc[1]}")

    # 逐批留一稳定性（用最终子集）
    sel = best[1]
    print(f"\n逐批留一（子集 = {sel}）:")
    for b in sorted({r['batch'] for r in ai_all}):
        neg = [r for r in ai_all if r["batch"] != b]
        a = auc(score_rows(held, sel), score_rows(neg, sel))
        this = auc(score_rows(held, sel), score_rows([r for r in ai_all if r["batch"] == b], sel))
        print(f"  留出 {b:<14} 对其他批 AUC={a:.3f}   对该批 AUC={this:.3f}")

    ref_s = score_rows(ref, sel)
    held_s = score_rows(held, sel)
    ai_s = score_rows(ai_all, sel)
    print(f"\n分数分布（子集={sel}）:")
    for nm, xs in (("参照池", ref_s), ("留出池", held_s), ("AI", ai_s)):
        q = st.quantiles(xs, n=20)
        print(f"  {nm:<8}n={len(xs):>4} mean={sum(xs)/len(xs):>7.3f} sd={st.pstdev(xs):>6.3f} "
              f"p10={q[1]:>7.3f} p50={st.median(xs):>7.3f} p90={q[17]:>7.3f}")

    print("\n阈值选择（要求留出判同作者 ≥90%）:")
    for q_i in (10, 13, 16, 18):
        thr = st.quantiles(ref_s, n=20)[q_i]
        tpr = sum(1 for x in held_s if x >= thr) / len(held_s)
        tnr = sum(1 for x in ai_s if x < thr) / len(ai_s)
        print(f"  p{int((q_i+1)/20*100):>2} 阈值={thr:.3f}  留出接受 {tpr:.1%}  AI 拒绝 {tnr:.1%}  "
              f"平衡准确率 {(tpr+tnr)/2:.3f}")

    prof = {"feats": sel, "center": {k: round(center[k], 5) for k in CANDS},
            "scale": {k: round(scale[k], 5) for k in CANDS},
            "sign": {k: int(sign[k]) for k in CANDS},
            "funcword_center": {k: round(v, 6) for k, v in cw.items()},
            "funcword_scale": {k: round(v, 6) for k, v in sw.items()},
            "auc_heldout_vs_ai": round(auc(held_s, ai_s), 4),
            "single_auc": {k: round(v, 4) for k, v in single.items()},
            "greedy_best": {"auc": round(best[0], 4), "feats": best[1]},
            "combo_best": {"auc": round(bc[0], 4), "feats": bc[1]},
            "n_ref_windows": len(ref), "n_held_windows": len(held), "n_ai": len(ai_all),
            "caveat": "判别器以「作者 vs 本项目自产 AI 样本」训练，不保证适用于任意 AI 文本"}
    (RES / "score_profile_v2.json").write_text(
        json.dumps(prof, ensure_ascii=False, indent=2), encoding="utf-8")
    print("\n-> results/score_profile_v2.json")
    return 0


if __name__ == "__main__":
    sys.exit(main())
