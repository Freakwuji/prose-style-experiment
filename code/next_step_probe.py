# -*- coding: utf-8 -*-
"""下一轮实验的前置测量（零生成）。

想知道三件事，全部只用现有文本算：

一、阿拉伯数字口径
   模型写数量一律用中文数字（「十九公里」），作者写「19公里」。
   先量化这条差距：阿拉伯数字 token 密度 vs 中文数字+单位 的密度。
   若差距很大，它就是一条**表面约定**类的轴 —— 这类轴历史上服从度最高
   （第 10 轮「不打比方」三篇全为 0）。

二、长句在段内的位置
   前两次「位置指令」都成功（数字 4%→94%，明喻单调）。若句长也要用位置指令，
   必须先确认作者的长句真的集中在某个位置。若长句在段内均匀分布，
   那么「长句放段末」这条指令就是错的，不该写。
   做法：每段取最长句，算它的相对位置 idx/(n-1)，作者均值若显著 >0.5 才成立。

三、句长的相邻相关
   若作者相邻句长正相关（长句后面还是长句），说明句长也成簇，
   位置指令应写成「成串」；若负相关（长句后必短句），应写成「交替」。
"""
import json
import math
import re
import statistics as st
import sys
from pathlib import Path

ROOT = Path(r"D:\My World\Study\项目\文风")
sys.path.insert(0, str(ROOT / "code"))

import corpus_pools as cp                                   # noqa: E402
from split_liucixin import SRC, split_works                  # noqa: E402
from metrics import n_chars, paragraphs, sentences, per1k    # noqa: E402

RES = ROOT / "results"
OUT = RES / "next_step_probe.json"
LO, HI = 700, 1300

AR = re.compile(r"\d+(?:[.,]\d+)*")
CN_UNIT = "度米年天秒公吨千斤万亿次层倍赫帕焦瓦牛"
CN_QUANT = re.compile(rf"[零〇一二三四五六七八九十百千万亿两]+(?=[{CN_UNIT}])")


def windows(text):
    buf = ""
    for p in paragraphs(text):
        buf = (buf + "\n" + p) if buf else p
        if n_chars(buf) >= LO:
            if n_chars(buf) <= HI:
                yield buf
            buf = ""


def numeral_profile(t):
    c = n_chars(t)
    ar = AR.findall(t)
    cn = CN_QUANT.findall(t)
    return {
        "ar_per1k": per1k(len(ar), c),
        "cn_per1k": per1k(len(cn), c),
        "ar_share": len(ar) / (len(ar) + len(cn)) if (ar or cn) else float("nan"),
    }


def sent_positions(t):
    """每段内：最长句的相对位置、段内句数、相邻句长相关。"""
    rel, pairs = [], []
    for p in paragraphs(t):
        ss = [s for s in sentences(p) if n_chars(s) > 0]
        n = len(ss)
        if n < 3:
            continue
        L = [n_chars(s) for s in ss]
        idx = max(range(n), key=lambda i: L[i])
        rel.append(idx / (n - 1))
        for i in range(n - 1):
            pairs.append((L[i], L[i + 1]))
    r = float("nan")
    if len(pairs) >= 30:
        xs = [a for a, _ in pairs]
        ys = [b for _, b in pairs]
        mx, my = sum(xs) / len(xs), sum(ys) / len(ys)
        num = sum((a - mx) * (b - my) for a, b in pairs)
        den = math.sqrt(sum((a - mx) ** 2 for a in xs) * sum((b - my) ** 2 for b in ys))
        r = num / den if den else float("nan")
    return rel, r


def main() -> int:
    pools = json.loads((RES / "corpus_pools.json").read_text(encoding="utf-8"))["pools"]
    _, works, _ = split_works(SRC.read_text(encoding="utf-8-sig", errors="replace"))
    by = {w["num"]: w for w in works}

    wins = []
    for n in pools["reference"]["nums"]:
        body, _ = cp.clean(by[n]["body"], n)
        wins.extend(windows(body))

    prof = [numeral_profile(w) for w in wins]
    rels, rs = [], []
    for w in wins:
        rel, r = sent_positions(w)
        rels += rel
        if not math.isnan(r):
            rs.append(r)

    print(f"作者参照池 n={len(wins)} 窗口\n")
    print("一、数字书写口径")
    print(f"  阿拉伯数字 token   {st.mean(x['ar_per1k'] for x in prof):>7.2f} /千字"
          f"   中位 {st.median([x['ar_per1k'] for x in prof]):>6.2f}")
    print(f"  中文数字+单位      {st.mean(x['cn_per1k'] for x in prof):>7.2f} /千字"
          f"   中位 {st.median([x['cn_per1k'] for x in prof]):>6.2f}")
    sh = [x["ar_share"] for x in prof if not math.isnan(x["ar_share"])]
    print(f"  阿拉伯占比         {st.mean(sh):>7.1%}（有数字的窗口内）")

    print("\n二、段内最长句的相对位置（0=段首，1=段末）")
    print(f"  均值 {st.mean(rels):>6.3f}   中位 {st.median(rels):>6.3f}   n={len(rels)} 段")
    hist = [0] * 5
    for x in rels:
        hist[min(int(x * 5), 4)] += 1
    print("  分布 " + "  ".join(f"{i*20}-{(i+1)*20}%:{hist[i]}" for i in range(5)))

    print("\n三、相邻句长相关（作者窗口内）")
    print(f"  r 均值 {st.mean(rs):>6.3f}  中位 {st.median(rs):>6.3f}  n={len(rs)} 窗口")

    print("\n四、各批样本同一口径")
    arms = ["samples_bon", "samples_anchor", "samples_r5",
            "samples_reg1", "samples_reg2", "samples_reg3", "samples_reg5c"]
    print(f"{'臂':<16}{'n':>3}{'阿拉伯':>9}{'中文数':>9}{'阿占比':>9}{'最长句位':>10}")
    table = {"author": {"n": len(wins),
                        "ar": round(st.mean(x["ar_per1k"] for x in prof), 3),
                        "cn": round(st.mean(x["cn_per1k"] for x in prof), 3),
                        "ar_share": round(st.mean(sh), 4),
                        "relpos": round(st.mean(rels), 4),
                        "sent_r": round(st.mean(rs), 4)}}
    for a in arms:
        d = RES / a
        if not d.is_dir():
            continue
        rows = []
        for p in sorted(d.glob("*.md")):
            t = p.read_text(encoding="utf-8", errors="replace")
            if n_chars(t) < 200:
                continue
            rows.append((numeral_profile(t), sent_positions(t)))
        if not rows:
            continue
        ar = st.mean(x[0]["ar_per1k"] for x in rows)
        cn = st.mean(x[0]["cn_per1k"] for x in rows)
        ash = [x[0]["ar_share"] for x in rows if not math.isnan(x[0]["ar_share"])]
        rl = [y for x in rows for y in x[1][0]]
        table[a] = {"n": len(rows), "ar": round(ar, 3), "cn": round(cn, 3),
                    "ar_share": round(st.mean(ash), 4) if ash else None,
                    "relpos": round(st.mean(rl), 4) if rl else None}
        print(f"{a:<16}{len(rows):>3}{ar:>9.2f}{cn:>9.2f}"
              f"{(st.mean(ash) if ash else float('nan')):>9.1%}"
              f"{(st.mean(rl) if rl else float('nan')):>10.3f}")

    OUT.write_text(json.dumps(table, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\n-> {OUT}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
