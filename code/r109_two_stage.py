# -*- coding: utf-8 -*-
"""R109：两段法实证——同场景 6 份盲写，度量筛 + 判者排，看两者是否一致。

stage 1（度量）：Δ 同长百分位、13 轴在带数（`gate_axes` + 作者窗口）。
stage 2（判者）：6 份两两配对，15 对 × 双向 × 2 重复 = 60 读数；框架 L；官方路线。
排名：按 A/A 基线（判者默认答 A），**B 位胜率**才是内容信号 → 用它排判者序。

对比：Spearman(Δ 百分位, B 位胜率)。若接近 0 或负，则「度量筛、判者排」成立。

用法：python code/r109_two_stage.py [tally]
"""
from __future__ import annotations

import json
import sys
import time
from itertools import combinations
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8")

import corpus_pools as cp                                     # noqa: E402
import program_r53 as P                                       # noqa: E402
from batch import delta                                        # noqa: E402
from gate_axes import axes                                     # noqa: E402
from gate_calibration import author_windows                     # noqa: E402
from metrics import n_chars, paragraphs                        # noqa: E402
from pctile import chunks                                      # noqa: E402
from r103_pairwise import cut800                               # noqa: E402
from split_liucixin import SRC, split_works                    # noqa: E402

STORE = ROOT / "results" / "r109_two_stage.json"
KEYCACHE = ROOT / "results" / "r109_metrics.json"
SRC_DIR = ROOT / "blindwork" / "r109"
CAP = 512
FRAME = "L"
REPS = 2


def items() -> dict[str, str]:
    out = {}
    for f in sorted(SRC_DIR.glob("*.md")):
        out[f.stem] = cut800(f.read_text(encoding="utf-8-sig", errors="replace"))
    return out


def metrics() -> dict:
    """Δ 同长百分位 + 13 轴在带数（缓存到 r109_metrics.json）。"""
    if KEYCACHE.exists():
        return json.loads(KEYCACHE.read_text(encoding="utf-8"))
    profile = json.loads((ROOT / "results" / "author_profile.json").read_text(encoding="utf-8"))
    vocab, mu, sd = profile["vocab"], profile["mu"], profile["sd"]
    pools = json.loads((ROOT / "results" / "corpus_pools.json")
                       .read_text(encoding="utf-8"))["pools"]
    _, works, _ = split_works(SRC.read_text(encoding="utf-8-sig", errors="replace"))
    by = {w["num"]: w for w in works}
    T = items()
    n = min(n_chars(t) for t in T.values())
    lo, hi = int(n * 0.95), int(n * 1.10)
    null = []
    for num in pools["heldout"]["nums"]:
        if num not in by:
            continue
        b, _ = cp.clean(by[num]["body"], num)
        null += [float(delta(w, vocab, mu, sd)) for w in chunks(b, lo, hi)]
    null.sort()
    L = author_windows(120)
    keys = list(L[0])

    def q(vals, f):
        v = sorted(vals)
        return v[int(f * (len(v) - 1))]

    out = {}
    for k, t in T.items():
        d = float(delta(t, vocab, mu, sd))
        pct = 100.0 * sum(1 for x in null if x <= d) / len(null)
        a = axes(t) or {}
        band = 0
        for kk in keys:
            if kk in a:
                ys = [w[kk] for w in L]
                if q(ys, .25) <= a[kk] <= q(ys, .75):
                    band += 1
        out[k] = {"汉字": n_chars(t), "Δ": round(d, 3), "百分位": round(pct, 1),
                  "轴在带": band, "轴数": len(keys), "null_n": len(null)}
    KEYCACHE.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    return out


def load() -> dict:
    if STORE.exists():
        try:
            d = json.loads(STORE.read_text(encoding="utf-8"))
            if d.get("tag") == "r109":
                return d
        except Exception:                                      # noqa: BLE001
            pass
    return {"tag": "r109", "data": {}}


def save(d: dict) -> None:
    STORE.write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding="utf-8")


def run() -> int:
    d = load()
    T = items()
    if len(T) < 2:
        print("样本不足：", len(T))
        return 1
    pairs = list(combinations(sorted(T), 2))
    todo = [(a, b, rep, order) for a, b in pairs for rep in range(REPS)
            for order in ("AB", "BA")]
    print(f"样本 {len(T)} 份  配对 {len(pairs)}  读数 {len(todo)}")
    done = 0
    for a, b, rep, order in todo:
        ck = f"{a}__{b}|rep{rep}|{order}"
        if ck in d["data"]:
            continue
        left, right = (T[a], T[b]) if order == "AB" else (T[b], T[a])
        prompt = f"{P.FRAMES[FRAME]}\n\n【A】\n{left}\n\n【B】\n{right}"
        pick = P.letter(P.ask(prompt, cap=CAP))
        if pick not in ("A", "B"):
            print("  [skip]", ck)
            continue
        d["data"][ck] = {"a": a, "b": b, "rep": rep, "order": order, "pick": pick}
        done += 1
        if done % 4 == 0:
            save(d)
            print(f"  …{done}")
        time.sleep(1.2)
    save(d)
    print(f"新增 {done}")
    return 0


def tally() -> int:
    from scipy.stats import spearmanr

    d = load()
    M = metrics()
    rows = list(d["data"].values())
    win = {k: [0, 0] for k in M}          # 总胜
    asB = {k: [0, 0] for k in M}          # B 位胜（内容信号）
    asA = {k: [0, 0] for k in M}
    for r in rows:
        a, b = r["a"], r["b"]
        a_won = (r["pick"] == "A") if r["order"] == "AB" else (r["pick"] == "B")
        item_a = a if r["order"] == "AB" else b      # 这一条里谁在 A 位
        item_b = b if r["order"] == "AB" else a      # 谁在 B 位
        for item, won in ((a, a_won), (b, not a_won)):
            win[item][0] += won
            win[item][1] += 1
        asA[item_a][0] += (r["pick"] == "A")
        asA[item_a][1] += 1
        asB[item_b][0] += (r["pick"] == "B")
        asB[item_b][1] += 1

    print(f"读数 {len(rows)} 条\n")
    print(f"{'样本':6s}{'汉字':>6s}{'Δ百分位':>9s}{'轴在带':>7s}{'总胜率':>8s}{'A位胜率':>9s}{'B位胜率':>9s}")
    for k in sorted(M, key=lambda x: -M[x]["百分位"]):
        w, n = win[k]
        aw, an = asA[k]
        bw, bn = asB[k]
        print(f"{k:6s}{M[k]['汉字']:>6d}{M[k]['百分位']:>8.1f}%"
              f"{M[k]['轴在带']:>4d}/{M[k]['轴数']:<3d}"
              f"{w/n:>8.1%}{aw/an if an else 0:>9.1%}{bw/bn if bn else 0:>9.1%}")

    ks = [k for k in M if asB[k][1] >= 8]
    if len(ks) >= 4:
        by = [asB[k][0] / asB[k][1] for k in ks]
        rho0, p0 = spearmanr([M[k]["Δ"] for k in ks], by)
        print(f"\nSpearman(Δ 原始值, B 位胜率) = {rho0:+.3f}  p={p0:.3f}  (n={len(ks)})")
        rho3, p3 = spearmanr([M[k]["轴在带"] for k in ks], by)
        print(f"Spearman(轴在带数, B 位胜率) = {rho3:+.3f}  p={p3:.3f}")
        rho2, p2 = spearmanr([M[k]["Δ"] for k in ks],
                             [win[k][0] / win[k][1] for k in ks])
        print(f"Spearman(Δ 原始值, 总胜率)   = {rho2:+.3f}  p={p2:.3f}")
        pcts = {M[k]["百分位"] for k in ks}
        print(f"Δ 百分位的取值集合 = {sorted(pcts)}"
              f"{'  → 度量已饱和，无法用百分位排序' if len(pcts) == 1 else ''}")
    return 0


if __name__ == "__main__":
    sys.exit(tally() if len(sys.argv) > 1 and sys.argv[1] == "tally" else run())
