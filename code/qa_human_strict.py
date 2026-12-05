"""人类侧的三档成品率：**同一批网文语料**（`plans/278` 用的 5 部中文网文）、
同一套闸门（`plans/293` 三档），算出人类自己在严格判据下是多少。

零调用（纯本地读文本 + 现有指标引擎）。

三档（与机器侧完全一致）：
    ① 长度门：600 ≤ 汉字数 ≤ 900
    ② 干净稿：① ∧ `C3 == 0`（词语顶针率为 0）
    ③ 严格：② ∧ `39.1 ≤ O3c ≤ 78.3`（人类锚 55.9 的 0.7–1.4 倍）

窗口构造与 `plans/278` 一致：按自然段累加，每满 ≥700 汉字切一个窗口，不跨文件。
另外给一个"变长窗口"模式（`--varlen`），让长度门本身有分辨力（否则人工窗口恒在 600–900 内，①恒等于 100%）。

用法：
    python -X utf8 code/qa_human_strict.py --limit 1500
    python -X utf8 code/qa_human_strict.py --varlen --limit 1500
"""

from __future__ import annotations

import argparse
import glob
import os
import random
import statistics as st
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import cohesion as CO  # noqa: E402
import cue_detect as C  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BOOKS = os.path.join(ROOT, "data", "corpora", "webnovels")

O3C_LO, O3C_HI = 39.1, 78.3
LEN_LO, LEN_HI = 600, 900


def hz(s: str) -> int:
    return sum(1 for c in s if "\u4e00" <= c <= "\u9fff")


def windows_fixed(text: str, target: int = 700):
    """按自然段累加到 ≥ target 切窗（plans/278 口径）。"""
    buf: list[str] = []
    n = 0
    for para in CO.split_paras(text) if hasattr(CO, "split_paras") else text.split("\n"):
        p = para.strip()
        if not p:
            continue
        buf.append(p)
        n += hz(p)
        if n >= target:
            yield "\n".join(buf)
            buf, n = [], 0


def windows_varlen(text: str, lo: int, hi: int, seed: int, rnd: random.Random):
    """随机长度窗口：让长度门有分辨力（模拟"切到 400–1400 字"的真实情形）。"""
    paras = [p.strip() for p in (CO.split_paras(text) if hasattr(CO, "split_paras") else text.split("\n")) if p.strip()]
    i = 0
    while i < len(paras):
        want = rnd.randint(lo, hi)
        buf, n = [], 0
        while i < len(paras) and n < want:
            buf.append(paras[i])
            n += hz(paras[i])
            i += 1
        if n:
            yield "\n".join(buf)


def measure(text: str) -> dict | None:
    L = hz(text)
    if L < 200:
        return None
    c3 = C.score(text)["C3"]["rate"]
    o3c = CO.char_overlap(text)["O3c"]
    return {"len": L, "C3": c3, "O3c": o3c}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int, default=1500, help="总窗口数上限")
    ap.add_argument("--varlen", action="store_true", help="用 400–1400 随机长度窗口")
    ap.add_argument("--seed", type=int, default=20261206)
    ap.add_argument("--json", default="", help="把逐窗读数写成 JSON（供带扫描复用）")
    ap.add_argument("--bands", action="store_true", help="扫描 O3c 带下界 0.60–0.80H")
    a = ap.parse_args()

    files = sorted(glob.glob(os.path.join(BOOKS, "*.txt")))
    if not files:
        raise SystemExit("!! 找不到网文语料：%s" % BOOKS)
    rnd = random.Random(a.seed)
    rows: list[dict] = []
    per_book = max(1, a.limit // len(files))
    for f in files:
        text = open(f, encoding="utf-8", errors="ignore").read()
        gen = (
            windows_varlen(text, 400, 1400, a.seed, rnd)
            if a.varlen
            else windows_fixed(text, 700)
        )
        got = 0
        for w in gen:
            m = measure(w)
            if not m:
                continue
            rows.append(m)
            got += 1
            if got >= per_book or len(rows) >= a.limit:
                break
        print("[%s] 取 %d 窗" % (os.path.basename(f), got))

    n = len(rows)
    gate = [r for r in rows if LEN_LO <= r["len"] <= LEN_HI]
    clean = [r for r in gate if r["C3"] == 0]
    strict = [r for r in clean if O3C_LO <= r["O3c"] <= O3C_HI]
    o3c = [r["O3c"] for r in rows]
    print()
    print("人类集（网文 %d 部，%s 窗口）n = %d" % (len(files), "变长 400–1400" if a.varlen else "~700 定长", n))
    print("  汉字数   中位 %.0f  [Q1 %.0f, Q3 %.0f]" % (
        st.median([r["len"] for r in rows]),
        st.quantiles([r["len"] for r in rows], n=4)[0],
        st.quantiles([r["len"] for r in rows], n=4)[2]))
    print("  ① 长度门(600–900)      %5.1f%%  (%d/%d)" % (100 * len(gate) / n, len(gate), n))
    print("  ② 干净稿(∧C3==0)       %5.1f%%  (%d/%d)" % (100 * len(clean) / n, len(clean), n))
    print("  ③ 严格(∧O3c∈[39.1,78.3]) %5.1f%%  (%d/%d)" % (100 * len(strict) / n, len(strict), n))
    print("  O3c      均值 %.1f  中位 %.1f  带内比例 %5.1f%%" % (
        st.mean(o3c), st.median(o3c), 100 * sum(1 for v in o3c if O3C_LO <= v <= O3C_HI) / n))
    if gate:
        og = [r["O3c"] for r in gate]
        print("  仅看长度门内：O3c 均值 %.1f，带内 %.1f%%" % (
            st.mean(og), 100 * sum(1 for v in og if O3C_LO <= v <= O3C_HI) / len(og)))
        print("  **人类严格率（条件于长度门）= %.1f%%**" % (100 * len(strict) / len(gate)))

    if a.bands:
        print()
        print("O3c 带下界扫描（上界恒 1.4H=78.3；人类锚 H=55.9）：")
        print("  %-10s %-10s %-16s %-16s" % ("下界", "绝对值", "人类严格率", "人类带内率"))
        for f in (0.60, 0.65, 0.70, 0.75, 0.80):
            lo = f * 55.9
            s2 = [r for r in clean if lo <= r["O3c"] <= O3C_HI]
            inb = [r for r in rows if lo <= r["O3c"] <= O3C_HI]
            print("  %-10s %-10.1f %-16s %-16s" % (
                "%.2fH" % f, lo,
                "%.1f%%" % (100 * len(s2) / len(gate)),
                "%.1f%%" % (100 * len(inb) / n)))

    if a.json:
        import json as _json
        path = a.json if os.path.isabs(a.json) else os.path.join(ROOT, a.json)
        _json.dump({"n": n, "varlen": bool(a.varlen), "seed": a.seed, "rows": rows},
                   open(path, "w", encoding="utf-8"), ensure_ascii=False)
        print("\n→ %s" % path)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
