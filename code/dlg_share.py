# -*- coding: utf-8 -*-
"""对白占比的两个口径（R1 的核心量）。

口径 A（旧，`narrative_dims.dialogue_line_share`）：含对白的**自然段**占比。
    缺陷（2026-12-01 实测）：分母是段数，而段数模型说了不算——
    同一提示词下实测 5 / 30 / 30 段。段数放大 5 倍，2 段对白从 20% 稀释成 6.7%。
    只要排版一变，同一段「有多少人在说话」就被读成两个数。

口径 B（新，本模块）：**引号内汉字数 / 全文汉字数**。
    与段落、行、标点样式全都无关，只看「人物到底说了多少字」。

两个都报；R1 的主判据用 B，A 作为旁证。
"""
from __future__ import annotations

import re

HAN = re.compile(r"[\u4e00-\u9fff]")

# 成对引号：弯引号/直角/双直角/半角。左右不同字，逐个配对；配对失败的不计。
PAIRS = [("“", "”"), ("「", "」"), ("『", "』")]
ASCII_Q = re.compile(r'"([^"]{0,400})"')
SPAN = re.compile("|".join(
    re.escape(a) + r"([^" + re.escape(b) + r"]{0,400})" + re.escape(b) for a, b in PAIRS))


def han(s: str) -> int:
    return len(HAN.findall(s))


def quote_chars(text: str) -> int:
    """引号内的汉字数（三种成对引号 + 半角双引号）。"""
    n = 0
    for m in SPAN.finditer(text):
        g = next((x for x in m.groups() if x is not None), "")
        n += han(g)
    n += sum(han(m.group(1)) for m in ASCII_Q.finditer(text))
    return n


def quote_char_share(text: str) -> float:
    """口径 B：引号内汉字占全文汉字的比例（%）。"""
    h = han(text)
    return round(100.0 * quote_chars(text) / h, 2) if h else 0.0


if __name__ == "__main__":
    import statistics as st
    import sys
    from pathlib import Path

    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import json
    from narrative_dims import narr_dims
    from run_batch import author_windows
    from split_liucixin import SRC, split_works
    from calibrate_stratum import load_hexie

    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass

    ROOT = Path(__file__).resolve().parent.parent
    pools = json.loads((ROOT / "results/corpus_pools.json").read_text(encoding="utf-8"))
    _, works, _ = split_works(SRC.read_text(encoding="utf-8-sig", errors="replace"))
    by = {w["num"]: w for w in works}
    ref = author_windows(pools["pools"]["reference"]["nums"], by)
    held = author_windows(pools.get("hold_out_nums", []), by)
    hx = load_hexie()

    web = []
    for p in sorted((ROOT / "data/corpora/webnovels").glob("*.txt")):
        t = p.read_text(encoding="utf-8", errors="replace")
        paras = [x.strip() for x in t.splitlines() if x.strip()]
        buf, k = "", 0
        for x in paras[:: max(1, len(paras) // 135)]:
            buf = (buf + "\n" + x) if buf else x
            if len(buf) >= 700:
                if len(buf) <= 1300:
                    web.append(buf)
                buf, k = "", k + 1
                if k >= 45:
                    break

    def row(name, ws):
        a = [quote_char_share(w) for w in ws]
        b = [narr_dims(w)["dialogue_line_share"] for w in ws]
        if not a:
            print(f"{name:<22}{0:>5}      —        —")
            return
        print(f"{name:<22}{len(a):>5}{st.median(a):>9.2f}{st.median(b):>10.2f}"
              f"{sum(1 for x in a if x > 0) / len(a) * 100:>10.1f}")

    print(f"{'语料':<20}{'n':>5}{'引号字数占比%':>14}{'对白段占比%':>13}{'有对白比例%':>12}")
    print("-" * 66)
    row("作者-全部", ref)
    row("作者-留出", held)
    row("作者-Q0(无对白)", [w for w in ref if narr_dims(w)["dialogue_line_share"] < 5])
    row("作者-D1(10-40%)", [w for w in ref if 10 <= narr_dims(w)["dialogue_line_share"] < 40])
    row("何夕", hx)
    row("网文", web)

    mine = []
    for d in sorted((ROOT / "results").glob("samples_reg*")):
        for p in sorted(d.glob("*.md")):
            mine.append(p.read_text(encoding="utf-8", errors="replace"))
    row("我的 288 份", mine)

    print("\n两口径的秩相关（我的样本）：", end="")
    xs = [quote_char_share(t) for t in mine]
    ys = [narr_dims(t)["dialogue_line_share"] for t in mine]
    n = len(xs)
    rx = {v: i for i, v in enumerate(sorted(set(xs)))}
    ry = {v: i for i, v in enumerate(sorted(set(ys)))}
    ax = [rx[v] for v in xs]
    ay = [ry[v] for v in ys]
    mx, my = sum(ax) / n, sum(ay) / n
    num = sum((ax[i] - mx) * (ay[i] - my) for i in range(n))
    den = (sum((v - mx) ** 2 for v in ax) * sum((v - my) ** 2 for v in ay)) ** 0.5
    print(f"rho = {num / den:.3f}")
