# -*- coding: utf-8 -*-
"""长度类批次的判决读数（只读，零调用）。

用法：
  python -X utf8 code/qa_len_decide.py --ctrl a_p31_s4_null --treat a_p31_s4_only
  python -X utf8 code/qa_len_decide.py --ctrl X --treat Y --json qa_xxx_verdict

输出（对应 plans/321 的 L1–L4）：
  L1  Δ中位 + bootstrap CI + MDE，并给出 CI 上界（用于等价式判读）
  L2  处理臂中位是否 ≥ 600
  L3  长度门差（pp）
  L4  中位句数、句数 SD、>900 占比（副作用）
"""
from __future__ import annotations

import argparse
import glob
import math
import pathlib
import statistics as st
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))

import cohesion as CO  # noqa: E402
import qa_metrics as Q  # noqa: E402
from qa_compare import boot_ci  # noqa: E402

BASE = Q.BASE


def sents(tag: str) -> list[int]:
    out = []
    for f in sorted(glob.glob(str(BASE / tag / "s*c*.md"))):
        try:
            txt = pathlib.Path(f).read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        s = CO.split_sents(txt)
        if len(s) >= 3:
            out.append(len(s))
    return out


def rate(rows, pred) -> float:
    return sum(1 for r in rows if pred(r)) / len(rows) if rows else float("nan")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--ctrl", required=True)
    ap.add_argument("--treat", required=True)
    ap.add_argument("--json", default="")
    a = ap.parse_args()

    C = Q.load(a.ctrl)
    T = Q.load(a.treat)
    if not C or not T:
        raise SystemExit("!! 臂为空：ctrl=%d treat=%d" % (len(C), len(T)))

    yc, yt = Q.col(C, "len"), Q.col(T, "len")
    lo, hi = boot_ci(yt, yc)
    n = min(len(yc), len(yt))
    # 差的中位 SE = sqrt(v1/n1 + v2/n2)。早先版本把两臂方差相加成 SD 后又乘 sqrt(2/n)，
    # 等于多乘一次 √2（MDE 高估 41%）。2026-12-06 04:10 修正，见 plans/320 §十。
    sd = (st.pstdev(yt) ** 2 + st.pstdev(yc) ** 2) ** 0.5
    mde = 2.8 * math.sqrt(
        st.pstdev(yt) ** 2 / len(yt) + st.pstdev(yc) ** 2 / len(yc)
    )
    med_c, med_t = st.median(yc), st.median(yt)
    d = med_t - med_c

    gate_c = rate(C, lambda r: 600 <= r["len"] <= 900)
    gate_t = rate(T, lambda r: 600 <= r["len"] <= 900)
    s_c, s_t = sents(a.ctrl), sents(a.treat)

    print("== 两臂读数")
    for tag, rows, ys in ((a.ctrl, C, yc), (a.treat, T, yt)):
        print(
            "%-18s n=%3d 中位=%5.0f SD=%6.1f 门=%5.1f%% <600=%5.1f%% >900=%5.1f%%"
            % (
                tag,
                len(rows),
                st.median(ys),
                st.pstdev(ys),
                100 * rate(rows, lambda r: 600 <= r["len"] <= 900),
                100 * rate(rows, lambda r: r["len"] < 600),
                100 * rate(rows, lambda r: r["len"] > 900),
            )
        )

    print("\n== L1（主）：Δ中位 + CI + MDE")
    print(
        "treat − ctrl  Δ中位 %+.1f   CI[%+.1f,%+.1f]   MDE %.1f   判定=%s"
        % (d, lo, hi, mde, "CI 排除 0" if (lo > 0 or hi < 0) else "CI 含 0")
    )
    print("CI 上界 %+.1f 字：若真有“补到目标带”的执行，中位应上升约 150–200 字" % hi)
    print(
        "L2 处理臂中位 %.0f vs 600 ⇒ %s"
        % (med_t, "过" if med_t >= 600 else "未过")
    )

    print("\n== L3：长度门")
    print(
        "ctrl %.1f%% → treat %.1f%%   Δ %+.1fpp"
        % (100 * gate_c, 100 * gate_t, 100 * (gate_t - gate_c))
    )

    print("\n== L4：副作用")
    for tag, ss in ((a.ctrl, s_c), (a.treat, s_t)):
        print(
            "%-18s 中位句数=%5.1f  句数SD=%5.2f  n句=%d"
            % (tag, st.median(ss), st.pstdev(ss), len(ss))
        )

    if a.json:
        p = pathlib.Path("results") / (a.json.replace(".json", "") + ".json")
        p.write_text(
            __import__("json").dumps(
                {
                    "ctrl": a.ctrl,
                    "treat": a.treat,
                    "n": [len(C), len(T)],
                    "med": [med_c, med_t],
                    "sd": [st.pstdev(yc), st.pstdev(yt)],
                    "d_med": d,
                    "ci": [lo, hi],
                    "mde": mde,
                    "gate": [gate_c, gate_t],
                    "d_gate_pp": 100 * (gate_t - gate_c),
                    "sent_med": [st.median(s_c), st.median(s_t)],
                },
                ensure_ascii=False,
                indent=2,
            ),
            encoding="utf-8",
        )
        print("\n落盘：%s" % p)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
