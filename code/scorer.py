# -*- coding: utf-8 -*-
"""风格评分器：给任意文本打分「离刘慈欣有多远」，供 best-of-N 选稿。

三条设计决定及其理由：
  1) 参照池切成 700–1300 字的**段落对齐窗口**，不用硬切。
     硬切会把段落拦腰截断，段数虚增、段落均长虚低，段落层指标全部失真。
  2) 只用参照池（20 篇）建中心与尺度；留出池（6 篇）与 AI 样本全程不参与估计。
  3) 分数 = 各轴 |z| 的均值（z 相对参照池窗口），下限 0，越小越像。
     取绝对值是因为 AI 样本在各轴上的偏离方向不一致，带符号的距离会互相抵消。
"""
import json
import statistics as st
import sys
from pathlib import Path

ROOT = Path(r"D:\My World\Study\项目\文风")
sys.path.insert(0, str(ROOT / "code"))

import corpus_pools as cp                                  # noqa: E402
from split_liucixin import SRC, split_works                 # noqa: E402
from metrics import n_chars, paragraphs, metrics            # noqa: E402
from narrative_dims import FUNCWORDS, funcword_vector, narr_dims  # noqa: E402

RES = ROOT / "results"
PROFILE = RES / "score_profile.json"
LO, HI = 700, 1300
CAP = 3.0            # 单轴 z 封顶，防一个离群轴吃掉全部权重

# 入选轴：区分力强 + 不是彼此的重写
FEATS = ["de_per1k", "num_unit_per1k", "exposition_para_share",
         "dialogue_line_share", "para_mean_len", "dash_per1k", "simile_per1k"]


def windows(text: str):
    buf = ""
    for p in paragraphs(text):
        buf = (buf + "\n" + p) if buf else p
        if n_chars(buf) >= LO:
            if n_chars(buf) <= HI:
                yield buf
            buf = ""


def feats(text: str) -> dict:
    d = narr_dims(text)
    m = metrics(text)
    d.update({k: m[k] for k in ("para_mean_len", "dash_per1k", "share_le12",
                                "share_gt35", "mean_sent_len", "sent_len_cv")})
    d["fv"] = funcword_vector(text)
    return d


def build_profile():
    pools = json.loads((RES / "corpus_pools.json").read_text(encoding="utf-8"))["pools"]
    text = SRC.read_text(encoding="utf-8-sig", errors="replace")
    _, works, _ = split_works(text)
    by = {w["num"]: w for w in works}

    ref_rows = []
    for n in pools["reference"]["nums"]:
        body, _ = cp.clean(by[n]["body"], n)
        for w in windows(body):
            ref_rows.append(feats(w)
                            )
    held_rows = []
    for n in pools["heldout"]["nums"]:
        body, _ = cp.clean(by[n]["body"], n)
        for w in windows(body):
            held_rows.append(feats(w))

    cw = {w: sum(r["fv"][w] for r in ref_rows) / len(ref_rows) for w in FUNCWORDS}
    sw = {w: (st.pstdev([r["fv"][w] for r in ref_rows]) or 1e-6) for w in FUNCWORDS}
    center = {k: sum(r[k] for r in ref_rows) / len(ref_rows) for k in FEATS}
    scale = {k: (st.pstdev([r[k] for r in ref_rows]) or 1e-6) for k in FEATS}
    return {"center": center, "scale": scale, "funcword_center": cw,
            "funcword_scale": sw, "n_ref_windows": len(ref_rows)}, ref_rows, held_rows


def score_with(prof: dict, text: str) -> dict:
    d = feats(text)
    z = {k: (d[k] - prof["center"][k]) / prof["scale"][k] for k in FEATS}
    fwd = sum(abs(d["fv"][w] - prof["funcword_center"][w]) / prof["funcword_scale"][w]
              for w in FUNCWORDS) / len(FUNCWORDS)
    parts = [min(abs(v), CAP) for v in z.values()]
    parts.append(min(abs((fwd - 0.0) / 1.0) / 10.0 * CAP, CAP))   # 虚词单独归一
    return {"score": round(sum(parts) / len(parts), 4), "z": {k: round(v, 3) for k, v in z.items()},
            "fw_delta": round(fwd, 4)}


def main() -> int:
    prof, ref_rows, held_rows = build_profile()
    PROFILE.write_text(json.dumps(prof, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"参照池窗口 {len(ref_rows)} / 留出池窗口 {len(held_rows)}")
    print(f"中心: " + "  ".join(f"{k}={prof['center'][k]:.3f}±{prof['scale'][k]:.2f}" for k in FEATS))

    def sc(rows):
        return [score_with(prof, "")["score"] for _ in []] or None

    # 直接用特征矩阵算细分，避免重读文本
    def sub_score(r):
        z = {k: (r[k] - prof["center"][k]) / prof["scale"][k] for k in FEATS}
        fwd = sum(abs(r["fv"][w] - prof["funcword_center"][w]) / prof["funcword_scale"][w]
                  for w in FUNCWORDS) / len(FUNCWORDS)
        parts = [min(abs(v), CAP) for v in z.values()]
        parts.append(min(fwd / 3.0 * CAP, CAP))
        return (sum(parts) / len(parts)), fwd

    ref_s = [sub_score(r)[0] for r in ref_rows]
    held_s = [sub_score(r)[0] for r in held_rows]
    ai_s = []
    for d in sorted(RES.glob("samples*")):
        if not d.is_dir():
            continue
        for f in sorted(d.glob("*.md")):
            if f.name.startswith("_"):
                continue
            t = f.read_text(encoding="utf-8", errors="replace")
            if len(t) >= 200:
                ai_s.append(sub_score(feats(t))[0])

    def desc(xs):
        q = st.quantiles(xs, n=20) if len(xs) >= 20 else [min(xs)] * 19 + [max(xs)]
        return (f"n={len(xs):>4} mean={sum(xs)/len(xs):.3f} sd={st.pstdev(xs):.3f} "
                f"p50={st.median(xs):.3f} p90={q[17]:.3f} p95={q[18]:.3f}")

    print("\n--- 复合分（段落对齐窗口）---")
    print(f"参照池窗口  {desc(ref_s)}")
    print(f"留出池窗口  {desc(held_s)}")
    print(f"AI 样本     {desc(ai_s)}")

    def auc(pos, neg):
        return sum(1 for p in pos for n in neg if p < n) / (len(pos) * len(neg))

    print(f"\nAUC 留出池 vs AI = {auc(held_s, ai_s):.4f}")
    print(f"AUC 参照池 vs AI = {auc(ref_s, ai_s):.4f}")

    # 阈值：参照池 p90，看平衡准确率
    for pct, q in (("p85", 16), ("p90", 17), ("p95", 18)):
        thr = st.quantiles(ref_s, n=20)[q]
        tpr = sum(1 for x in held_s if x < thr) / len(held_s)
        tnr = sum(1 for x in ai_s if x >= thr) / len(ai_s)
        print(f"  阈值 {pct}={thr:.3f}  留出判同作者 {tpr:.2%}  AI 判非同一作者 {tnr:.2%}  "
              f"平衡准确率 {(tpr + tnr) / 2:.3f}")

    prof["ref_score"] = {"n": len(ref_s), "mean": round(sum(ref_s) / len(ref_s), 4),
                         "sd": round(st.pstdev(ref_s), 4),
                         "p50": round(st.median(ref_s), 4),
                         "p90": round(st.quantiles(ref_s, n=20)[17], 4),
                         "p95": round(st.quantiles(ref_s, n=20)[18], 4)}
    prof["heldout_score"] = {"n": len(held_s), "mean": round(sum(held_s) / len(held_s), 4)}
    prof["ai_score"] = {"n": len(ai_s), "mean": round(sum(ai_s) / len(ai_s), 4)}
    prof["auc_heldout_vs_ai"] = round(auc(held_s, ai_s), 4)
    prof["feats"] = FEATS
    PROFILE.write_text(json.dumps(prof, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\n-> {PROFILE}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
