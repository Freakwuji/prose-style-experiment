# -*- coding: utf-8 -*-
"""`plans/989` M3：三条改写路线的**代价对比**——同样压 `Bc`，谁最少推高 `ci`？

`plans/985` 证明 R1（补主语）能压 `Bc`，但每降 1 点要付 6.71 点 `ci`（补的代词把 `ci` 顶上去）。
本工具比较三条路线在同一批 AI 稿上的**交换比**（`Δci / |ΔBc|`，越小越好）：

  R1  补主语：句首插入上文最近的人物指称（`plans/985` 已测，本工具复现作基准）
  R2L 把字句（受限）：V 型小句若以**单字动词 + 常见受事名词**开头，改写成「把 + 受事 + 动词」
       例：「推开门」→「把门推开」。**不加任何代词**，首字变「把」（∉ `VERBS_B`）⇒ 不再计 `Bc`
  R3  逗号合并：把 V 型小句与前一小句用**删逗号**合并（不增字）
       例：「他推开门，走进房间」→「他推开门走进房间」。合并后整句含主语 ⇒ 不再计 `Bc`

三条都只做**最小编辑**，不增删实词（R2L 只加一个「把」），因此可逐篇比对副作用。

    python -X utf8 code/qq_ve_rewrite_r23.py [--limit 2000]
输出 `results/qq_ve_rewrite_r23.json`。只读语料、只写 results/、0 calls。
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
from band_twoside import feat    # noqa: E402
from qq_ve_rewrite import bc_rate, rewrite  # noqa: E402

OUT = os.path.join(ROOT, "results", "qq_ve_rewrite_r23.json")
POOL = os.path.join(ROOT, "results", "pool_n19")
FEAT = os.path.join(ROOT, "results", "qa_arm_features.json")
CLAUSE = re.compile(r"([，、；])")
PARA = re.compile(r"(\n\s*\n)")
# 受限把字句：单字动词 + 常见受事名词起始
OBJ_START = set("门窗手头眼脸嘴脚腿桌椅杯盒屏墙地包纸本笔灯车楼房枪刀板柜箱袋衣镜手机")

_CJK = re.compile(r"[\u4e00-\u9fff]")


def hz(t):
    return len(_CJK.findall(t))


def clause_slots(sent):
    """返回 [(start, end, text)]，与 detect 的切法一致（偶数位为小句）。"""
    toks = CLAUSE.split(sent)
    out, pos = [], 0
    for i in range(0, len(toks), 2):
        out.append((pos, pos + len(toks[i]), toks[i], i))
        pos += len(toks[i]) + (len(toks[i + 1]) if i + 1 < len(toks) else 0)
    return toks, out


def is_v(hc):
    return bool(hc) and D.no_subject(hc) and hc[0] in D.VERBS_B


def rewrite_r2l(text):
    """受限把字句：'推开门' → '把门推开'。只对单字动词 + 常见受事首字生效。"""
    n_t = n_r = 0
    toks = PARA.split(text)
    for k in range(0, len(toks), 2):
        par = toks[k]
        ss = D.sents_of(par) if hz(par) else []
        new = []
        for s in ss:
            if hz(s) <= 8:
                new.append(s)
                continue
            toks_c, slots = clause_slots(s)
            pieces, cur = [], 0
            for (a, b, cl, idx) in slots:
                hc = D.hz(cl)
                if not is_v(hc):
                    continue
                n_t += 1
                if len(hc) >= 3 and hc[1] in OBJ_START:
                    obj, vb = hc[1:], hc[0]
                    pieces += [s[cur:a], "把" + obj + vb]
                    cur = b
                    n_r += 1
            pieces.append(s[cur:])
            new.append("".join(pieces))
        toks[k] = _rejoin(par, ss, new)
    return "".join(toks), n_t, n_r


def rewrite_r3(text):
    """逗号合并：V 型小句与前一小句删逗号合并（不增字）。"""
    n_t = n_r = 0
    toks = PARA.split(text)
    for k in range(0, len(toks), 2):
        par = toks[k]
        ss = D.sents_of(par) if hz(par) else []
        new = []
        for s in ss:
            if hz(s) <= 8:
                new.append(s)
                continue
            toks_c, slots = clause_slots(s)
            drop = set()
            for j, (a, b, cl, idx) in enumerate(slots):
                hc = D.hz(cl)
                if not is_v(hc):
                    continue
                n_t += 1
                if j == 0:
                    continue          # 句首小句没有前句可合
                sep_idx = idx - 1     # 前一个分隔符在 toks_c 里的位置
                if sep_idx >= 0 and toks_c[sep_idx] in ("，", "、", "；"):
                    drop.add(sep_idx)
                    n_r += 1
            if drop:
                s2 = "".join(t for i, t in enumerate(toks_c) if i not in drop)
                new.append(s2)
            else:
                new.append(s)
        toks[k] = _rejoin(par, ss, new)
    return "".join(toks), n_t, n_r


def _rejoin(par, ss, new_sents):
    out = par
    for old, new in zip(ss, new_sents):
        if old == new:
            continue
        i = out.find(old)
        if i >= 0:
            out = out[:i] + new + out[i + len(old):]
    return out


SENT_END = re.compile(r"[。！？…]+")


def metrics(t):
    """逗号密度、小句长、句长——R3 的主要代价所在。"""
    n = max(hz(t), 1)
    commas = len(re.findall(r"[，、；]", t))
    clauses = [c for c in re.split(r"[，、；。！？…\n]+", t) if hz(c)]
    sents = [x for x in SENT_END.split(t) if hz(x)]
    return {"comma_per_1k": 1000.0 * commas / n,
            "clause_len": st.fmean([hz(c) for c in clauses]) if clauses else 0.0,
            "sent_len": st.fmean([hz(x) for x in sents]) if sents else 0.0}


def sample_paths(limit):
    feat_j = json.load(open(FEAT, encoding="utf-8"))
    arms = sorted(feat_j["arms"])
    per = max(1, limit // max(1, len(arms)))
    out = []
    for a in arms:
        ps = sorted(glob.glob(os.path.join(POOL, a, "s*c*.md")))
        out += ps[:per]
    return out[:limit] if limit else out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int, default=2000)
    a = ap.parse_args()
    paths = sample_paths(a.limit)
    print("样本 %d 篇（每臂均摊）\n" % len(paths))
    rows = {k: [] for k in ("R1", "R2L", "R3")}
    side = {k: [] for k in rows}
    for p in paths:
        t = open(p, encoding="utf-8-sig").read()
        b0, _, _ = bc_rate(t)
        c30 = cue_c3(t)[0] == 0
        f0 = feat(t)
        m0 = metrics(t)
        res = {"R1": rewrite(t, fallback="skip"), "R2L": rewrite_r2l(t), "R3": rewrite_r3(t)}
        for k, (tx, nt, nr, *_rest) in res.items():
            b1, _, _ = bc_rate(tx)
            rows[k].append({"bc0": b0, "bc1": b1, "d": b1 - b0, "nt": nt, "nr": nr,
                            "c31": cue_c3(tx)[0] == 0})
            f1 = feat(tx)
            m1 = metrics(tx)
            side[k].append({"ci": [f0["ci"], f1["ci"]], "S1": [f0["S1"], f1["S1"]],
                            "O3c": [f0["O3c"], f1["O3c"]],
                            "comma": [m0["comma_per_1k"], m1["comma_per_1k"]],
                            "clause": [m0["clause_len"], m1["clause_len"]],
                            "sent": [m0["sent_len"], m1["sent_len"]]})
        rows["R1"][-1]["c30"] = c30
    hpaths = sorted(glob.glob(os.path.join(ROOT, "results", "pool_n19", "a_human_pub_3a", "s1c*.md")))
    hm = [metrics(open(p, encoding="utf-8-sig").read()) for p in hpaths]
    hum = {"n": len(hm),
           "comma_per_1k": round(st.fmean([x["comma_per_1k"] for x in hm]), 2),
           "clause_len": round(st.fmean([x["clause_len"] for x in hm]), 2),
           "sent_len": round(st.fmean([x["sent_len"] for x in hm]), 2),
           "bc_per_1k": round(st.fmean([bc_rate(open(p, encoding="utf-8-sig").read())[0] for p in hpaths]), 3),
           "ci": round(st.fmean([feat(open(p, encoding="utf-8-sig").read())["ci"] for p in hpaths]), 2)}
    print("人类基线（n=%d）：Bc %.2f ｜ ci %.2f ｜ 逗号/千字 %.2f ｜ 小句长 %.2f ｜ 句长 %.2f\n"
          % (hum["n"], hum["bc_per_1k"], hum["ci"], hum["comma_per_1k"], hum["clause_len"], hum["sent_len"]))
    out = {"schema": "qq_ve_rewrite_r23/1", "human_baseline": hum,
           "note": "M3（plans/989）：R1 补主语 / R2L 受限把字句 / R3 逗号合并 的 Bc- ci 交换比（同批 AI 稿）",
           "n_docs": len(paths), "lines": {}}
    print("%-5s ｜ 改写率 ｜ Bc 前 → 后 ｜ ΔBc ｜ ci 前 → 后 ｜ Δci ｜ **交换比** ｜ 逗号/千字 前→后 ｜ 小句长 前→后 ｜ 句长 前→后"
          % "路线")
    for k in ("R1", "R2L", "R3"):
        r = [x for x in rows[k] if x.get("nt")]
        nt = sum(x["nt"] for x in r) if r else 0
        nr = sum(x["nr"] for x in r) if r else 0
        b0 = st.fmean([x["bc0"] for x in rows[k]])
        b1 = st.fmean([x["bc1"] for x in rows[k]])
        ci0 = st.fmean([x["ci"][0] for x in side[k]])
        ci1 = st.fmean([x["ci"][1] for x in side[k]])
        dbc = b1 - b0
        dci = ci1 - ci0
        ratio = (dci / abs(dbc)) if dbc else float("nan")
        c3b = 100.0 * sum(1 for x in rows[k] if x.get("c30")) / max(1, len(rows[k])) if k == "R1" else None
        c3a = 100.0 * sum(1 for x in rows[k] if x["c31"]) / max(1, len(rows[k]))
        out["lines"][k] = {"rewrite_rate_pct": round(100.0 * nr / nt, 1) if nt else 0.0,
                           "bc_before": round(b0, 3), "bc_after": round(b1, 3), "dbc": round(dbc, 3),
                           "ci_before": round(ci0, 3), "ci_after": round(ci1, 3), "dci": round(dci, 3),
                           "exchange_ratio": round(ratio, 2) if ratio == ratio else None,
                           "c3_zero_after_pct": round(c3a, 1),
                           "s1_delta": round(st.fmean([x["S1"][1] - x["S1"][0] for x in side[k]]), 3),
                           "o3c_delta": round(st.fmean([x["O3c"][1] - x["O3c"][0] for x in side[k]]), 3),
                           "comma_before": round(st.fmean([x["comma"][0] for x in side[k]]), 2),
                           "comma_after": round(st.fmean([x["comma"][1] for x in side[k]]), 2),
                           "clause_before": round(st.fmean([x["clause"][0] for x in side[k]]), 2),
                           "clause_after": round(st.fmean([x["clause"][1] for x in side[k]]), 2),
                           "sent_before": round(st.fmean([x["sent"][0] for x in side[k]]), 2),
                           "sent_after": round(st.fmean([x["sent"][1] for x in side[k]]), 2)}
        L = out["lines"][k]
        print("%-5s ｜ %5.1f%% ｜ %5.2f → %5.2f ｜ %+5.2f ｜ %6.2f → %6.2f ｜ %+5.2f ｜ %8.2f ｜ %5.2f → %5.2f ｜ %4.2f → %4.2f ｜ %5.2f → %5.2f"
              % (k, L["rewrite_rate_pct"], L["bc_before"], L["bc_after"], L["dbc"],
                 L["ci_before"], L["ci_after"], L["dci"],
                 L["exchange_ratio"] if L["exchange_ratio"] is not None else float("nan"),
                 L["comma_before"], L["comma_after"], L["clause_before"], L["clause_after"],
                 L["sent_before"], L["sent_after"]))
    with open(OUT, "w", encoding="utf-8") as fh:
        fh.write(json.dumps(out, ensure_ascii=False, indent=1) + "\n")
    print("\n✔ 已写", OUT)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
