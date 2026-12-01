# -*- coding: utf-8 -*-
"""R2 评测：句长 CV（主判据）+ 长句上限。

用法：python code/analyze_r2.py [batch]   # 默认 r2
判据（预注册 plans/13 §R2）：
  B 臂句长 CV 中位 ≥ 0.60  且  B vs C 比值 ≥ 2  → 有效
  否则 未检出（不许拿 A→B 的差充数，A→B 里含批次/场景噪声）
"""
from __future__ import annotations

import json
import statistics as st
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "code"))

from batch import delta, check_ready                   # noqa: E402
from metrics import n_chars, sentences, paragraphs       # noqa: E402
from dlg_share import quote_char_share                   # noqa: E402
from calibrate_stratum import build_pools, pct_of        # noqa: E402
from variance_metrics import sentence_cv                 # noqa: E402

RES = ROOT / "results"
BATCH = sys.argv[1] if len(sys.argv) > 1 else "r2"

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

# 人类同一层（无对白窗口）实测，见 results/sentlen_profile.json
HUMAN = {
    "作者Q0参考": {"cv": 0.619, "ge60": 20.0, "p90": 76, "mean": 38.45, "sent": 20},
    "作者Q0留出": {"cv": 0.575, "ge60": 17.6, "p90": 72, "mean": 37.96, "sent": 20},
    "何夕Q0":    {"cv": 0.559, "ge60": 5.4, "p90": 49, "mean": 26.62, "sent": 36},
}
BAND = (0.60, 0.88)


def q(xs, k):
    xs = sorted(xs)
    return xs[min(len(xs) - 1, int(k * len(xs)))]


def main() -> int:
    d = RES / f"samples_{BATCH}"
    ready = not check_ready(d)
    meta = json.loads((RES / f"prompts_{BATCH}" / "_meta.json").read_text(encoding="utf-8"))
    pools = build_pools()

    rows, missing = [], []
    for stem, m in sorted(meta.items()):
        p = d / f"{stem}.md"
        if not p.exists():
            missing.append(stem)
            continue
        t = p.read_text(encoding="utf-8", errors="replace").strip()
        ls = [n_chars(s) for s in sentences(t) if n_chars(s) > 0]
        if len(ls) < 10:
            missing.append(stem)
            continue
        pool = pools["Q0"]
        D = delta(t, pool["vocab"], pool["mu"], pool["sd"])
        rows.append({
            "stem": stem, "arm": m["arm"],
            "chars": n_chars(t), "sent": len(ls), "para": len(paragraphs(t)),
            "mean": round(st.mean(ls), 2), "sd": round(st.pstdev(ls), 2),
            "cv": round(st.pstdev(ls) / st.mean(ls), 3),
            "le6": round(100 * sum(1 for v in ls if v <= 6) / len(ls), 1),
            "ge40": round(100 * sum(1 for v in ls if v >= 40) / len(ls), 1),
            "ge60": round(100 * sum(1 for v in ls if v >= 60) / len(ls), 1),
            "p90": q(ls, .90), "max": max(ls),
            "q": quote_char_share(t),
            "D": round(D, 3), "pct": pct_of(D, pool["scale"]),
        })

    if missing:
        print(f"!! 缺样本 {len(missing)} 份：{missing}")

    print("=" * 100)
    print(f"R2 句长 CV 三臂评测（批次 {BATCH}；A 底座 / B 换方差块 / C 视角安慰剂）")
    print("=" * 100)
    by_arm = {}
    for r in rows:
        by_arm.setdefault(r["arm"], []).append(r)

    print(f"\n{'臂':<3}{'n':>3}{'CV中位':>9}{'CV极差':>14}{'句数中位':>9}{'均值句长':>9}"
          f"{'≥60字%':>8}{'P90':>5}{'最长':>5}{'D中位':>8}{'分位':>7}")
    for arm in sorted(by_arm):
        g = by_arm[arm]
        cv = [x["cv"] for x in g]
        print(f"{arm:<3}{len(g):>3}{st.median(cv):>9.3f}"
              f"{f'{min(cv):.2f}–{max(cv):.2f}':>14}"
              f"{st.median([x['sent'] for x in g]):>9.0f}"
              f"{st.median([x['mean'] for x in g]):>9.2f}"
              f"{st.median([x['ge60'] for x in g]):>8.1f}"
              f"{st.median([x['p90'] for x in g]):>5.0f}"
              f"{max(x['max'] for x in g):>5}"
              f"{st.median([x['D'] for x in g]):>8.3f}"
              f"{st.median([x['pct'] for x in g]):>7.1f}")

    print(f"\n{'人类同层参照':<12}{'CV窗中位':>10}{'≥60字%':>9}{'P90':>6}{'均值':>7}{'句/窗':>7}")
    for k, v in HUMAN.items():
        print(f"{k:<12}{v['cv']:>10.3f}{v['ge60']:>9.1f}{v['p90']:>6}{v['mean']:>7.2f}{v['sent']:>7}")

    def ratio(ka, kb, key):
        ga = [x[key] for x in by_arm.get(ka, []) if x[key] is not None]
        gb = [x[key] for x in by_arm.get(kb, []) if x[key] is not None]
        if len(ga) < 2 or len(gb) < 2:
            return float("nan"), float("nan"), float("nan"), float("nan")
        ma, mb = st.median(ga), st.median(gb)
        sds = [st.pstdev(v) for v in (ga, gb) if len(v) > 1]
        pooled = (sum(s * s for s in sds) / len(sds)) ** 0.5 if sds else float("nan")
        return ma, mb, ma - mb, (abs(ma - mb) / pooled if pooled else float("nan"))

    print(f"\n{'量':<12}{'B 中位':>9}{'C 中位':>9}{'B−C':>9}{'比值':>8}{'判定':>12}")
    verdicts = {}
    for key, name in (("cv", "句长CV"), ("ge60", "≥60字占比"), ("p90", "P90句长"),
                      ("D", "D作者"), ("mean", "均值句长")):
        ma, mb, gap, rat = ratio("B", "C", key)
        v = ("缺数据" if rat != rat else
             ("未检出" if rat < 1 else ("弱" if rat < 2 else "有效应")))
        if rat == rat and gap < 0:
            v += "（反向）"
        verdicts[key] = {"B": ma, "C": mb, "gap": gap, "ratio": rat, "verdict": v}
        print(f"{name:<12}{ma:>9.3f}{mb:>9.3f}{gap:>+9.3f}{rat:>8.2f}{v:>12}")

    print("\n" + "-" * 100)
    bcv = st.median([x["cv"] for x in by_arm.get("B", [])]) if by_arm.get("B") else float("nan")
    acv = st.median([x["cv"] for x in by_arm.get("A", [])]) if by_arm.get("A") else float("nan")
    ccv = st.median([x["cv"] for x in by_arm.get("C", [])]) if by_arm.get("C") else float("nan")
    ok_band = BAND[0] <= bcv <= BAND[1]
    ok_eff = verdicts["cv"]["ratio"] == verdicts["cv"]["ratio"] and verdicts["cv"]["ratio"] >= 2
    print(f"预注册判定：A {acv:.3f} / B {bcv:.3f} / C {ccv:.3f}；带 [{BAND[0]},{BAND[1]}]")
    print(f"  B 进带：{'是' if ok_band else '否'}    B vs C 比值 ≥2：{'是' if ok_eff else '否'}")
    print(f"  → {'R2 有效：方差块把句长 CV 推进人类带' if (ok_band and ok_eff) else 'R2 未达成（见台账）'}")

    print(f"\n{'stem':<6}{'臂':<3}{'字数':>6}{'句':>4}{'段':>4}{'CV':>7}{'均值':>7}{'≤6%':>6}"
          f"{'≥40%':>7}{'≥60%':>7}{'P90':>5}{'最长':>5}{'D':>7}{'分位':>7}{'引号%':>7}")
    for r in sorted(rows, key=lambda x: (x["arm"], x["stem"])):
        print(f"{r['stem']:<6}{r['arm']:<3}{r['chars']:>6}{r['sent']:>4}{r['para']:>4}"
              f"{r['cv']:>7.3f}{r['mean']:>7.2f}{r['le6']:>6.1f}{r['ge40']:>7.1f}"
              f"{r['ge60']:>7.1f}{r['p90']:>5}{r['max']:>5}{r['D']:>7.3f}{r['pct']:>7.1f}{r['q']:>7.1f}")

    out = {"batch": BATCH, "ready": bool(ready), "samples": rows,
           "arms": {a: {"n": len(g),
                        "cv_median": st.median([x["cv"] for x in g]),
                        "ge60_median": st.median([x["ge60"] for x in g]),
                        "D_median": st.median([x["D"] for x in g])}
                    for a, g in by_arm.items()},
           "effects": verdicts, "band": BAND,
           "verdict": "有效" if (ok_band and ok_eff) else "未达成",
           "missing": missing}
    p = RES / f"{BATCH}_report.json"
    p.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"\n写入 {p}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
