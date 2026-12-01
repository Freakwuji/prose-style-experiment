# -*- coding: utf-8 -*-
"""best-of-N 分析：三场景各自与**同语体**的参照池窗口比较。

为什么不能用一个全局带（协议 R2）：
  对话场景的段落天然短，段落均长偏低是语体特征、不是风格偏离。用全局带筛它，
  会系统性判它出带，选稿器只能去选长段的那些 —— 在逼它写错。
  所以每个场景只与「参照池里同一模式的窗口」比，中心、尺度、带全部按模式重算。

模式定义（只用参照池，不碰生成样本）：
  A 对话   = 参照池窗口里 dialogue_line_share 前三分位
  B 场面   = 参照池窗口里 num_unit_per1k 前三分位
  C 收尾   = 参照池窗口里 dialogue_line_share 后三分位
"""
import json
import statistics as st
import sys
from pathlib import Path

ROOT = Path(r"D:\My World\Study\项目\文风")
sys.path.insert(0, str(ROOT / "code"))

import corpus_pools as cp                                   # noqa: E402
from split_liucixin import SRC, split_works                  # noqa: E402
from metrics import n_chars, paragraphs, metrics             # noqa: E402
from narrative_dims import FUNCWORDS, funcword_vector, narr_dims  # noqa: E402

RES = ROOT / "results"
OUT = RES / "bon_analysis.json"
LO, HI = 700, 1300
CAP = 3.0
SCENES = {"a": "对话", "b": "场面", "c": "收尾"}
_V3 = json.loads((RES / "score_profile_v3.json").read_text(encoding="utf-8"))
SEL = list(_V3["feats"])          # 子集以画像文件为准，不在此硬编码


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
    d.update({k: m[k] for k in SEL if k in m})
    d["fv"] = funcword_vector(text)
    return d


def add_fw(rows, cw, sw):
    for r in rows:
        r["fw_delta"] = sum(abs(r["fv"][w] - cw[w]) / sw[w] for w in FUNCWORDS) / len(FUNCWORDS)
    return rows


def auc(pos, neg):
    return sum(1 for p in pos for n in neg if p > n) / (len(pos) * len(neg))


def jaccard(a: str, b: str, k: int = 3) -> float:
    A = {a[i:i + k] for i in range(len(a) - k + 1)}
    B = {b[i:i + k] for i in range(len(b) - k + 1)}
    return len(A & B) / len(A | B) if A and B else 0.0


def diversity(texts):
    """同一场景 N 份之间的平均成对相似度，以及「有效份数」估计。

    有效份数用 1/平均相似度 的对数化近似不合理，改用更直白的口径：
    以平均相似度为横轴，报出「两两相似度 > 0.5 的对数占比」，
    以及「以第一份为基准，其余与之相似度 < 0.35 的份数」——
    后者直接回答「如果随机拿一份当基准，还剩几份算真正不同的候选」。
    """
    n = len(texts)
    if n < 2:
        return {}
    ps = [(jaccard(texts[i], texts[j]), i, j) for i in range(n) for j in range(i + 1, n)]
    sims = [p[0] for p in ps]
    hi = sum(1 for s in sims if s > 0.5) / len(sims)
    base = sorted((jaccard(texts[0], texts[i]), i) for i in range(1, n))
    distinct = sum(1 for s in sims if s < 0.35) / len(sims)
    return {"pairs": len(sims), "mean_sim": round(sum(sims) / len(sims), 4),
            "max_sim": round(max(sims), 4), "min_sim": round(min(sims), 4),
            "share_gt_0.5": round(hi, 4), "share_lt_0.35": round(distinct, 4),
            "vs_first_sims": [round(s, 3) for s, _ in base]}


def main() -> int:
    pools = json.loads((RES / "corpus_pools.json").read_text(encoding="utf-8"))["pools"]
    _, works, _ = split_works(SRC.read_text(encoding="utf-8-sig", errors="replace"))
    by = {w["num"]: w for w in works}

    ref = []
    for n in pools["reference"]["nums"]:
        body, _ = cp.clean(by[n]["body"], n)
        ref.extend(feats(w) for w in windows(body))
    held = []
    for n in pools["heldout"]["nums"]:
        body, _ = cp.clean(by[n]["body"], n)
        held.extend(feats(w) for w in windows(body))

    cw = {w: sum(r["fv"][w] for r in ref) / len(ref) for w in FUNCWORDS}
    sw = {w: (st.pstdev([r["fv"][w] for r in ref]) or 1e-6) for w in FUNCWORDS}
    add_fw(ref, cw, sw)
    add_fw(held, cw, sw)

    # 模式划分：只用参照池定分位点
    dl = [r["dialogue_line_share"] for r in ref]
    nu = [r["num_unit_per1k"] for r in ref]
    dl_hi = st.quantiles(dl, n=3)[1]
    dl_lo = st.quantiles(dl, n=3)[0]
    nu_hi = st.quantiles(nu, n=3)[1]
    modes = {
        "a": [r for r in ref if r["dialogue_line_share"] >= dl_hi],
        "b": [r for r in ref if r["num_unit_per1k"] >= nu_hi],
        "c": [r for r in ref if r["dialogue_line_share"] <= dl_lo],
    }
    print(f"参照池窗口 {len(ref)}；模式切点 dialogue≥{dl_hi:.1f} / ≤{dl_lo:.1f}，num_unit≥{nu_hi:.2f}")
    for k, v in modes.items():
        print(f"  {SCENES[k]} 模式 n={len(v)}")

    # 每模式各自的中心/尺度/带
    prof = {k: {"center": {}, "scale": {}, "band": {}, "sign": {}}
            for k in modes}
    for k, rows in modes.items():
        for f in SEL:
            xs = [r[f] for r in rows]
            q = st.quantiles(xs, n=20) if len(xs) >= 20 else [min(xs)] * 19 + [max(xs)]
            prof[k]["center"][f] = sum(xs) / len(xs)
            prof[k]["scale"][f] = st.pstdev(xs) or 1e-6
            prof[k]["band"][f] = (q[0], q[18])
        allm = {f: sum(r[f] for r in ref) / len(ref) for f in SEL}
        # 方向：该模式下「参照池均值 vs 全局 AI 旧批次」不可用（旧批次无场景标记），
        # 改用参照池内部方向不可得 → 统一采用全局画像 v3 的方向（已由 20 篇参照池估得）
        v3 = json.loads((RES / "score_profile_v3.json").read_text(encoding="utf-8"))
        prof[k]["sign"] = {f: v3["sign"][f] for f in SEL}

    # 样本
    files = sorted((RES / "samples_bon").glob("*.md"))
    samples = {}
    texts = {}
    for p in files:
        sc, var = p.stem.split("_")
        t = p.read_text(encoding="utf-8", errors="replace")
        r = feats(t)
        add_fw([r], cw, sw)
        r["file"], r["scene"], r["var"], r["chars"] = p.name, sc, var, n_chars(t)
        samples.setdefault(sc, []).append(r)
        texts.setdefault(sc, []).append(t)

    result = {"n_samples": len(files), "modes": {k: len(v) for k, v in modes.items()},
              "scenes": {}}
    for sc in sorted(samples):
        rows = samples[sc]
        pf = prof[sc]
        for r in rows:
            z = {f: pf["sign"][f] * (r[f] - pf["center"][f]) / pf["scale"][f] for f in SEL}
            r["score"] = sum(min(z[f], CAP) for f in SEL) / len(SEL)
            r["oob"] = [f for f in SEL if not (pf["band"][f][0] <= r[f] <= pf["band"][f][1])]
        rows.sort(key=lambda x: (len(x["oob"]), -x["score"]))
        ok = [r for r in rows if not r["oob"]]
        print(f"\n=== 场景 {sc}（{SCENES[sc]}） n={len(rows)} ===")
        print(f"  该模式带: " + "; ".join(
            f"{f} {pf['band'][f][0]:.2f}–{pf['band'][f][1]:.2f}" for f in SEL))
        print(f"  {'变体':<8}{'字数':>6}{'分数':>8}  出带轴")
        for r in rows:
            print(f"  {r['var']:<8}{r['chars']:>6}{r['score']:>8.3f}  {','.join(r['oob'])}")
        scores = [r["score"] for r in rows]
        print(f"  → 单份均值 {sum(scores)/len(scores):.3f}，最优 {max(scores):.3f}，"
              f"带内份数 {len(ok)}")
        dv = diversity(texts[sc])
        print(f"  → 多样性：成对 3-gram 平均相似 {dv['mean_sim']:.3f}"
              f"（最高 {dv['max_sim']:.3f} / 最低 {dv['min_sim']:.3f}），"
              f"相似>0.5 的对占 {dv['share_gt_0.5']:.1%}，<0.35 的对占 {dv['share_lt_0.35']:.1%}")
        result["scenes"][sc] = {
            "name": SCENES[sc], "n": len(rows),
            "band": {f: [round(pf["band"][f][0], 3), round(pf["band"][f][1], 3)] for f in SEL},
            "mean_score": round(sum(scores) / len(scores), 4),
            "best_score": round(max(scores), 4),
            "best_ok": (ok[0]["var"] if ok else None),
            "n_in_band": len(ok),
            "diversity": dv,
            "rows": [{"var": r["var"], "chars": r["chars"], "score": round(r["score"], 4),
                      "oob": r["oob"], "axes": {f: round(r[f], 3) for f in SEL}} for r in rows],
        }

    OUT.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\n-> {OUT}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
