# -*- coding: utf-8 -*-
"""`plans/431`：核对"同臂两次运行的差"与独立抽样噪声是否一致。零额外调用。

用法：python -X utf8 code/qa_noise_check.py
"""
from __future__ import annotations

import math
import statistics as st
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import band_twoside as BS              # noqa: E402

POOL = ROOT / "results" / "pool_n19"
LO, HI = 39.13, 78.26


def load(tag):
    return [BS.feat(f.read_text(encoding="utf-8-sig"))
            for f in sorted((POOL / tag).glob("s4c*.md"))]


def stats(docs):
    n = len(docs)
    lens = [d["len"] for d in docs]
    return dict(n=n, sd_len=st.pstdev(lens), med=st.median(lens),
                gate=sum(1 for l in lens if 600 <= l <= 900) / n,
                strict=sum(1 for d in docs if 600 <= d["len"] <= 900 and d["C3"] == 0
                           and LO <= d["O3c"] <= HI) / n)


def se_median(sd, n):
    return 1.253 * sd / math.sqrt(n)


def mde_prop(p1, n1, p2, n2):
    p = (p1 * n1 + p2 * n2) / (n1 + n2)
    return 2.8 * math.sqrt(max(p * (1 - p), 1e-12) * (1 / n1 + 1 / n2))


def main() -> int:
    D = stats(load("a_lenD_1800"))
    B = stats(load("a_lenB_1800"))
    sd = math.sqrt(((D["n"] - 1) * D["sd_len"] ** 2 + (B["n"] - 1) * B["sd_len"] ** 2)
                   / (D["n"] + B["n"] - 2))
    print("D（本批 n=%d）与 B（上批 n=%d），同指令「全文约 1800 汉字」、同 s4、同配方" % (D["n"], B["n"]))

    rows = []
    se = math.sqrt(se_median(sd, D["n"]) ** 2 + se_median(sd, B["n"]) ** 2)
    rows.append(("中位长度（字）", D["med"] - B["med"], se))

    se = math.sqrt(D["gate"] * (1 - D["gate"]) / D["n"] + B["gate"] * (1 - B["gate"]) / B["n"])
    rows.append(("长度门率（pp）", 100 * (D["gate"] - B["gate"]), 100 * se))

    se = math.sqrt(D["strict"] * (1 - D["strict"]) / D["n"] + B["strict"] * (1 - B["strict"]) / B["n"])
    rows.append(("严格率（pp）", 100 * (D["strict"] - B["strict"]), 100 * se))

    print("\n量                 观测Δ      SE_diff    MDE(2.8·SE)    z=|Δ|/SE")
    zs = []
    for name, d, se in rows:
        m = 2.8 * se
        z = abs(d) / se
        zs.append(z)
        print("%-16s %+8.2f   %8.2f   %10.2f   %6.2f" % (name, d, se, m, z))

    print("\nJ1：三个 z = %s ⇒ %s"
          % (", ".join("%.2f" % z for z in zs),
             "成立（都与独立抽样噪声一致 ⇒ 不是地板）" if all(z < 1.5 for z in zs) else "未成立（z 偏大，运行可能不独立）"))
    print("J2：三个 |Δ| 是否都 < 各自 MDE ⇒ %s"
          % ("成立" if all(abs(d) < 2.8 * se for _, d, se in rows) else "未成立"))
    print("\nJ3：建议采用的下限 = max(实测 |Δ|, 2.8·SE_diff)：")
    for (name, d, se), z in zip(rows, zs):
        print("    %-16s 实测 %7.2f vs MDE %7.2f ⇒ 取 **%.2f**" % (name, abs(d), 2.8 * se, max(abs(d), 2.8 * se)))
    print("    理由：一次抽样只给了 1 个点，理论上它可以远小于 MDE；取 max 保证不会被一次好运当成下界。")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
