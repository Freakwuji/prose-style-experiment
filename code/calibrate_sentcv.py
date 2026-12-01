# -*- coding: utf-8 -*-
"""句长 CV 的**同语域**基线：解决「作者带到底是 0.615、0.80 还是 0.94」。

背景（两处口径冲突，本轮登记时发现）：
  - `plans/11` §五(二)：全语域窗口句长 CV 中位 **0.939**，无对话带基线 **0.615**（差 0.32）
  - `plans/11` §12.4：同一张表里作者句长 CV 写 **0.80**（标称 900–1200 口径）
  - `plans/12` §4.2④ 把 0.94 标成「900–1200 口径下作者」，与 §12.4 的 0.80 直接矛盾

三个数不可能同时是「作者句长 CV」。本脚本把**语域分层 × 窗口口径**一次算清，
给出「我的样本该对哪一条带」，供 R2 的判据使用（零生成）。

口径声明（必读）：
  - 窗口口径两套：项目口径 700–1300（参照池 1342），审计口径 900–1200
  - 语域分层：对话行占比 = 0 / (0,10%] / 全语域
  - 句长 CV = 句长总体标准差 / 句长均值（`variance_metrics._cv`，pstdev，已声明）
  - 句数 < 15 的窗口剔除（`variance_metrics` 的适用域下限）

用法：python code/calibrate_sentcv.py
产出：results/sentcv_band.json
"""
from __future__ import annotations

import json
import statistics as st
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from metrics import n_chars, paragraphs, sentences          # noqa: E402
import corpus_pools as cp                                    # noqa: E402
from narrative_dims import narr_dims                          # noqa: E402
from split_liucixin import SRC, split_works                   # noqa: E402
from variance_metrics import sentence_cv                      # noqa: E402
from audit_peers import read_any, PEER                        # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
RES = ROOT / "results"
OUT = RES / "sentcv_band.json"

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass


def windows(text: str, lo: int, hi: int, cap: int = 4000):
    out, buf = [], ""
    for p in (x.strip() for x in text.splitlines()):
        if not p:
            continue
        buf = (buf + "\n" + p) if buf else p
        if n_chars(buf) >= lo:
            if n_chars(buf) <= hi:
                out.append(buf)
            buf = ""
            if len(out) >= cap:
                break
    return out


def rows_of(wins):
    rows = []
    for w in wins:
        ss = [s for s in sentences(w) if n_chars(s) > 0]
        if len(ss) < 15:
            continue
        cv = sentence_cv(w)
        if cv != cv:
            continue
        d = narr_dims(w)["dialogue_line_share"]
        rows.append({"cv": cv, "dialogue": d, "n_sent": len(ss), "chars": n_chars(w)})
    return rows


def q(v, k):
    v = sorted(v)
    if not v:
        return float("nan")
    return v[min(len(v) - 1, int(k * len(v)))]


def stat(rows, label):
    if not rows:
        return {"label": label, "n": 0}
    cvs = [r["cv"] for r in rows]
    return {
        "label": label,
        "n": len(rows),
        "median": round(st.median(cvs), 3),
        "mean": round(st.mean(cvs), 3),
        "P10": round(q(cvs, .10), 3),
        "P25": round(q(cvs, .25), 3),
        "P50": round(q(cvs, .50), 3),
        "P75": round(q(cvs, .75), 3),
        "P90": round(q(cvs, .90), 3),
        "sd": round(st.pstdev(cvs), 3) if len(cvs) > 1 else None,
        "sent_median": round(st.median([r["n_sent"] for r in rows]), 1),
    }


def strata(rows):
    return {
        "all": stat(rows, "全语域"),
        "zero": stat([r for r in rows if r["dialogue"] == 0], "对话=0"),
        "lo10": stat([r for r in rows if r["dialogue"] <= 10], "对话≤10%"),
        "hi30": stat([r for r in rows if r["dialogue"] >= 30], "对话≥30%"),
    }


def main() -> int:
    pools = json.loads((RES / "corpus_pools.json").read_text(encoding="utf-8"))
    _, works, _ = split_works(SRC.read_text(encoding="utf-8-sig", errors="replace"))
    by = {w["num"]: w for w in works}

    def lc(nums):
        out = []
        for num in nums:
            body, _ = cp.clean(by[num]["body"], num)
            out.extend(windows(body, 700, 1300))
        return out

    ref = lc(pools["pools"]["reference"]["nums"])
    held = lc(pools.get("hold_out_nums", []))

    hx_files, seen = [], []
    import re as _re

    def grams(s, n=12):
        s = _re.sub(r"[^\u4e00-\u9fff]", "", s)
        return {s[i:i + n] for i in range(len(s) - n + 1)}

    for p in sorted(PEER.glob("*.txt")):
        g = grams(read_any(p))
        if not g:
            continue
        if any(len(g & s) / len(g) > 0.6 or len(g & s) / len(s) > 0.6 for s in seen):
            continue
        hx_files.append(p)
        seen.append(g)
    hx_wins = []
    for p in hx_files:
        hx_wins.extend(windows(read_any(p), 700, 1300))
    hx_wins = list(dict.fromkeys(hx_wins))

    import glob
    web_wins = []
    for p in sorted(glob.glob(str(ROOT / "data/corpora/webnovels/*.txt"))):
        web_wins.extend(windows(read_any(Path(p)), 700, 1300, cap=400))

    samp_wins = []
    for d in sorted((RES).glob("samples_reg*")):
        for p in sorted(d.glob("*.md")):
            samp_wins.append(p.read_text(encoding="utf-8", errors="replace"))

    out = {
        "口径": {
            "窗口": "项目口径 700–1300 字；句数≥15 才计入",
            "句长CV": "pstdev(句长)/mean(句长)，句由 metrics.sentences 切分",
            "语域": "narrative_dims.dialogue_line_share（对话行占比 %）",
        },
        "sources": {},
    }
    table = {}
    for name, wins in (("刘慈欣-参照池", ref), ("刘慈欣-留出", held), ("何夕", hx_wins),
                       ("网文七作者", web_wins), ("我的288份", samp_wins)):
        r = rows_of(wins)
        table[name] = strata(r)
        out["sources"][name] = {"n_windows": len(wins), "n_usable": len(r), **table[name]}

    OUT.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")

    print("=" * 100)
    print("句长 CV 同语域基线（窗口 700–1300，句数≥15）")
    print("=" * 100)
    for band, cn in (("all", "全语域"), ("zero", "对话=0"), ("lo10", "对话≤10%"), ("hi30", "对话≥30%")):
        print(f"\n--- {cn} ---")
        print(f"{'来源':<14}{'n':>6}{'中位':>8}{'均值':>8}{'P10':>8}{'P25':>8}{'P75':>8}{'P90':>8}{'SD':>8}{'句数':>7}")
        for name in table:
            s = table[name][band]
            if not s.get("n"):
                print(f"{name:<14}{0:>6}   —")
                continue
            print(f"{name:<14}{s['n']:>6}{s['median']:>8.3f}{s['mean']:>8.3f}{s['P10']:>8.3f}"
                  f"{s['P25']:>8.3f}{s['P75']:>8.3f}{s['P90']:>8.3f}{(s['sd'] or 0):>8.3f}{s['sent_median']:>7.1f}")

    mine = out["sources"]["我的288份"]
    print("\n" + "=" * 100)
    print("结论（供 R2 判据使用）")
    print("=" * 100)
    for band, cn in (("all", "全语域"), ("zero", "对话=0"), ("lo10", "对话≤10%")):
        m = mine[band]["median"] if mine[band].get("n") else float("nan")
        for name in ("刘慈欣-留出", "何夕", "网文七作者"):
            b = table[name][band]
            if not b.get("n"):
                continue
            print(f"  {cn:<10} 我 {m:.3f} vs {name} 中位 {b['median']:.3f}"
                  f"（P10 {b['P10']:.3f}–P90 {b['P90']:.3f}）→ "
                  f"{'带内' if b['P10'] <= m <= b['P90'] else '带外'}，差 {m - b['median']:+.3f}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
