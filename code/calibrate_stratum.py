# -*- coding: utf-8 -*-
"""分语域的 Delta 分位标尺：为 R1（对话占比干预）准备判据。

问题：全套分位表（`plans/11` §12.2 的 P10/P25/P50/P75/P90）都建立在**无对话作者窗口**上。
R1 一旦把样本的对话占比推到 10–40%，这些样本就不再属于那个池——**拿无对话池的标尺去量有对白的
样本，正是 §0.1 那类语域错配**。本脚本按语域分层重算标尺。

两层「同语域」都要做对：
  1. **参照池同语域**：mu/sd 用该语域自己的作者窗口算（不是全局池）；
  2. **标尺同语域**：分位表用该语域的作者留出窗口算。

分层（按 dialogue_line_share）：
  Q0  对话 <5%      （对应现有 262 窗口池）
  D1  10% ≤ 对话 <40%
  （5–10% 是缓冲带，不立标尺；落进来的样本按最近层归属并标注）

只读，零生成。用法：python code/calibrate_stratum.py → results/stratum_pct.json
"""
from __future__ import annotations

import glob
import json
import statistics as st
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from batch import delta, delta_profile, mfw_profile          # noqa: E402
from metrics import n_chars                                   # noqa: E402
from narrative_dims import narr_dims                          # noqa: E402
from run_batch import author_windows                          # noqa: E402
from split_liucixin import SRC, split_works                    # noqa: E402
import corpus_pools as cp                                     # noqa: E402
from audit_peers import read_any, PEER, windows_of             # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
RES = ROOT / "results"
OUT = RES / "stratum_pct.json"

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass


def dlg(t: str) -> float:
    return narr_dims(t)["dialogue_line_share"]


def pct_scale(xs):
    xs = sorted(xs)
    if not xs:
        return None
    q = lambda k: xs[min(len(xs) - 1, int(k * len(xs)))]
    return {"n": len(xs), "P10": round(q(.10), 3), "P25": round(q(.25), 3),
            "P50": round(q(.50), 3), "P75": round(q(.75), 3), "P90": round(q(.90), 3),
            "min": round(xs[0], 3), "max": round(xs[-1], 3)}


def pct_of(x: float, xs) -> float:
    """x 在 xs 分布里的分位（0–100）。"""
    xs = sorted(xs)
    lo = sum(1 for v in xs if v < x)
    eq = sum(1 for v in xs if v == x)
    return round((lo + 0.5 * eq) / len(xs) * 100, 1) if xs else float("nan")


def stratum(t: str) -> str:
    d = dlg(t)
    if d < 5:
        return "Q0"
    if d >= 10:
        return "D1"
    return "BUF"


def load_hexie():
    """何夕窗口（同体裁同行），按 12-gram 去重。"""
    hx_files, seen = [], []

    def grams(s, n=12):
        import re
        s = re.sub(r"[^\u4e00-\u9fff]", "", s)
        return {s[i:i + n] for i in range(len(s) - n + 1)}

    for p in sorted(PEER.glob("*.txt")):
        idx = grams(read_any(p))
        if not idx:
            continue
        if any((len(idx & s) / len(idx) > 0.6 or len(idx & s) / len(s) > 0.6) for s in seen):
            continue
        hx_files.append(p)
        seen.append(idx)
    out = []
    for p in hx_files:
        out.extend(windows_of(read_any(p)))
    return list(dict.fromkeys(out))


def build_pools():
    """建两层语域池（Q0 / D1），返回 {层: {vocab, mu, sd, scale, n_ref, n_held}}。

    供 calibrate_stratum.main() 与本目录其他脚本（如 analyze_r1）共用，
    保证「被评对象与标尺同一参照池」。
    """
    pools = json.loads((RES / "corpus_pools.json").read_text(encoding="utf-8"))
    _, works, _ = split_works(SRC.read_text(encoding="utf-8-sig", errors="replace"))
    by = {w["num"]: w for w in works}
    ref = author_windows(pools["pools"]["reference"]["nums"], by)
    held = author_windows(pools.get("hold_out_nums", []), by)
    hx = load_hexie()

    out = {}
    for st_name, lo, hi in (("Q0", 0.0, 5.0), ("D1", 10.0, 40.0)):
        sel = lambda ws: [w for w in ws if lo <= dlg(w) < hi]
        r_s, h_s = sel(ref), sel(held)
        vocab = mfw_profile(r_s, 60)
        mu, sd = delta_profile(r_s, vocab)
        d_held = sorted(delta(w, vocab, mu, sd) for w in h_s)
        out[st_name] = {"lo": lo, "hi": hi, "vocab": vocab, "mu": mu, "sd": sd,
                        "scale": d_held, "n_ref": len(r_s), "n_held": len(h_s),
                        "d_hexie": [delta(w, vocab, mu, sd) for w in sel(hx)]}
    return out


def main() -> int:
    pools = json.loads((RES / "corpus_pools.json").read_text(encoding="utf-8"))
    _, works, _ = split_works(SRC.read_text(encoding="utf-8-sig", errors="replace"))
    by = {w["num"]: w for w in works}
    ref = author_windows(pools["pools"]["reference"]["nums"], by)
    held = author_windows(pools.get("hold_out_nums", []), by)
    hx = load_hexie()

    samp = []
    for d in sorted(RES.glob("samples_reg*")):
        for p in sorted(d.glob("*.md")):
            samp.append((d.name, p.stem, p.read_text(encoding="utf-8", errors="replace")))

    out = {"口径": {"窗口": "刘慈欣 700–1300；何夕 900–1200", "句": "metrics.sentences",
                    "语域": "narrative_dims.dialogue_line_share",
                    "Delta": "60 虚词字符，本语域自己的 mu/sd"},
           "strata": {}}

    for st_name, lo, hi in (("Q0", 0.0, 5.0), ("D1", 10.0, 40.0)):
        sel = lambda ws: [w for w in ws if lo <= dlg(w) < hi]
        r_s, h_s = sel(ref), sel(held)
        vocab = mfw_profile(r_s, 60)
        mu, sd = delta_profile(r_s, vocab)
        d_held = [delta(w, vocab, mu, sd) for w in h_s]
        d_hx = [delta(w, vocab, mu, sd) for w in sel(hx)]
        d_samp = [(b, s, delta(t, vocab, mu, sd), dlg(t)) for b, s, t in samp
                  if lo <= dlg(t) < hi]
        scale = pct_scale(d_held)
        out["strata"][st_name] = {
            "dialogue_range": [lo, hi],
            "n_ref": len(r_s), "n_held": len(h_s), "n_hexie": len(d_hx), "n_mine": len(d_samp),
            "scale_author_held": scale,
            "author_held_median": round(st.median(d_held), 3) if d_held else None,
            "hexie_median": round(st.median(d_hx), 3) if d_hx else None,
            "mine_median": round(st.median([x[2] for x in d_samp]), 3) if d_samp else None,
            "hexie_pct": pct_of(st.median(d_hx), d_held) if d_hx else None,
            "mine_pct": pct_of(st.median([x[2] for x in d_samp]), d_held) if d_samp else None,
        }
        # 逐样本分位（R1 直接要用）
        out["strata"][st_name]["mine_samples"] = [
            {"batch": b, "stem": s, "D": round(v, 3), "dlg": round(g, 1),
             "pct": pct_of(v, d_held)} for b, s, v, g in d_samp]

    OUT.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")

    print("=" * 92)
    print("分语域 Delta 标尺（本语域 mu/sd + 本语域留出窗口分位）")
    print("=" * 92)
    print(f"{'层':<4}{'对话档':<12}{'参照':>6}{'留出':>6}{'P10':>7}{'P25':>7}{'P50':>7}"
          f"{'P75':>7}{'P90':>7}{'何夕':>7}{'何夕分位':>9}{'我':>7}{'我分位':>8}")
    for k in ("Q0", "D1"):
        s = out["strata"][k]
        sc = s["scale_author_held"] or {}
        f1 = lambda v: "   —  " if v is None else f"{v:7.3f}"
        print(f"{k:<4}{str(s['dialogue_range']):<12}{s['n_ref']:>6}{s['n_held']:>6}"
              f"{sc.get('P10', 0):>7.3f}{sc.get('P25', 0):>7.3f}{sc.get('P50', 0):>7.3f}"
              f"{sc.get('P75', 0):>7.3f}{sc.get('P90', 0):>7.3f}"
              f"{f1(s['hexie_median'])}{str(s['hexie_pct']):>9}{f1(s['mine_median'])}{str(s['mine_pct']):>8}")

    d1 = out["strata"]["D1"]
    if d1["mine_samples"]:
        print(f"\n已有样本落在 D1 层的 {len(d1['mine_samples'])} 份（对话 10–40%）：")
        for x in sorted(d1["mine_samples"], key=lambda z: z["D"]):
            print(f"  {x['batch']:<16}{x['stem']:<8} D {x['D']:.3f} 对话 {x['dlg']:>5.1f}% 分位 {x['pct']}")
    print(f"\n写入 {OUT}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
