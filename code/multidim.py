# -*- coding: utf-8 -*-
"""R357：全维度噪声底。口径写死在 plans/207q。

每个维度：噪声底 F = 42 篇人类随机分半 200 次的 |A-B| 中位数；
臂距离 D = |臂 - 人类全部|；比值 R = D/F。R<=1 不可区分，>2 显著不像人。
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

import path_check as P                      # noqa: E402

R = ROOT / "results"
PS = (0.10, 0.25, 0.50, 0.75, 0.90)
DIMS = ["sent_mean", "sent_qvd", "clause_per_1000", "punct_dens",
        "fw_per_clause", "quote_per1k", "para_mean", "para_len_qvd", "max_comma"]


def quant(v, p):
    v = sorted(v)
    if not v:
        return 0.0
    k = (len(v) - 1) * p
    f = int(k)
    c = min(f + 1, len(v) - 1)
    return v[f] + (v[c] - v[f]) * (k - f)


def counts(text: str) -> dict:
    P.g.ENT = {}
    r = P.check_one("x.md", text, "A")["report"]
    return {"cjk": r["cjk"], "sents": r["sents"], "clauses": r["clauses"], "fw": r["fw"],
            "punct": r["punct"], "quotes": r["quotes"], "paras": r["paras"],
            "para_lens": r["para_lens"], "sent_lens": None, "max_comma": r["max_comma"],
            "_raw": r}


def sent_lens(text: str) -> list[int]:
    import apply_plan as A
    return [A.n(s) for p in text.split("\n") if p.strip() for s in A.split_keep(p)]


def pooled(texts: list[str], ref_sent_q, ref_para_q) -> dict:
    c = {k: 0 for k in ("cjk", "sents", "clauses", "fw", "punct", "quotes", "paras")}
    plens, mx = [], 0
    SL = []
    for t in texts:
        r = counts(t)
        for k in c:
            c[k] += r[k]
        plens += r["para_lens"]
        mx = max(mx, r["max_comma"])
        SL += sent_lens(t)
    cjk = max(1, c["cjk"])
    return {
        "sent_mean": cjk / max(1, c["sents"]),
        "sent_qvd": sum(abs(quant(SL, p) - ref_sent_q[i]) for i, p in enumerate(PS)) / len(PS),
        "clause_per_1000": c["clauses"] / cjk * 1000,
        "punct_dens": c["punct"] / cjk,
        "fw_per_clause": c["fw"] / max(1, c["clauses"]),
        "quote_per1k": c["quotes"] / cjk * 1000,
        "para_mean": cjk / max(1, c["paras"]),
        "para_len_qvd": sum(abs(quant(plens, p) - ref_para_q[i]) for i, p in enumerate(PS)) / len(PS),
        "max_comma": mx,
    }


def main() -> int:
    corp = json.loads((R / "corpus_v2.json").read_text(encoding="utf-8"))
    texts = [it["text"] for it in corp["human"]]
    all_sl = [x for t in texts for x in sent_lens(t)]
    all_pl = []
    for t in texts:
        all_pl += counts(t)["para_lens"]
    ref_sq = [quant(all_sl, p) for p in PS]
    ref_pq = [quant(all_pl, p) for p in PS]
    H = pooled(texts, ref_sq, ref_pq)
    print("人类（42 篇）：" + "  ".join("%s=%.3f" % (k, H[k]) for k in DIMS))

    rng = random.Random(20261205)
    idx = list(range(len(texts)))
    floors = {k: [] for k in DIMS}
    for _ in range(200):
        rng.shuffle(idx)
        a = [texts[i] for i in idx[:21]]
        b = [texts[i] for i in idx[21:]]
        # 分半时以"全人类"为参照算 QVD，保证可比
        ma, mb = pooled(a, ref_sq, ref_pq), pooled(b, ref_sq, ref_pq)
        for k in DIMS:
            floors[k].append(abs(ma[k] - mb[k]))
        # QVD 维：噪声底 = 两半**彼此**的五点偏差（与 R356 一致），而不是各自对全池
        sa = [x for t in a for x in sent_lens(t)]
        sb = [x for t in b for x in sent_lens(t)]
        floors["sent_qvd"][-1] = sum(abs(quant(sa, q) - quant(sb, q))
                                    for q in PS) / len(PS)
        pa = [y for t in a for y in counts(t)["para_lens"]]
        pb = [y for t in b for y in counts(t)["para_lens"]]
        floors["para_len_qvd"][-1] = sum(abs(quant(pa, q) - quant(pb, q))
                                        for q in PS) / len(PS)
    F = {k: st.median(v) for k, v in floors.items()}
    print("噪声底：" + "  ".join("%s=%.3f" % (k, F[k]) for k in DIMS))

    arms = {}
    for d in sorted((R / "gen_v9").iterdir()):
        if not d.is_dir():
            continue
        fs = sorted(d.glob("sc*.md"))
        if len(fs) < 3:
            continue
        if sum(len(sent_lens(f.read_text(encoding="utf-8"))) for f in fs) < 50:
            continue
        arms[d.name] = pooled([f.read_text(encoding="utf-8") for f in fs], ref_sq, ref_pq)

    print("\n%-11s %s" % ("臂", "".join("%9s" % k[:9] for k in DIMS)))
    for name, m in arms.items():
        print("%-11s %s" % (name, "".join(
            "%9.2f" % ((abs(m[k] - H[k]) / F[k]) if F[k] else -9) for k in DIMS)))

    print("\n各维度 R≤1.0 的臂：")
    for k in DIMS:
        if not F[k]:
            print("  %-16s （噪声底为 0，极端统计量，本维不可用）" % k)
            continue
        ok = [n for n, m in arms.items() if abs(m[k] - H[k]) / F[k] <= 1.0]
        print("  %-16s %s" % (k, ", ".join(ok) if ok else "（无）"))

    if "a34a" in arms:
        m = arms["a34a"]
        print("\nP3/P4 —— a34a 逐维：")
        cnt = {"过": 0, "擦": 0, "远": 0}
        for k in DIMS:
            r = abs(m[k] - H[k]) / F[k] if F[k] else 0
            tag = "过" if r <= 1.0 else ("擦" if r <= 2.0 else "远")
            cnt[tag] += 1
            print("  %-16s R=%6.2f  %s  (臂 %.2f vs 人 %.2f)"
                  % (k, r, tag, m[k], H[k]))
        print("  计数：%s" % cnt)

    if "--json" in sys.argv:
        p = R / "multidim.json"
        p.write_text(json.dumps({"human": H, "floor": F,
                                 "arms": {n: {k: abs(m[k] - H[k]) / F[k] if F[k] else None
                                              for k in DIMS} for n, m in arms.items()}},
                                ensure_ascii=False, indent=1), encoding="utf-8", newline="")
        print("→ %s" % p)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
