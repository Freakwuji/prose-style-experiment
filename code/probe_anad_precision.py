# -*- coding: utf-8 -*-
"""顶针检出精度：漏数之外，会不会「多数」？

`repetition_probe.anadiplosis` 的口径是「上一分句的**末字**出现在下一分句**开头两字**内」。
这是一个很松的判据：它抓得到「他累了，累得说不出话」，也可能抓到「天黑了，黑压压一片」
甚至「他走了，了不得」这种虚词搭桥。若虚词搭桥占大头，这根轴测的就不是「复述」而是「虚词接龙」，
阈值 4.0 的可解释性要打折。

本脚本只读：把命中逐条拆开，统计
  1. 命中的末字是**虚词**（的了着过是在不也就都他和我等）还是**实词**；
  2. 下一分句开头那两个字，看是「同字接词」（累→累得，正常）还是「虚词缝合」；
  3. 人类池与 AI 池各抽 12 条**原文片段**供人眼判断（这是精度唯一可靠的检验方式）。

用法：python -X utf8 code/probe_anad_precision.py [--n 12]
"""
from __future__ import annotations

import argparse
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import repetition_probe as R      # noqa: E402
import gate_axes as G            # noqa: E402

CJK = G.CJK


def window_texts(text: str, n_want: int):
    """与 probe_anad_axis 同参数（WIN 长、不重叠、均匀）抽窗口，但**返回原文**。"""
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

# 这两组字不是「内容」，要么是虚词，要么是高频代词/动词——它们撞车时通常不算复述
FUNC = set("的了着过是在不也就都又还而把被让给向从对于与和及他她它我你们这那些个一只很太更最")
PRON = set("他她它我你们这那")


def hits_of(text: str):
    """回每条命中：(末字, 下一分句开头, 上句尾, 下句首)。"""
    out = []
    for s in R.sentences(text):
        cs = R.clauses(s)
        for a, b in zip(cs, cs[1:]):
            if not a or not b:
                continue
            last = a[-1]
            if not ("\u4e00" <= last <= "\u9fff"):
                continue
            if last in R._head(b, 2):
                out.append((last, b[:2], a[-8:], b[:8]))
    return out


def stats(hits, label):
    c = Counter(h[0] for h in hits)
    func = sum(1 for h in hits if h[0] in FUNC)
    pron = sum(1 for h in hits if h[0] in PRON)
    n = max(len(hits), 1)
    print("\n%s：命中 %d 条" % (label, len(hits)))
    print("  末字是虚词/高频字：%d 条（%.0f%%）" % (func, 100 * func / n))
    print("  末字是代词：%d 条（%.0f%%）" % (pron, 100 * pron / n))
    print("  最高频末字：%s" % "、".join("%s×%d" % (k, v) for k, v in c.most_common(8)))
    return func, pron, len(hits)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--n", type=int, default=12)
    a = ap.parse_args()

    LIU = ROOT / "作品" / "刘慈欣小说全合集-50篇短中长.txt"
    text = LIU.read_text(encoding="utf-8", errors="replace").replace("\r\n", "\n")
    human_wins = window_texts(text, 200)

    ai_files = sorted(ROOT.glob("results/samples_r10*/*.md")) + \
        sorted(ROOT.glob("results/samples_r2*/*.md"))
    ai = []
    for f in ai_files[:120]:
        t = f.read_text(encoding="utf-8", errors="replace")
        if sum(1 for ch in t if "\u4e00" <= ch <= "\u9fff") >= 300:
            ai.append(t)

    h_hits, a_hits = [], []
    for w in human_wins:
        n = sum(1 for ch in w if "\u4e00" <= ch <= "\u9fff")
        h_hits += hits_of(w)
    for t in ai:
        a_hits += hits_of(t)
    h_cjk = sum(sum(1 for ch in w if "\u4e00" <= ch <= "\u9fff") for w in human_wins)
    a_cjk = sum(sum(1 for ch in t if "\u4e00" <= ch <= "\u9fff") for t in ai)

    print("人类池：%d 窗口 / %d 汉字；AI 池：%d 份 / %d 汉字" % (
        len(human_wins), h_cjk, len(ai), a_cjk))
    f1, p1, n1 = stats(h_hits, "人类池")
    f2, p2, n2 = stats(a_hits, "AI 池")
    print("\n每千汉字：人类 %.2f 条，AI %.2f 条" % (
        1000 * n1 / h_cjk, 1000 * n2 / a_cjk))

    print("\n人类池样本（共 %d 条，随机看 %d 条）：" % (n1, a.n))
    step = max(1, n1 // a.n)
    for last, head, tail, nexts in h_hits[::step][:a.n]:
        print("  「…%s」‖「%s…」   末字=%s" % (tail, nexts, last))

    print("\nAI 池样本（共 %d 条，随机看 %d 条）：" % (n2, a.n))
    step = max(1, n2 // a.n)
    for last, head, tail, nexts in a_hits[::step][:a.n]:
        print("  「…%s」‖「%s…」   末字=%s" % (tail, nexts, last))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
