# -*- coding: utf-8 -*-
"""顶针的严格变体：只认「下句以同字开头」，不认「下句前两字里含该字」。

## 为什么
`probe_anad_precision.py` 把命中拆开看，人类池里大量是这样的：

    「…松花江」‖「汉江上三百座水电站…」   末字 江 → 下一分句「汉江」含 江   ← 地域名撞车
    「…新固态材料制造的」‖「有的型号能…」   末字 的 → 下一分句「有的」含 的   ← 虚词缝合

它们不是顶针（下一分句并不**以**该字开头）。当前口径（span=2，位置 0 或 1 都算）把它们也计入，
人类池因此有 0.94/千 的「噪声底」，而 AI 池 4.89/千——分离还在，但含义被稀释了。

严格变体：`b[0] == a[-1]`（两分句、均为汉字）。这才是修辞学上的顶针。

## 输出
1. 三套口径在人类池与 AI 池的分布（P50/P90/P95）；
2. 各臂的读数（R101 / R102 / R103 / 真人 / 新抽的 R105–R107）；
3. 严格变体的 1c 拆半误杀（阈值取固定 1.5 与 2.0 各试一次）；
4. 与宽口径的秩相关（两者是不是同一件事）。

用法：python -X utf8 code/probe_anad_strict.py [--json results/anad_strict.json]
"""
from __future__ import annotations

import argparse
import json
import statistics as st
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import gate_axes as G            # noqa: E402
import repetition_probe as R     # noqa: E402
from probe_defects import rate_of_text   # noqa: E402

CJK = G.CJK


def hits_strict(text: str) -> int:
    """严格顶针：下一分句**以**上一分句末字开头。"""
    h = 0
    for s in R.sentences(text):
        cs = R.clauses(s)
        for a, b in zip(cs, cs[1:]):
            if not a or not b:
                continue
            last, first = a[-1], b[0]
            if "\u4e00" <= last <= "\u9fff" and last == first:
                h += 1
    return h


def rate_strict(text: str) -> float:
    n = max(len(CJK.findall(text)), 1)
    return hits_strict(text) * 1000.0 / n


def window_texts(text: str, n_want: int):
    win = G.WIN
    step = max(win, (len(text) - win) // max(n_want * 2, 1))
    out, i = [], 0
    while len(out) < n_want and i < len(text) - win:
        chunk = text[i:i + win]
        i += step
        if len(CJK.findall(chunk)) < 600 or chunk.count("\n") < 3:
            continue
        out.append(chunk)
    return out


def pct(vals, q):
    v = sorted(vals)
    if not v:
        return float("nan")
    k = (len(v) - 1) * q
    lo, hi = int(k), min(int(k) + 1, len(v) - 1)
    return v[lo] + (v[hi] - v[lo]) * (k - lo)


ARMS = [
    ("R101-s1", "results/samples_r97/s1n12.md"),
    ("R101-s2", "results/samples_r97/s2n12.md"),
    ("R102-s1", "results/samples_r102/s1n13.md"),
    ("R102-s2", "results/samples_r102/s2n13.md"),
    ("R103-s1b", "results/samples_r103/s1n14b.md"),
    ("R105-1404", "results/samples_r105/s1_r1404.md"),
    ("R105-1406", "results/samples_r105/s2_r1406.md"),
    ("R106-1603", "results/samples_r106/s1_r1603.md"),
    ("R106-1604", "results/samples_r106/s1_r1604.md"),
    ("R107-1701", "results/samples_r107/s1_r1701.md"),
    ("真人-s1", "evals/blind/r6/src/s1.txt"),
    ("真人-s2", "evals/blind/r6/src/s2.txt"),
    ("真人-s3", "evals/blind/r6/src/s3.txt"),
    ("真人-s4", "evals/blind/r6/src/s4.txt"),
]


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--json", default="results/anad_strict.json")
    ap.add_argument("--pools", action="store_true", help="额外跑何夕/王晋康/韩松池的严格分布")
    ap.add_argument("--impact", action="store_true", help="额外跑 834 份历史样本的严格命中率")
    a = ap.parse_args()

    LIU = ROOT / "作品" / "刘慈欣小说全合集-50篇短中长.txt"
    human_wins = window_texts(LIU.read_text(encoding="utf-8", errors="replace").replace("\r\n", "\n"), 200)
    hw = [rate_strict(w) for w in human_wins]
    hw_wide = [rate_of_text(w) for w in human_wins]

    print("人类池（刘慈欣 %d 窗口）" % len(hw))
    print("%-10s %8s %8s %8s" % ("口径", "P50", "P90", "P95"))
    print("%-10s %8.2f %8.2f %8.2f" % ("宽(span2)", pct(hw_wide, .5), pct(hw_wide, .9), pct(hw_wide, .95)))
    print("%-10s %8.2f %8.2f %8.2f" % ("严格(首位)", pct(hw, .5), pct(hw, .9), pct(hw, .95)))

    print("\n各臂读数：")
    print("%-10s %8s %8s %6s" % ("样本", "宽口径", "严格", "汉字"))
    rows = []
    for name, rel in ARMS:
        f = ROOT / rel
        if not f.exists():
            print("%-10s （缺文件）" % name)
            continue
        t = f.read_text(encoding="utf-8", errors="replace")
        w, s = rate_of_text(t), rate_strict(t)
        rows.append({"name": name, "wide": round(w, 2), "strict": round(s, 2),
                     "n_cjk": len(CJK.findall(t))})
        print("%-10s %8.2f %8.2f %6d" % (name, w, s, rows[-1]["n_cjk"]))

    # 1c 拆半：严格口径在固定阈值上的误杀
    print("\n1c 拆半（严格口径，人类池随机对半，用半 A 定阈值、看半 B 误杀）：")
    import random
    rnd = random.Random(7)
    v = hw[:]
    rnd.shuffle(v)
    A, B = v[:len(v) // 2], v[len(v) // 2:]
    for thr in (1.5, 2.0, 3.0):
        rej = sum(1 for x in B if x > thr) / len(B)
        print("  阈值 %.1f → 半 B 误杀 %.1f%%（半 A 的 P95 = %.2f）" % (thr, 100 * rej, pct(A, .95)))

    # 两口径是不是同一件事
    if rows:
        xs = [r["wide"] for r in rows]
        ys = [r["strict"] for r in rows]
        mx, my = st.mean(xs), st.mean(ys)
        num = sum((x - mx) * (y - my) for x, y in zip(xs, ys))
        den = (sum((x - mx) ** 2 for x in xs) * sum((y - my) ** 2 for y in ys)) ** 0.5
        r = num / den if den else float("nan")
        print("\n两口径在 %d 个臂上的 Pearson r = %.3f" % (len(xs), r))

    out = {"human_pool": {"n": len(hw), "wide": {"p50": pct(hw_wide, .5), "p95": pct(hw_wide, .95)},
                          "strict": {"p50": pct(hw, .5), "p90": pct(hw, .9), "p95": pct(hw, .95)}},
           "arms": rows}

    # ① 另外三位作家的池（严格口径在一人一池上的稳定性）
    if a.pools:
        import probe_anad_axis as AX
        import h_band as HB
        print("\n各作家池（严格口径，各取 120 窗口）：")
        print("%-8s %6s %8s %8s %8s %8s" % ("池", "窗口", "P50", "P90", "P95", ">3.0"))
        pools = {}
        for nm, d, loader in (("刘慈欣", None, None), ("何夕", AX.HEXI, HB.load_files),
                              ("王晋康", AX.WANG, HB.load_sections), ("韩松", AX.HAN, HB.load_sections)):
            if d is None:
                vals = hw[:120]
            else:
                works = loader(d) if nm == "何夕" else HB.load_sections(d)
                works, _ = HB.dedupe(works)
                txt = "\n".join(t for _, t in works)
                vals = [rate_strict(w) for w in window_texts(txt, 120)]
            if not vals:
                print("%-8s （空）" % nm)
                continue
            pools[nm] = {"n": len(vals), "p50": round(pct(vals, .5), 2),
                         "p90": round(pct(vals, .9), 2), "p95": round(pct(vals, .95), 2),
                         "over3": sum(1 for x in vals if x > 3.0)}
            print("%-8s %6d %8.2f %8.2f %8.2f %8d" % (
                nm, len(vals), pct(vals, .5), pct(vals, .9), pct(vals, .95),
                pools[nm]["over3"]))
        out["pools"] = pools

    # ② 834 份历史样本：严格口径在 3.0 上的命中率
    if a.impact:
        vals, names = [], []
        for f in sorted(ROOT.glob("results/samples_*/*.md")):
            t = f.read_text(encoding="utf-8", errors="replace")
            if len(CJK.findall(t)) < 300:
                continue
            vals.append(rate_strict(t))
            names.append(f.name)
        over = sum(1 for x in vals if x > 3.0)
        print("\n历史样本（%d 份，≥300 汉字）：严格口径 >3.0 命中 %d 份（%.1f%%）" % (
            len(vals), over, 100.0 * over / max(len(vals), 1)))
        out["impact"] = {"n": len(vals), "over3": over,
                         "rate": round(100.0 * over / max(len(vals), 1), 2)}

    (ROOT / a.json).write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print("→ %s" % a.json)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
