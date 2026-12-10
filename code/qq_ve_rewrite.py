# -*- coding: utf-8 -*-
"""`plans/985` N1：**H1 的离线可行性实验**——把「V 型无主句」补主语改写，看 `Bc` 能不能降下来（0 calls）。

`plans/982` 的读数是：人类 `Bc` 命中 70.4% 是 E 型（`…了/满/完/掉` 收尾），AI 59.0% 是 V 型（首字 ∈ `VERBS_B`）。
`plans/983` 的 H1 假设「把 V 型改写成 E 型能压低 Bc」，原设计要 192 次**生成**才能测。
本工具**不生成**：直接在现有语料上做**最小改写**再复算，把 H1 的方向先验掉。

改写规则（R1，唯一实现；R2 把/被字句需宾语切分，未实现，列入限制）：
  对 `detect` 判为 V 型的每个小句（`no_subject(hc) and hc[0] in VERBS_B`），
  **在句首补一个主语**（取该小句之前**最近一次** `SUBJ` 命中；找不到时按 `--fallback` 决定补「他」或跳过）。
  补主语后 `SUBJ` 命中 ⇒ `no_subject` 返回 False ⇒ 不再计 `Bc`。**不增删任何其他字、不改标点。**

    python -X utf8 code/qq_ve_rewrite.py                # 全量（AI 98 臂 + 人类 300），写 results/qq_ve_rewrite.json
    python -X utf8 code/qq_ve_rewrite.py --limit 200    # 冒烟：每臂只取前 2 篇

只读语料、只写 results/ 与 stdout。0 calls。
"""
from __future__ import annotations

import argparse
import glob
import json
import os
import random
import re
import statistics as st
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import defect_axes as D          # noqa: E402
from cue_detect import cue_c3    # noqa: E402

SEED = 20261205
NBOOT = 2000
OUT = os.path.join(ROOT, "results", "qq_ve_rewrite.json")
HUMAN_ARM = os.path.join(ROOT, "results", "pool_n19", "a_human_pub_3a")
AI_ROOT = os.path.join(ROOT, "results", "pool_n19")
CLAUSE_SPLIT = re.compile(r"([，、；])")
PARA_SPLIT = re.compile(r"(\n\s*\n)")


def bc_rate(text):
    r = D.detect(text)
    return 1000.0 * r["n"]["Bc"] / max(r["hanzi"], 1), r["n"]["Bc"], r["hanzi"]


def v_targets_in(sent):
    """返回 (子串列表, 子串在 s 中的起止) —— 与 detect 的切法一致。"""
    toks = CLAUSE_SPLIT.split(sent)
    out = []
    for i in range(0, len(toks), 2):
        cl = toks[i]
        hc = D.hz(cl)
        if not hc or not D.no_subject(hc) or hc[0] not in D.VERBS_B:
            continue
        # 定位该子串在 sent 中的绝对区间
        start = sum(len(t) for t in toks[:i])
        out.append((start, start + len(cl), cl, hc))
    return toks, out


def rewrite(text, fallback="skip"):
    """返回 (改写后文本, 目标数, 已改写数, 兜底跳过数)。段分隔符原样保留。"""
    n_t = n_r = n_fb = 0
    toks = PARA_SPLIT.split(text)          # 偶数位=段，奇数位=分隔符
    for k in range(0, len(toks), 2):
        par = toks[k]
        ss = D.sents_of(par) if D.hz(par) else []
        if not ss:
            continue
        new_sents = []
        for s in ss:
            if len(D.hz(s)) <= 8:
                new_sents.append(s)
                continue
            _, tg = _v_targets(s)
            if not tg:
                new_sents.append(s)
                continue
            pieces, cur = [], 0
            ctx = "".join(new_sents)        # 同段已处理句 = 上下文
            for (a, b, cl, hc) in tg:
                n_t += 1
                m = None
                for m2 in D.SUBJ.finditer(s[:a]):
                    m = m2
                if m is None:
                    for m2 in D.SUBJ.finditer(ctx):
                        m = m2
                if m is not None:
                    pieces += [s[cur:a], m.group(1), cl]
                    cur = b
                    n_r += 1
                elif fallback == "ta":
                    pieces += [s[cur:a], "他", cl]
                    cur = b
                    n_r += 1
                    n_fb += 1
                else:
                    n_fb += 1
            pieces.append(s[cur:])
            new_sents.append("".join(pieces))
        toks[k] = _rejoin(par, ss, new_sents)
    return "".join(toks), n_t, n_r, n_fb


def _v_targets(s):
    return v_targets_in(s)


def _rejoin(par, ss, new_sents):
    """把改写后的句子按原顺序写回段：逐句替换首次出现位置。"""
    out = par
    for old, new in zip(ss, new_sents):
        if old == new:
            continue
        i = out.find(old)
        if i >= 0:
            out = out[:i] + new + out[i + len(old):]
    return out


def boot_ci(pairs):
    rnd = random.Random(SEED)
    n = len(pairs)
    if n < 5:
        return None
    ms = []
    for _ in range(NBOOT):
        s = [pairs[rnd.randrange(n)] for _ in range(n)]
        ms.append(st.fmean(s))
    ms.sort()
    return [round(ms[int(0.025 * NBOOT)], 3), round(ms[int(0.975 * NBOOT) - 1], 3)]


def side_feat(text):
    """副作用轴（只在小样本上算，成本高）。"""
    try:
        from band_twoside import feat
    except Exception:
        return None
    try:
        return feat(text)
    except Exception:
        return None


def run_docs(paths, fallback, side_every=0):
    rows, side = [], []
    for k, p in enumerate(paths):
        t = open(p, encoding="utf-8-sig").read()
        b0, nb0, h0 = bc_rate(t)
        rt, nt, nr, nfb = rewrite(t, fallback=fallback)
        b1, nb1, h1 = bc_rate(rt)
        c30 = 1 if cue_c3(t)[0] == 0 else 0
        c31 = 1 if cue_c3(rt)[0] == 0 else 0
        rows.append({"bc0": b0, "bc1": b1, "d": b1 - b0, "len0": h0, "len1": h1,
                     "c30": c30, "c31": c31, "tgt": nt, "rw": nr, "fb": nfb})
        if side_every and (k % side_every == 0):
            f0, f1 = side_feat(t), side_feat(rt)
            if f0 and f1:
                side.append({key: [round(f0[key], 3), round(f1[key], 3)] for key in f0})
    return rows, side


def summarize(rows, side, label):
    n = len(rows)
    tgt = sum(r["tgt"] for r in rows)
    rw = sum(r["rw"] for r in rows)
    fb = sum(r["fb"] for r in rows)
    bc0 = st.fmean([r["bc0"] for r in rows])
    bc1 = st.fmean([r["bc1"] for r in rows])
    d = st.fmean([r["d"] for r in rows])
    ci = boot_ci([r["d"] for r in rows])
    out = {"n_docs": n, "v_targets": tgt, "rewritten": rw, "fallback_skipped": fb,
           "rewrite_rate_pct": round(100.0 * rw / tgt, 1) if tgt else 0.0,
           "docs_with_targets_pct": round(100.0 * sum(1 for r in rows if r["tgt"]) / max(n, 1), 1),
           "bc_per_1k_before": round(bc0, 3), "bc_per_1k_after": round(bc1, 3),
           "bc_delta": round(d, 3), "bc_delta_ci": ci,
           "bc_median_before": round(st.median([r["bc0"] for r in rows]), 3),
           "bc_median_after": round(st.median([r["bc1"] for r in rows]), 3),
           "c3_zero_before_pct": round(100.0 * sum(r["c30"] for r in rows) / max(n, 1), 1),
           "c3_zero_after_pct": round(100.0 * sum(r["c31"] for r in rows) / max(n, 1), 1),
           "len_mean_before": round(st.fmean([r["len0"] for r in rows]), 1),
           "len_mean_after": round(st.fmean([r["len1"] for r in rows]), 1)}
    if side:
        keys = side[0].keys()
        out["side_axes"] = {k: {"before": round(st.fmean([s[k][0] for s in side]), 3),
                               "after": round(st.fmean([s[k][1] for s in side]), 3),
                               "n": len(side)} for k in keys}
    print("%-8s n=%5d ｜ 改写率 %5.1f%%（%d/%d，兜底跳过 %d）｜ Bc %.2f → %.2f（Δ %+.2f，CI %s）"
          " ｜ C3=0 %.1f%% → %.1f%% ｜ len %.0f → %.0f"
          % (label, n, out["rewrite_rate_pct"], rw, tgt, fb, bc0, bc1, d, ci,
             out["c3_zero_before_pct"], out["c3_zero_after_pct"],
             out["len_mean_before"], out["len_mean_after"]))
    if side:
        print("        副作用（%d 篇子样本）：%s" % (len(side),
              "｜".join("%s %.2f→%.2f" % (k, v["before"], v["after"]) for k, v in out["side_axes"].items())))
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int, default=0, help="每臂/人类最多取前 N 篇（冒烟用）")
    ap.add_argument("--fallback", default="skip", choices=["skip", "ta"])
    ap.add_argument("--side-every", type=int, default=0, help="每 N 篇算一次高成本副作用轴（0=不算）")
    ap.add_argument("--out", default="", help="输出 json 路径（默认 results/qq_ve_rewrite.json）")
    a = ap.parse_args()

    hum_paths = sorted(glob.glob(os.path.join(HUMAN_ARM, "s1c*.md")))
    if a.limit:
        hum_paths = hum_paths[: a.limit]
    feat = json.load(open(os.path.join(ROOT, "results", "qa_arm_features.json"), encoding="utf-8"))
    arm_paths = {}
    for name in sorted(feat["arms"]):
        d = os.path.join(AI_ROOT, name)
        if not os.path.isdir(d):
            continue
        ps = sorted(glob.glob(os.path.join(d, "s*c*.md")))
        if a.limit:
            ps = ps[: a.limit]
        if ps:
            arm_paths[name] = ps

    print("人类 %d 篇 ｜ AI %d 臂 %d 篇 ｜ fallback=%s\n"
          % (len(hum_paths), len(arm_paths), sum(len(v) for v in arm_paths.values()), a.fallback))

    H_rows, H_side = run_docs(hum_paths, a.fallback, side_every=1)
    H = summarize(H_rows, H_side, "人类")

    A_rows, A_side = [], []
    fam_rows = {}
    for name, ps in arm_paths.items():
        rows, side = run_docs(ps, a.fallback, side_every=a.side_every)
        A_rows += rows
        A_side += side
        m = re.search(r"_(s[1-4])(?:_|$)", name)
        if m:
            fam_rows.setdefault(m.group(1), []).extend(rows)
    A = summarize(A_rows, A_side, "AI")

    fam = {k: summarize(v, [], k) for k, v in sorted(fam_rows.items())}

    res = {"schema": "qq_ve_rewrite/1",
           "note": "N1（plans/985）：V 型无主句补主语改写的离线可行性；不生成、0 calls。",
           "rule": "对 no_subject ∧ 首字∈VERBS_B 的小句，在句首补上文最近一次 SUBJ 命中；不改其他字与标点",
           "fallback": a.fallback, "seed": SEED, "nboot": NBOOT,
           "criterion": "plans/983 H1：Bc 降 ≥0.5/千字 且 CI 不含 0，且 C3==0 回退 ≤5pp",
           "human": H, "ai": A, "families": fam}
    outp = a.out or OUT
    with open(outp, "w", encoding="utf-8") as fh:
        fh.write(json.dumps(res, ensure_ascii=False, indent=1) + "\n")
    print("\n✔ 已写", outp)
    ok = (A["bc_delta"] <= -0.5 and A["bc_delta_ci"] and A["bc_delta_ci"][1] < 0
          and A["c3_zero_after_pct"] >= A["c3_zero_before_pct"] - 5.0)
    print("H1 离线判据：%s（Δ %.2f，CI %s，C3=0 %.1f→%.1f）"
          % ("**成立**" if ok else "**未成立**", A["bc_delta"], A["bc_delta_ci"],
             A["c3_zero_before_pct"], A["c3_zero_after_pct"]))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
