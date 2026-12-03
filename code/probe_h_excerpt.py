# -*- coding: utf-8 -*-
"""H 带对「短节选」有没有系统偏见？

## 为什么问
`plans/62` §5 的仪器快照里，真人锚点 真人-s4（675 字，对话密集）在 H 带上只过 8/13，
而机器文本 R103 过 13/13。若这不是偶然，那么「H 带在带根数」这个指标在人评长度上根本不可用。

## 怎么答（不用 API，纯统计）
H 带是用**整部作品的 1000 字窗口**建的。人评用的是 **660–690 字的随机节选**。
两者口径不同。本脚本从四位作者的语料里随机抽 200 个 ~670 字节选：

1. 每个节选算 H 带在带根数（13 轴）——得到「典型真人节选」的分布；
2. 同时记录对话占比 quote_pct，看它是不是元凶；
3. 拿这份分布对照：四篇人评锚点（665–1033 字）与实际出现在 h7 的机器文本。

若「典型真人节选」的中位数远低于 13（比如 9–10），而机器文本能到 12–13，
**说明这个指标在短节选上测的不是人味，而是「哪种文本更像整部作品的均匀窗口」**。

用法：python -X utf8 code/probe_h_excerpt.py [--n 200] [--len 670]
输出：results/h_excerpt.json
"""
from __future__ import annotations

import argparse
import json
import random
import statistics as st
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import gate_axes as G      # noqa: E402
import h_band as HB        # noqa: E402
import probe_anad_axis as AX   # noqa: E402
from probe_anad_strict import rate_strict   # noqa: E402

CJK = G.CJK
GATE = json.loads((ROOT / "results" / "gate.json").read_text(encoding="utf-8"))
H_STATS = GATE["bands"]["H"]["stats"]


def corpora():
    """四位作者的语料，拼成一段段长文本。"""
    out = []
    liu = (ROOT / "作品" / "刘慈欣小说全合集-50篇短中长.txt").read_text(
        encoding="utf-8", errors="replace").replace("\r\n", "\n")
    out.append(("刘慈欣", liu))
    for nm, d, loader in (("何夕", AX.HEXI, HB.load_files), ("王晋康", AX.WANG, None),
                          ("韩松", AX.HAN, None)):
        if not d.exists():
            continue
        works = loader(d) if loader else HB.load_sections(d)
        works, _ = HB.dedupe(works)
        out.append((nm, "\n".join(t for _, t in works)))
    return out


def excerpt(text: str, target: int, rnd: random.Random) -> str | None:
    """随机取一段 ~target 汉字的连续文本，尽量落在段落边界上。"""
    need = target * 2                      # 原文按字符算，汉字约占六七成
    if len(text) < need + 200:
        return None
    start = rnd.randrange(0, len(text) - need)
    chunk = text[start:start + need]
    # 向内收：从第一个换行开始，到汉字数够 target 就停
    idx = chunk.find("\n")
    chunk = chunk[idx + 1:] if 0 <= idx < 200 else chunk
    acc, best = 0, ""
    for ch in chunk:
        best += ch
        if "\u4e00" <= ch <= "\u9fff":
            acc += 1
            if acc >= target:
                break
    return best if acc >= target * 0.95 else None


def score(text: str) -> dict | None:
    ax = G.axes(text)
    if not ax:
        return None
    out = [k for k in G.ALL_AXES if not (H_STATS[k]["p10"] <= ax[k] <= H_STATS[k]["p90"])]
    return {"in": len(G.ALL_AXES) - len(out), "out": out,
            "quote_pct": round(ax.get("quote_pct", 0.0), 1),
            "strict": round(rate_strict(text), 2),
            "n_cjk": len(CJK.findall(text))}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--n", type=int, default=200)
    ap.add_argument("--len", type=int, default=670)
    a = ap.parse_args()

    rnd = random.Random(11)
    rows = []
    for name, text in corpora():
        got = 0
        while got < a.n // 4:
            e = excerpt(text, a.len, rnd)
            if not e:
                break
            s = score(e)
            if not s:
                continue
            s["author"] = name
            rows.append(s)
            got += 1
        print("%s：抽到 %d 个节选" % (name, got))

    if not rows:
        print("!! 没抽到节选")
        return 1

    ins = [r["in"] for r in rows]
    print("\n真人短节选（%d 个，目标 %d 汉字）在 H 带上的在带根数：" % (len(rows), a.len))
    print("  中位 %.1f  均值 %.2f  最小 %d  最大 %d" % (
        st.median(ins), st.mean(ins), min(ins), max(ins)))
    for k in range(5, 14):
        n = sum(1 for x in ins if x == k)
        if n:
            print("    %2d/13：%3d 个 (%4.1f%%) %s" % (k, n, 100 * n / len(ins), "█" * int(60 * n / len(ins))))

    print("\n对照：")
    print("  满 13/13 的真人节选：%d/%d（%.1f%%）" % (
        sum(1 for x in ins if x == 13), len(ins), 100 * sum(1 for x in ins if x == 13) / len(ins)))
    hi = [r for r in rows if r["in"] >= 12]
    lo = [r for r in rows if r["in"] <= 10]
    print("  ≥12/13：%d（%.0f%%），其中对话占比中位 %.1f%%" % (
        len(hi), 100 * len(hi) / len(ins), st.median([r["quote_pct"] for r in hi]) if hi else 0))
    print("  ≤10/13：%d（%.0f%%），其中对话占比中位 %.1f%%" % (
        len(lo), 100 * len(lo) / len(ins), st.median([r["quote_pct"] for r in lo]) if lo else 0))

    # 对话占比与在带根数的关系
    xs = [r["quote_pct"] for r in rows]
    ys = [r["in"] for r in rows]
    mx, my = st.mean(xs), st.mean(ys)
    num = sum((x - mx) * (y - my) for x, y in zip(xs, ys))
    den = (sum((x - mx) ** 2 for x in xs) * sum((y - my) ** 2 for y in ys)) ** 0.5
    r = num / den if den else float("nan")
    print("\n对话占比 vs 在带根数：Pearson r = %.3f（负=对话越多越出带）" % r)

    out = {"n": len(rows), "target": a.len, "median_in": st.median(ins), "mean_in": st.mean(ins),
           "full13": sum(1 for x in ins if x == 13), "corr_quote": round(r, 3),
           "rows": rows}
    (ROOT / "results" / "h_excerpt.json").write_text(
        json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print("→ results/h_excerpt.json")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
