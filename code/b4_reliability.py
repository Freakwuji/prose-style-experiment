# -*- coding: utf-8 -*-
"""b4_char 的测量可靠性：这个指标到底有多少是信号、多少是噪声？

动机（plans/194 §二、plans/196 §四）：
  我们先后试了标点配额、回访表两个杠杆，判定都是"推翻"。
  每轮结论都在飘（一轮 +30 显著、下一轮 +1 不显著），我把它记在"样本不够"上。
  但还有一个更基本、从未查过的可能：**b4_char 这个测量本身就不稳**。
  如果一篇 1300 字文本的 b4_char 有一半是测量噪声，那么任何 n=6/n=10 的批级比较
  都在噪声里捞针，无论设计多干净。

做法（折半信度，classic split-half + Spearman-Brown）：
  1. 把每篇文本按句边界切成两半（尽量等长汉字）；
  2. 两个半篇各算一次 b4_char；
  3. r_半 = corr(前半, 后半) —— 这是**半篇长度**下的信度；
  4. 全篇信度 R = 2r/(1+r)（Spearman-Brown 校正）；
  5. 真分数 SD = SD_观测 * sqrt(R)；误差 SD = SD_观测 * sqrt(1-R)；
  6. 由此算出：批均值要压到多小的 SE、需要多少篇，才能检出人类-机器那 25 字差。

在人类 42 篇、机器 42 篇、以及我们的生成批（每批 4 篇 1300 字）上分别算。

用法：
  python -X utf8 code/b4_reliability.py
  python -X utf8 code/b4_reliability.py --json
"""
from __future__ import annotations

import json
import math
import re
import statistics as st
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

from b4_char import b4_char, pearson          # noqa: E402
from metrics_v2 import hz, sents              # noqa: E402

R = ROOT / "results"
CJK = re.compile(r"[\u4e00-\u9fff]")
GEN_BATCHES = [("b2", "gen_v6/b2"), ("b3", "gen_v6/b3"), ("c2", "gen_v6/c2"),
               ("c2d", "gen_v7/c2d"), ("pA", "gen_v8/pathA"), ("pB", "gen_v8/pathB"),
               ("nq", "gen_v9/nq"), ("norev", "gen_v9/norev")]
T95_3 = 3.182
T95_5 = 2.571


def halves(t: str) -> tuple[str, str] | None:
    """按句边界切成两个汉字数尽量相等的半篇。"""
    ss = sents(t)
    if len(ss) < 8:
        return None
    tot = sum(hz(s) for s in ss)
    if tot < 400:
        return None
    acc, cut = 0, 0
    for i, s in enumerate(ss[:-1]):
        acc += hz(s)
        if acc >= tot / 2:
            cut = i + 1
            break
    if cut < 3 or len(ss) - cut < 3:
        return None
    a, b = "".join(ss[:cut]), "".join(ss[cut:])
    if hz(a) < 150 or hz(b) < 150:
        return None
    return a, b


def reliability(texts: list[str], label: str) -> dict | None:
    xs, ys, full = [], [], []
    for t in texts:
        h = halves(t)
        if not h:
            continue
        try:
            xs.append(b4_char(h[0])["mean_gap_char"])
            ys.append(b4_char(h[1])["mean_gap_char"])
            full.append(b4_char(t)["mean_gap_char"])
        except Exception:
            continue
    n = len(xs)
    if n < 5:
        return None
    r = pearson(xs, ys)
    sb = 2 * r / (1 + r) if r > -1 else 0.0
    sd = st.stdev(full)
    return {"label": label, "n": n, "r_half": r, "r_full": sb,
            "sd_obs": sd, "sd_true": sd * math.sqrt(max(sb, 0.0)),
            "sd_err": sd * math.sqrt(max(1 - sb, 0.0)),
            "mean": st.mean(full)}


def main() -> int:
    corp = json.loads((R / "corpus_v2.json").read_text(encoding="utf-8"))
    human = [d["text"] for d in corp["human"]]
    machine = [d["text"] for d in corp["machine"]]

    print("\n===== 一、折半信度（半篇长度 ≈ 全篇一半）=====")
    print("   %-10s %3s %8s %8s %8s %8s %8s"
          % ("样本", "n", "r_半篇", "R_全篇", "SD观测", "真SD", "误差SD"))
    res = []
    for label, texts in (("人类", human), ("机器", machine)):
        d = reliability(texts, label)
        if d:
            res.append(d)
            print("   %-10s %3d %8.3f %8.3f %8.1f %8.1f %8.1f"
                  % (label, d["n"], d["r_half"], d["r_full"],
                     d["sd_obs"], d["sd_true"], d["sd_err"]))
    for name, rel in GEN_BATCHES:
        d = Path(rel)
        if not d.is_absolute():
            d = R / rel
        texts = [p.read_text(encoding="utf-8") for p in sorted(d.glob("*.md"))]
        if len(texts) < 5:
            continue
        dd = reliability(texts, name)
        if dd:
            res.append(dd)
            print("   %-10s %3d %8.3f %8.3f %8.1f %8.1f %8.1f"
                  % (name, dd["n"], dd["r_half"], dd["r_full"],
                     dd["sd_obs"], dd["sd_true"], dd["sd_err"]))

    # 生成批合并（我们真正的"文本来源"级 SD）
    gen_texts = []
    for name, rel in GEN_BATCHES:
        d = R / rel if not Path(rel).is_absolute() else Path(rel)
        gen_texts += [p.read_text(encoding="utf-8") for p in sorted(d.glob("*.md"))]
    g = reliability(gen_texts, "生成合并")
    if g:
        res.append(g)
        print("   %-10s %3d %8.3f %8.3f %8.1f %8.1f %8.1f"
              % ("生成合并", g["n"], g["r_half"], g["r_full"],
                 g["sd_obs"], g["sd_true"], g["sd_err"]))

    hr = next((d for d in res if d["label"] == "人类"), None)
    mr = next((d for d in res if d["label"] == "机器"), None)

    print("\n===== 二、这个指标能分开人类/机器吗 =====")
    if hr and mr:
        gap = hr["mean"] - mr["mean"]
        pooled = math.sqrt((hr["sd_obs"] ** 2 + mr["sd_obs"] ** 2) / 2)
        dcohen = gap / pooled if pooled else 0.0
        # 两正态下 AUC = Phi(d/sqrt2)；d 取绝对值后 AUC>=0.5
        auc = 0.5 * (1 + math.erf(abs(dcohen) / math.sqrt(2)))
        print("   人类 %6.1f（SD %.1f, n=%d）   机器 %6.1f（SD %.1f, n=%d）"
              % (hr["mean"], hr["sd_obs"], hr["n"], mr["mean"], mr["sd_obs"], mr["n"]))
        print("   差 %+.1f 字   |Cohen's d| = %.2f（正态假设下的估计）"
              % (gap, abs(dcohen)))

        # 精确 AUC（Mann-Whitney）：不依赖正态假设，以此为准
        hh = [b4_char(t)["mean_gap_char"] for t in human]
        mm = [b4_char(t)["mean_gap_char"] for t in machine]
        win = tot = 0
        for x in mm:
            for y in hh:
                win += 1 if x > y else (0.5 if x == y else 0)
                tot += 1
        ex = win / tot
        print("   精确 AUC = P(机器 > 人类) = %.3f  ⇒ 单篇判别正确率 %.0f%%（50%%=瞎猜）"
              % (ex, ex * 100))
        print("   （正态近似给 %.3f，偏高；分布右偏，精确值以此为准）"
              % (0.5 * (1 + math.erf(abs(hr["mean"] - mr["mean"]) /
                                    math.sqrt(2) / math.sqrt((hr["sd_obs"]**2 + mr["sd_obs"]**2) / 2)))))

    print("\n===== 三、要多少篇才能检出这个 25 字差（批级，80% 功效，双侧 α=.05）=====")
    if hr and mr:
        gap = hr["mean"] - mr["mean"]
        pooled = math.sqrt((hr["sd_obs"] ** 2 + mr["sd_obs"] ** 2) / 2)
        for sdname, sd in (("观测 SD", pooled),
                           ("真分数 SD（去掉测量误差）", pooled * math.sqrt(max(hr["r_full"], 0.0)))):
            if sd <= 0:
                continue
            n = 2 * ((1.96 + 0.84) * sd / abs(gap)) ** 2
            print("   用%s %.1f：每组 n ≈ %.1f 篇" % (sdname, sd, n))
            # 本批规模下的可检出下限
            for nn in (4, 6, 10, 16, 32):
                mde = (1.96 + 0.84) * sd * math.sqrt(2.0 / nn)
                print("     n=%2d/组 时只可靠检出 ≥ %.0f 字的效应" % (nn, mde))

    print("\n===== 四、信度随文本长度的变化（Spearman-Brown 外推）=====")
    print("   以生成批半篇信度 r_半篇=%.3f 为基准：" % g["r_half"])
    base = g["r_half"]      # 半篇(≈650字, 含句数约一半)信度
    # 半篇 = 半长；全篇 = 2*半长
    print("   %-14s %10s" % ("文本长度", "信度 R"))
    for mult, label in ((1, "≈650 字(半篇)"), (2, "≈1300 字(我们现在的长度)"),
                        (4, "≈2600 字"), (8, "≈5200 字"), (16, "≈10400 字")):
        # 由 unit=半篇 的真分数方差份额出发做 SB 外推
        rr = mult * base / (1 + (mult - 1) * base) if base > -1 else 0.0
        print("   %-14s %10.3f %s" % (label, rr,
              "← 一半以上是噪声" if rr < 0.5 else ("" if rr < 0.8 else "← 可用")))
    print("   注：r_半篇<=0 时外推无意义（本批生成合并 r_半篇=%.3f，偏低但为正）。" % base)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
