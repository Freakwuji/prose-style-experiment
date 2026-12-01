# -*- coding: utf-8 -*-
"""统一量表：把一个臂的全部样本按「人类带」逐项判定（带内 / 带外 / 方向）。

为什么要有这个脚本：此前每轮的指标是 ad-hoc 算的，口径散落在十几个一次性命令里，
段均长这类后来又发现基线用错了（`plans/18` §1.1）。这里把**全部轴**集中到一处，
带一律现场从人类语料算（刘慈欣留出 + 何夕，1000 字窗，P10–P90），不写死。

轴：
  字数、段数、**段均长**、**逗号/句**、句长 CV、引号占比%、D 作者、
  stance_density、emphatic_density、char_ttr（后三根为 Zenodo 24432833 的实现）

用法：
  python code/measure_batch.py r12            # 该批全部样本
  python code/measure_batch.py r12 K          # 只看 K 臂
  python code/measure_batch.py r11            # 也支持 r11 这种无臂名目录
"""
from __future__ import annotations

import json
import re
import statistics as st
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.path.insert(0, str(ROOT / "refs" / "zenodo-24432833" / "core" / "code" / "analysis"))

from ipm_common import FEATURES, feature_vector                     # noqa: E402
from batch import delta                                            # noqa: E402
from calibrate_stratum import build_pools, load_hexie              # noqa: E402
from dlg_share import quote_char_share                             # noqa: E402
from metrics import n_chars, paragraphs, sentences                 # noqa: E402
from run_batch import author_windows                               # noqa: E402
from split_liucixin import SRC, split_works                        # noqa: E402

RES = ROOT / "results"

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass


def fixed(s: str, n: int = 1000) -> str:
    return re.sub(r"\s+", "", str(s))[:n]


def axes(t: str, pool) -> dict[str, float]:
    ps = paragraphs(t)
    lens = [n_chars(p) for p in ps] or [0]
    ss = [s for s in sentences(t) if n_chars(s) > 0] or [""]
    v = feature_vector(fixed(t))
    return {
        "字数": n_chars(t),
        "段数": len(ps),
        "段均长": sum(lens) / len(lens),
        "逗号/句": sum(s.count("，") for s in ss) / len(ss),
        "句长CV": st.pstdev([n_chars(s) for s in ss]) / max(1, st.mean([n_chars(s) for s in ss])),
        "引号%": quote_char_share(t),
        "D": delta(t, pool["vocab"], pool["mu"], pool["sd"]),
        "stance": v[FEATURES.index("stance_density")],
        "emphatic": v[FEATURES.index("emphatic_density")],
        "char_ttr": v[FEATURES.index("char_ttr")],
    }


def human_band() -> tuple[dict, dict]:
    pools = json.loads((RES / "corpus_pools.json").read_text(encoding="utf-8"))
    _, works, _ = split_works(SRC.read_text(encoding="utf-8-sig", errors="replace"))
    by = {w["num"]: w for w in works}
    hum = author_windows(pools.get("hold_out_nums", []), by) + load_hexie()
    pool = build_pools()["Q0"]
    rows = [axes(t, pool) for t in hum]
    keys = list(rows[0])
    band, med = {}, {}
    for k in keys:
        v = np.array([r[k] for r in rows], float)
        band[k] = (float(np.percentile(v, 10)), float(np.percentile(v, 90)))
        med[k] = float(np.median(v))
    return band, med


KEYS = ["字数", "段数", "段均长", "逗号/句", "句长CV", "引号%", "D", "stance", "emphatic", "char_ttr"]


def main() -> int:
    if len(sys.argv) < 2:
        print(__doc__)
        return 2
    batch = sys.argv[1]
    arm = (sys.argv[2].lower() if len(sys.argv) > 2 else None)
    d = RES / f"samples_{batch}"
    files = sorted(d.glob(f"s*{arm}_r*.md" if arm else "*.md")) or sorted(d.glob("*.md"))
    if not files:
        print(f"!! {d} 无样本")
        return 1
    band, med = human_band()
    pool = build_pools()["Q0"]

    print("=" * 108)
    print(f"批 {batch}{'/' + arm.upper() if arm else ''}｜{len(files)} 份｜对照人类带（P10–P90，"
          f"刘慈欣留出 + 何夕，1000 字窗）")
    print("=" * 108)
    print(f"{'文件':<14}" + "".join(f"{k:>10}" for k in KEYS))
    rows = {}
    for f in files:
        r = axes(f.read_text(encoding="utf-8", errors="replace"), pool)
        rows[f.stem] = r
        print(f"{f.stem:<14}" + "".join(f"{r[k]:>10.2f}" for k in KEYS))

    print("\n人类带中位：" + "".join(f"{med[k]:>10.2f}" for k in KEYS))
    print("人类带区间：")
    for k in KEYS:
        lo, hi = band[k]
        print(f"  {k:<8}[{lo:.2f}, {hi:.2f}]")

    print(f"\n{'臂中位':<12}" + "".join(f"{k:>10}" for k in KEYS))
    agg = {k: st.median([r[k] for r in rows.values()]) for k in KEYS}
    print(f"{'中位':<12}" + "".join(f"{agg[k]:>10.2f}" for k in KEYS))

    print("\n带外判定（中位 vs P10–P90）：")
    out = {}
    for k in KEYS:
        lo, hi = band[k]
        tag = "带内"
        if agg[k] < lo:
            tag = f"带外↓ {agg[k] / lo if lo else 0:.2f}× 下限"
        elif agg[k] > hi:
            tag = f"带外↑ {agg[k] / hi if hi else 0:.2f}× 上限"
        out[k] = {"median": round(agg[k], 3), "band": [round(lo, 3), round(hi, 3)], "verdict": tag}
        print(f"  {k:<8}{agg[k]:>9.2f}  {tag}")

    # 组内 σ（同场景多重复）
    scenes = {}
    for stem, r in rows.items():
        sid = stem.split("k_")[0] if "k_" in stem else stem[:2]
        scenes.setdefault(sid, []).append(r)
    multi = {k: v for k, v in scenes.items() if len(v) > 1}
    if multi:
        print(f"\n组内 σ（{len(multi)} 个场景 × {len(next(iter(multi.values())))} 重复；"
              f"注意：思考模式不吃 temperature，这是思维链路径差异，不是采样噪声）：")
        print(f"  {'场景':<6}" + "".join(f"{k:>10}" for k in KEYS[:6]))
        sig = {}
        for sid, rs in sorted(multi.items()):
            s = {k: st.pstdev([r[k] for r in rs]) for k in KEYS[:6]}
            sig[sid] = s
            print(f"  {sid:<6}" + "".join(f"{s[k]:>10.3f}" for k in KEYS[:6]))
        pooled = {k: st.mean([s[k] for s in sig.values()]) for k in KEYS[:6]}
        print(f"  {'合并':<6}" + "".join(f"{pooled[k]:>10.3f}" for k in KEYS[:6]))
        out["_sigma"] = {k: round(v, 4) for k, v in pooled.items()}

    (RES / f"measure_{batch}{('_' + arm) if arm else ''}.json").write_text(
        json.dumps({"rows": rows, "agg": out, "human_median": med},
                   ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"\n写入 {RES / f'measure_{batch}{('_' + arm) if arm else ''}.json'}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
