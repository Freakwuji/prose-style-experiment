# -*- coding: utf-8 -*-
"""句长分布画像：给 R2 的方差块提供**人类实测**配比，而不是拍脑袋的四短五长。

输出：results/sentlen_profile.json + 屏幕表
口径：句切分 metrics.sentences（`(?<=[。！？…])`），句长 = 非空白字符数（含标点）；
      窗口 700–1300 字、句数 ≥15。
"""
from __future__ import annotations

import json
import statistics as st
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from metrics import n_chars, sentences                      # noqa: E402
from narrative_dims import narr_dims                        # noqa: E402
from run_batch import author_windows                        # noqa: E402
from split_liucixin import SRC, split_works                 # noqa: E402
from calibrate_stratum import load_hexie                    # noqa: E402
from variance_metrics import sentence_cv                    # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
RES = ROOT / "results"

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass


def lens(t: str) -> list[int]:
    return [n_chars(s) for s in sentences(t) if n_chars(s) > 0]


def q(xs, k):
    xs = sorted(xs)
    return xs[min(len(xs) - 1, int(k * len(xs)))]


def profile(name: str, texts: list[str]) -> dict:
    per = [lens(t) for t in texts]
    per = [x for x in per if len(x) >= 15]
    flat = [v for x in per for v in x]
    cvs = [sentence_cv(t) for t in texts]
    cvs = [c for c in cvs if c == c]
    n = len(flat)
    d = {
        "n_windows": len(per), "n_sent": n,
        "mean": round(st.mean(flat), 2), "sd": round(st.pstdev(flat), 2),
        "cv_pooled": round(st.pstdev(flat) / st.mean(flat), 3),
        "cv_window_median": round(st.median(cvs), 3) if cvs else None,
        "sent_per_window_median": round(st.median([len(x) for x in per]), 1) if per else None,
        "P10": q(flat, .10), "P25": q(flat, .25), "P50": q(flat, .50),
        "P75": q(flat, .75), "P90": q(flat, .90), "P95": q(flat, .95), "max": max(flat),
        "share_le6": round(100 * sum(1 for v in flat if v <= 6) / n, 1),
        "share_le9": round(100 * sum(1 for v in flat if v <= 9) / n, 1),
        "share_ge40": round(100 * sum(1 for v in flat if v >= 40) / n, 1),
        "share_ge50": round(100 * sum(1 for v in flat if v >= 50) / n, 1),
        "share_ge60": round(100 * sum(1 for v in flat if v >= 60) / n, 1),
    }
    print(f"\n{name}（{d['n_windows']} 窗 / {n} 句，每窗句数中位 {d['sent_per_window_median']}）")
    print(f"  句长 均值 {d['mean']}  SD {d['sd']}  CV(池化) {d['cv_pooled']}  CV(窗中位) {d['cv_window_median']}")
    print(f"  分位 P10 {d['P10']} / P25 {d['P25']} / P50 {d['P50']} / P75 {d['P75']} / P90 {d['P90']} / P95 {d['P95']}")
    print(f"  ≤6 字 {d['share_le6']}%   ≤9 字 {d['share_le9']}%   ≥40 字 {d['share_ge40']}%   "
          f"≥50 字 {d['share_ge50']}%   ≥60 字 {d['share_ge60']}%")
    return d


def main() -> int:
    pools = json.loads((RES / "corpus_pools.json").read_text(encoding="utf-8"))
    _, works, _ = split_works(SRC.read_text(encoding="utf-8-sig", errors="replace"))
    by = {w["num"]: w for w in works}
    ref = author_windows(pools["pools"]["reference"]["nums"], by)
    held = author_windows(pools.get("hold_out_nums", []), by)
    hx = load_hexie()
    quiet = lambda ws: [w for w in ws if narr_dims(w)["dialogue_line_share"] < 5]

    out = {}
    out["作者Q0_参考"] = profile("刘慈欣 无对白（参考池）", quiet(ref))
    out["作者Q0_留出"] = profile("刘慈欣 无对白（留出）", quiet(held))
    out["何夕Q0"] = profile("何夕 无对白", quiet(hx))

    mine = []
    for d in sorted(RES.glob("samples_reg*")):
        for p in sorted(d.glob("*.md")):
            if narr_dims(p.read_text(encoding="utf-8", errors="replace"))["dialogue_line_share"] < 5:
                mine.append(p.read_text(encoding="utf-8", errors="replace"))
    out["我的无对白8" if False else "我的_Q0"] = profile("我的（段级无对白）", mine)

    r2 = []
    for b in ("samples_r1b",):
        for p in sorted((RES / b).glob("*.md")):
            if p.name.startswith("_"):
                continue
            r2.append(p.read_text(encoding="utf-8", errors="replace"))
    if r2:
        out["R1底座"] = profile("R1 底座三臂（18 份）", r2)

    (RES / "sentlen_profile.json").write_text(
        json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"\n写入 {RES / 'sentlen_profile.json'}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
