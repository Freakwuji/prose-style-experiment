# -*- coding: utf-8 -*-
"""评分器 v3 + 选稿器。

修掉 v2 的两个方法学问题：
  1) 子集选择必须在**参照池 vs AI**上做（样本内），留出池只在最后评估一次。
     v2 在留出池上搜索 63 种组合取最大，那是测试集泄漏，0.9841 是乐观值。
  2) 「分最高」≠「最像」。评分器偏好长段、多数字、多「的」；无脑取极值会选出把这些
     推到极端的怪文。选稿规则改为：先要求每根轴都落在参照池 p5–p95 带内，
     再在带内取最高分；一篇都进不了带内就如实报负结果，不许放宽。

用法：
  python scorer_v3.py                      # 建画像 + 评估
  python scorer_v3.py score <文件或目录>    # 给已有样本打分排名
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
PROFILE = RES / "score_profile_v3.json"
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


def load_all():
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
    # 待测臂一律排除在训练类之外，否则选稿会自我印证。
    # 新增待测臂时必须加进这里：samples_bon（第 1 轮裸提示词）、samples_anchor（第 2 轮锚例）
    TEST_ARMS = {"samples_bon", "samples_anchor"}
    for d in sorted(RES.glob("samples*")):
        if not d.is_dir() or d.name in TEST_ARMS:
            continue
        for f in sorted(d.glob("*.md")):
            if not f.name.startswith("_"):
                t = f.read_text(encoding="utf-8", errors="replace")
                if len(t) >= 200:
                    r = feats(t)
                    r["batch"] = d.name
                    ai.append(r)
    return ref, held, ai


def fit(ref, ai, held=()):
    cw = {w: sum(r["fv"][w] for r in ref) / len(ref) for w in FUNCWORDS}
    sw = {w: (st.pstdev([r["fv"][w] for r in ref]) or 1e-6) for w in FUNCWORDS}
    # 只给留出池补算派生量，绝不用它估计任何参数
    for r in list(ref) + list(ai) + list(held):
        r["fw_delta"] = sum(abs(r["fv"][w] - cw[w]) / sw[w] for w in FUNCWORDS) / len(FUNCWORDS)
    center = {k: sum(r[k] for r in ref) / len(ref) for k in CANDS}
    scale = {k: (st.pstdev([r[k] for r in ref]) or 1e-6) for k in CANDS}
    ai_mean = {k: sum(r[k] for r in ai) / len(ai) for k in CANDS}
    sign = {k: (1.0 if center[k] > ai_mean[k] else -1.0) for k in CANDS}
    return {"center": center, "scale": scale, "sign": sign,
            "funcword_center": cw, "funcword_scale": sw}


def zof(prof, r, k):
    return prof["sign"][k] * (r[k] - prof["center"][k]) / prof["scale"][k]


def score(prof, r, sel):
    return sum(min(zof(prof, r, k), CAP) for k in sel) / len(sel)


def band(prof, ref):
    b = {}
    for k in CANDS:
        xs = [r[k] for r in ref]
        q = st.quantiles(xs, n=20)
        b[k] = (q[0], q[18])          # p5 .. p95
    return b


def build():
    ref, held, ai = load_all()
    prof = fit(ref, ai, held)

    # 1) 子集在「参照池 vs AI」上选（样本内），留出池不参与
    single = {k: auc([zof(prof, r, k) for r in ref], [zof(prof, r, k) for r in ai]) for k in CANDS}
    order = sorted(single, key=lambda x: -single[x])
    print("单轴 AUC（参照池样本内）: " + ", ".join(f"{k}({single[k]:.3f})" for k in order[:8]))

    best = (0.5, [])
    print(f"\n{'子集':<50}{'参照AUC':>9}{'留出AUC':>9}")
    for i in range(1, 9):
        sel = order[:i]
        a_in = auc([score(prof, r, sel) for r in ref], [score(prof, r, sel) for r in ai])
        a_out = auc([score(prof, r, sel) for r in held], [score(prof, r, sel) for r in ai])
        if a_in > best[0]:
            best = (a_in, sel)
        print(f"{'+'.join(sel):<50}{a_in:>9.4f}{a_out:>9.4f}")
    sel = best[1]
    print(f"\n按参照池选出子集: {sel}")

    # 2) 只评估一次
    a_out = auc([score(prof, r, sel) for r in held], [score(prof, r, sel) for r in ai])
    print(f"留出池 AUC（一次性评估）= {a_out:.4f}")

    print("\n逐批留一（子集固定后）:")
    for b in sorted({r['batch'] for r in ai}):
        neg = [r for r in ai if r["batch"] != b]
        this = [r for r in ai if r["batch"] == b]
        print(f"  {b:<16} 其他批 {auc([score(prof,r,sel) for r in held],[score(prof,r,sel) for r in neg]):.3f}"
              f"   该批 {auc([score(prof,r,sel) for r in held],[score(prof,r,sel) for r in this]):.3f}")

    # 3) 同场景严格对照
    print("\n分场景 AUC（只看同一场景的样本，排除题材混杂）:")
    by_scene = {}
    for r in ai:
        by_scene.setdefault(r["batch"], []).append(r)
    print(f"  （旧批次未按场景分组，共 {len(by_scene)} 批，此项待新批次生成后填）")

    bnd = band(prof, ref)
    print("\n带内参考范围（p5–p95）:")
    for k in sel:
        print(f"  {k:<24}{bnd[k][0]:>9.3f} .. {bnd[k][1]:>9.3f}")

    prof.update({"feats": sel,
                 "single_auc_in_sample": {k: round(v, 4) for k, v in single.items()},
                 "auc_heldout": round(a_out, 4),
                 "band": {k: [round(bnd[k][0], 4), round(bnd[k][1], 4)] for k in CANDS},
                 "n_ref_windows": len(ref), "n_held_windows": len(held), "n_ai": len(ai),
                 "center": {k: round(v, 6) for k, v in prof["center"].items()},
                 "scale": {k: round(v, 6) for k, v in prof["scale"].items()},
                 "sign": {k: int(v) for k, v in prof["sign"].items()},
                 "funcword_center": {k: round(v, 6) for k, v in prof["funcword_center"].items()},
                 "funcword_scale": {k: round(v, 6) for k, v in prof["funcword_scale"].items()},
                 "caveat": "以「作者 vs 本项目自产 AI 样本」训练；子集在参照池上选、留出池评估一次；"
                           "不保证适用于任意 AI 文本"})
    PROFILE.write_text(json.dumps(prof, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\n-> {PROFILE}")
    return prof


def rank(paths):
    prof = json.loads(PROFILE.read_text(encoding="utf-8"))
    sel, bnd = prof["feats"], prof["band"]
    rows = []
    for p in paths:
        t = Path(p).read_text(encoding="utf-8", errors="replace")
        r = feats(t)
        r["fw_delta"] = sum(abs(r["fv"][w] - prof["funcword_center"][w]) / prof["funcword_scale"][w]
                            for w in FUNCWORDS) / len(FUNCWORDS)
        out = [k for k in sel if not (bnd[k][0] <= r[k] <= bnd[k][1])]
        rows.append({"file": Path(p).name, "score": round(score(prof, r, sel), 4),
                     "oob": out, "n_oob": len(out),
                     "axes": {k: round(r[k], 2) for k in sel}})
    rows.sort(key=lambda x: (x["n_oob"], -x["score"]))
    print(f"{'文件':<28}{'带内':>5}{'分数':>8}  出带轴")
    for x in rows:
        print(f"{x['file']:<28}{'是' if x['n_oob']==0 else '否':>5}{x['score']:>8.3f}  "
              f"{','.join(x['oob'])}")
    ok = [x for x in rows if x["n_oob"] == 0]
    if ok:
        print(f"\n带内最优: {ok[0]['file']} (score={ok[0]['score']:.3f})")
    else:
        print(f"\n** 无一份进入带内 —— 这是负结果，记录之，不许放宽阈值 **")
    (RES / "bon_ranking.json").write_text(json.dumps(rows, ensure_ascii=False, indent=2),
                                         encoding="utf-8")
    return rows


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "score":
        ps = []
        for a in sys.argv[2:]:
            p = Path(a)
            ps.extend(sorted(p.glob("*.md")) if p.is_dir() else [p])
        rank([str(x) for x in ps])
    else:
        build()
