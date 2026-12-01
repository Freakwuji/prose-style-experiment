# -*- coding: utf-8 -*-
"""R1 评测：对话占比（主）+ D作者（次）+ 句长 CV（三），三臂对比。

判据与口径见 `plans/13-流水线五轮.md` R1 预注册 与 `docs/gen_prompt_v4.md` §五。
关键纪律：
  - **被评对象与标尺同一参照池**：样本按自己的对话占比落 Q0(<5%) 或 D1(10–40%)，
    D 用该层自己的 mu/sd，分位用该层作者留出窗口刻度（`calibrate_stratum.build_pools`）；
  - 效应必须报比值 = 臂间差 / 同臂 SD，<1 记「未检出」；
  - 一次评估，不许反复调口径（#16）。

用法：python code/analyze_r1.py
产出：results/r1_report.json
"""
from __future__ import annotations

import json
import statistics as st
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from batch import delta                                    # noqa: E402
from metrics import n_chars, paragraphs, sentences          # noqa: E402
from narrative_dims import narr_dims                       # noqa: E402
from dlg_share import quote_char_share                     # noqa: E402
from variance_metrics import sentence_cv                   # noqa: E402
from calibrate_stratum import build_pools, pct_of           # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
RES = ROOT / "results"
BATCH = sys.argv[1] if len(sys.argv) > 1 else "r1b"

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

HUMAN = {"作者留出": 20.34, "何夕": 30.06, "网文": 28.49, "作者Q0": 0.00}
HUMAN_CV = {"作者": 0.598, "何夕": 0.611}
BAND = (15.0, 30.0)


def stratify(x: float) -> str:
    """按**段级**对白占比分层（沿用既有分层定义，不随口径改而改）。"""
    if x < 5:
        return "Q0"
    if x >= 10:
        return "D1"
    return "BUF"          # 5–10% 缓冲带：不立标尺，按最近层（D1）计并标注


def main() -> int:
    d = RES / f"samples_{BATCH}"
    meta = json.loads((RES / f"prompts_{BATCH}" / "_meta.json").read_text(encoding="utf-8"))
    pools = build_pools()

    rows = []
    for stem, m in meta.items():
        p = d / f"{stem}.md"
        if not p.exists():
            rows.append({"stem": stem, "arm": m["arm"], "missing": True})
            continue
        t = p.read_text(encoding="utf-8", errors="replace").strip()
        nd = narr_dims(t)
        s = stratify(nd["dialogue_line_share"])
        pool = pools["D1" if s == "BUF" else s]
        D = delta(t, pool["vocab"], pool["mu"], pool["sd"])
        ss = [x for x in sentences(t) if n_chars(x) > 0]
        rows.append({
            "stem": stem, "arm": m["arm"], "rep": m["rep"],
            "chars": n_chars(t), "sent": len(ss), "para": len(paragraphs(t)),
            "q": quote_char_share(t), "pshare": nd["dialogue_line_share"],
            "stratum": s,
            "D": round(D, 3), "pct": pct_of(D, pool["scale"]),
            "cv": round(sentence_cv(t), 3) if sentence_cv(t) == sentence_cv(t) else None,
        })

    ok = [r for r in rows if not r.get("missing")]
    miss = [r["stem"] for r in rows if r.get("missing")]

    print("=" * 92)
    print("R1 三臂评测（A 基础 / B 对白 / C 标点安慰剂）")
    print("=" * 92)
    if miss:
        print(f"!! 缺样本 {len(miss)} 份：{miss}")
    print(f"{'臂':<3}{'n':>3}{'引号字数占比%（主）':<22}{'中位':>7}{'极差':>12}{'段级%中位':>10}")
    by_arm = {}
    for r in ok:
        by_arm.setdefault(r["arm"], []).append(r)
    for arm in sorted(by_arm):
        g = by_arm[arm]
        dv = [x["q"] for x in g]
        pv = [x["pshare"] for x in g]
        print(f"{arm:<3}{len(g):>3}{'':<22}{st.median(dv):>7.2f}"
              f"{f'{min(dv):.1f}–{max(dv):.1f}':>12}{st.median(pv):>10.1f}")

    def ratio(a: str, b: str, key: str) -> tuple[float, float, float, float]:
        ga = [x[key] for x in by_arm.get(a, []) if x.get(key) is not None]
        gb = [x[key] for x in by_arm.get(b, []) if x.get(key) is not None]
        if not ga or not gb:
            return (float("nan"),) * 4
        ma, mb = st.median(ga), st.median(gb)
        sds = [st.pstdev(v) for v in (ga, gb) if len(v) > 1]
        pooled = (sum(s * s for s in sds) / len(sds)) ** 0.5 if sds else float("nan")
        # 带符号：正 = B 高于 C。只报绝对差会把「方向反了」显示成「有效应」。
        return ma, mb, ma - mb, (abs(ma - mb) / pooled if pooled else float("nan"))

    print("\n" + "-" * 92)
    print("效应：臂间差 ÷ 同臂 SD（<1 未检出 / 1–2 弱 / ≥2 有效应）")
    print("-" * 92)
    print(f"{'量':<10}{'B 中位':>9}{'C 中位':>9}{'B−C':>9}{'比值':>8}{'判定':>10}")
    verdicts = {}
    for key, name in (("q", "引号字数占比"), ("pshare", "对白段占比"),
                      ("D", "D作者"), ("cv", "句长CV")):
        ma, mb, gap, rat = ratio("B", "C", key)
        v = ("未检出" if rat != rat or rat < 1 else ("弱" if rat < 2 else "有效应"))
        if rat == rat and gap < 0:
            v += "（反向）"
        verdicts[key] = {"B": ma, "C": mb, "gap_signed": gap, "ratio": rat, "verdict": v}
        if rat == rat:
            print(f"{name:<10}{ma:>9.3f}{mb:>9.3f}{gap:>+9.3f}{rat:>8.2f}{v:>10}")
        else:
            print(f"{name:<10}{'—':>9}{'—':>9}{'—':>9}{'—':>8}{'缺数据':>10}")

    print("\n" + "-" * 92)
    print("逐份（D 按各自语域层评分；分位 = 在该层作者留出窗口里的位置）")
    print("-" * 92)
    print(f"{'stem':<6}{'臂':<3}{'字数':>6}{'句':>4}{'段':>4}{'引号%':>8}{'段级%':>7}{'层':>4}{'D':>7}{'分位':>7}{'句长CV':>8}")
    for r in sorted(ok, key=lambda x: (x["arm"], x["stem"])):
        print(f"{r['stem']:<6}{r['arm']:<3}{r['chars']:>6}{r['sent']:>4}{r['para']:>4}"
              f"{r['q']:>8.1f}{r['pshare']:>7.1f}{r['stratum']:>4}{r['D']:>7.3f}"
              f"{r['pct']:>7.1f}{(r['cv'] or 0):>8.3f}")

    # 判据核对（预注册，主判据 = 引号字数占比中位）
    bmed = st.median([x["q"] for x in by_arm.get("B", [])]) if by_arm.get("B") else float("nan")
    amed = st.median([x["q"] for x in by_arm.get("A", [])]) if by_arm.get("A") else float("nan")
    cmed = st.median([x["q"] for x in by_arm.get("C", [])]) if by_arm.get("C") else float("nan")
    branch = ("H1a 有效" if (BAND[0] <= bmed <= BAND[1] and amed < 5 and cmed < 5)
              else ("H1b 未生效" if bmed < 5 else "H1c 部分生效/有代价"))
    print("\n" + "-" * 92)
    print(f"预注册判定：A 中位 {amed:.2f}% / B 中位 {bmed:.2f}% / C 中位 {cmed:.2f}%")
    print(f"  H1a 条件：B ∈ [{BAND[0]:.0f},{BAND[1]:.0f}] 且 A <5 且 C <5  →  "
          f"{'成立' if branch.startswith('H1a') else '不成立'}")
    print(f"  当前分支：{branch}")
    print("  人类同语域参照（引号字数占比中位）："
          + " / ".join(f"{k} {v:.1f}%" for k, v in HUMAN.items()))
    cvs = [x["cv"] for x in ok if x["cv"] is not None]
    if cvs:
        print(f"  句长 CV 全部样本中位 {st.median(cvs):.3f}（作者 0.598 / 何夕 0.611 / 判据带 0.60–0.88）")

    out = {"batch": BATCH, "n": len(ok), "missing": miss,
           "arms": {a: {"n": len(g),
                        "q_median": st.median([x["q"] for x in g]),
                        "pshare_median": st.median([x["pshare"] for x in g]),
                        "D_median": st.median([x["D"] for x in g]),
                        "cv_median": st.median([x["cv"] for x in g if x["cv"] is not None])}
                    for a, g in by_arm.items()},
           "effects": verdicts, "branch": branch,
           "samples": [{k: v for k, v in r.items() if k != "para"} for r in ok]}
    (RES / "r1_report.json").write_text(json.dumps(out, ensure_ascii=False, indent=1),
                                        encoding="utf-8")
    print(f"\n写入 {RES / 'r1_report.json'}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
