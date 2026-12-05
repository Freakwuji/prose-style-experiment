# -*- coding: utf-8 -*-
"""长度与 O3c 的关系：人类侧 vs 各臂（只读，零调用）。

关键问题：`plans/335` 的长度匹配 AUC 会不会因为"匹配选子集"而失真？
若人类 `O3c` 与 `len` 无关（r≈0），则长度不是人类 O3c 的解释变量，
那么"匹配后 AUC"只是**稳健性检查**，不改变结论方向。
"""
import pathlib
import statistics as st
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import json

import band_twoside as BS


def corr(x, y):
    mx, my = st.mean(x), st.mean(y)
    num = sum((a - mx) * (b - my) for a, b in zip(x, y))
    den = (sum((a - mx) ** 2 for a in x) * sum((b - my) ** 2 for b in y)) ** 0.5
    return num / den if den else 0.0


def main():
    h = json.loads((ROOT / "results" / "qa_human_strict.json").read_text(encoding="utf-8"))["rows"]
    hl = [float(r["len"]) for r in h]
    ho = [float(r["O3c"]) for r in h]
    print("人类 n=%d  len %.0f–%.0f  O3c 中位 %.1f  r(len,O3c)=%+.3f"
          % (len(h), min(hl), max(hl), st.median(ho), corr(hl, ho)))
    print()
    print("%-22s %5s %8s %8s %11s" % ("臂", "n", "len中位", "O3c中位", "r(len,O3c)"))
    arms = ["a_p20_s1_base", "a_p20_s1_nodense", "a_p19_c1_base", "a_p19_c1_nodense",
            "a_p17_s2_base", "a_p18_s3_base", "a_p28_s4_base", "a_p24_s4_d4",
            "a_p33b_s4_nodense", "a_p25_s1_d4"]
    for t in arms:
        d = ROOT / "results" / "pool_n19" / t
        fs = []
        for f in sorted(d.glob("s*c*.md")):
            if ".skel" in f.name or ".meta" in f.name:
                continue
            fs.append(BS.feat(f.read_text(encoding="utf-8-sig")))
        L = [x["len"] for x in fs]
        O = [x["O3c"] for x in fs]
        print("%-22s %5d %8.0f %8.1f %+11.3f"
              % (t, len(fs), st.median(L), st.median(O), corr(L, O)))


if __name__ == "__main__":
    main()
