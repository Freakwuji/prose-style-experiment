# -*- coding: utf-8 -*-
"""零生成验证：叙事层/韵律层特征在刘慈欣参照池 vs 207 份 AI 样本上的区分力，
并逐条检验 docs/author-self-account.md 里的假设。

只读。输出 results/narrative_dims.json。
"""
import json
import statistics as st
import sys
from pathlib import Path

ROOT = Path(r"D:\My World\Study\项目\文风")
sys.path.insert(0, str(ROOT / "code"))

import corpus_pools as cp                                   # noqa: E402
from split_liucixin import SRC, split_works                  # noqa: E402
from narrative_dims import narr_dims, funcword_vector, NARR_DIMS, FUNCWORDS  # noqa: E402

RES = ROOT / "results"
OUT = RES / "narrative_dims.json"


def load(paths):
    rows = []
    for pid, txt in paths:
        d = narr_dims(txt)
        d["id"] = pid
        d["fv"] = funcword_vector(txt)
        rows.append(d)
    return rows


def reference_texts():
    text = SRC.read_text(encoding="utf-8-sig", errors="replace")
    _, works, _ = split_works(text)
    by = {w["num"]: w for w in works}
    nums = json.loads((RES / "corpus_pools.json").read_text(encoding="utf-8"))["pools"]["reference"]["nums"]
    out = []
    for n in nums:
        body, _ = cp.clean(by[n]["body"], n)
        out.append((f"W{n:02d}", body))
    return out


def ai_texts():
    out = []
    for d in sorted(RES.glob("samples*")):
        if not d.is_dir():
            continue
        for f in sorted(d.glob("*.md")):
            if f.name.startswith("_"):
                continue
            t = f.read_text(encoding="utf-8", errors="replace")
            if len(t) >= 200:
                out.append((f"{d.name}/{f.stem}", t))
    return out


def m(rows, k):
    xs = [r[k] for r in rows]
    return sum(xs) / len(xs), (st.pstdev(xs) if len(xs) > 1 else 0.0)


def main() -> int:
    ref = load(reference_texts())
    ai = load(ai_texts())
    print(f"reference={len(ref)}  ai={len(ai)}\n")

    # 虚词中心：参照池
    cents = {w: m([r["fv"][w] for r in ref], 0) for w in []}  # placeholder
    cw = {}
    sw = {}
    for w in FUNCWORDS:
        xs = [r["fv"][w] for r in ref]
        cw[w] = sum(xs) / len(xs)
        sw[w] = st.pstdev(xs) or 1e-6

    def delta(r):
        return sum(abs(r["fv"][w] - cw[w]) / sw[w] for w in FUNCWORDS) / len(FUNCWORDS)

    for r in ref:
        r["fw_delta"] = delta(r)
    for r in ai:
        r["fw_delta"] = delta(r)

    dims = NARR_DIMS + ["fw_delta"]
    print(f"{'特征':<24}{'刘慈欣 mean(sd)':>24}{'AI mean(sd)':>24}{'d':>7}{'AI>刘均值':>10}")
    out = {"reference": {"n": len(ref)}, "ai": {"n": len(ai)}, "dims": {}}
    for k in dims:
        a_mu, a_sd = m(ref, k)
        b_mu, b_sd = m(ai, k)
        d = (b_mu - a_mu) / (a_sd or 1e-9)
        over = sum(1 for r in ai if r[k] > a_mu) / len(ai)
        out["dims"][k] = {"ref_mean": round(a_mu, 3), "ref_sd": round(a_sd, 3),
                          "ai_mean": round(b_mu, 3), "ai_sd": round(b_sd, 3),
                          "cohen_d": round(d, 3), "ai_share_above": round(over, 3)}
        print(f"{k:<24}{a_mu:>12.3f}({a_sd:.3f})   {b_mu:>12.3f}({b_sd:.3f})   {d:>7.2f}{over:>10.2%}")

    # 假设检验
    print("\n--- 假设 ---")
    verdicts = []

    a_mu, _ = m(ref, "dialogue_line_share")
    b_mu, _ = m(ai, "dialogue_line_share")
    verdicts.append(("A1 他的对白密度不高于一般小说（自述「减少对话」）",
                     f"刘 {a_mu:.1f}% vs AI {b_mu:.1f}%",
                     "成立" if a_mu <= b_mu else "**不成立**（他比 AI 更爱用对白）"))

    for k, nm in (("num_unit_per1k", "C2 数字与尺度密度更高"), ("exposition_para_share", "C1/语体融合 说明段更多")):
        a_mu, _ = m(ref, k)
        b_mu, _ = m(ai, k)
        verdicts.append((nm, f"刘 {a_mu:.2f} vs AI {b_mu:.2f}",
                         "成立" if a_mu > b_mu else "**不成立**"))

    a_mu, a_sd = m(ref, "head_numeral_gap")
    pos = sum(1 for r in ref if r["head_numeral_gap"] > 0)
    verdicts.append(("D1 开篇比全篇更少数字（从现实起步）",
                     f"均值 {a_mu:+.3f}，{pos}/{len(ref)} 篇为正",
                     "成立" if a_mu < 0 else "**不成立**（开篇反而更多数字）"))

    for k, nm in (("simile_per1k", "B1 比喻标记更少（语言透明）"), ("de_per1k", "B 修饰（的）更少")):
        a_mu, _ = m(ref, k)
        b_mu, _ = m(ai, k)
        verdicts.append((nm, f"刘 {a_mu:.2f} vs AI {b_mu:.2f}",
                         "成立" if a_mu < b_mu else "**不成立**"))

    for nm, detail, v in verdicts:
        print(f"  {nm}\n      {detail} -> {v}")
        out.setdefault("verdicts", []).append({"hypothesis": nm, "detail": detail, "verdict": v})

    OUT.write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\n-> {OUT}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
