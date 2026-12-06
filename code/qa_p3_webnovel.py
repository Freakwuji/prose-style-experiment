# -*- coding: utf-8 -*-
"""网文人类 vs 机器的 `edge_cv`（`plans/388`，零调用）——本批可能推翻前面五批。

用法：python -X utf8 code/qa_p3_webnovel.py
"""
from __future__ import annotations

import statistics as st
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import build_pool_specs as BPS   # noqa: E402
import cohesion as K             # noqa: E402
import qa_p3_cvgate as G         # noqa: E402

CORPORA = {
    "神秘复苏(灵异网文)": Path(r"D:\My World\Study\Program Practise\小说\神秘复苏\神秘复苏_精校版.txt"),
    "超神机械师(游戏网文)": Path(r"D:\My World\Study\Program Practise\小说\超神机械师\超神机械师_精校版.txt"),
}
NWIN = 40
WIN_MIN = 400
SEPS = "，、；：,;:"


def read_any(p):
    for enc in ("utf-8-sig", "utf-8", "gbk", "gb18030"):
        try:
            return p.read_text(encoding=enc, errors="strict")
        except (UnicodeDecodeError, LookupError):
            continue
    return p.read_text(encoding="utf-8", errors="replace")


def windows(text, n=NWIN):
    ss = K.split_sents(text)
    lens = [len(K.hz(s)) for s in ss]
    total = sum(lens)
    if total <= 0:
        return []
    out = []
    for k in range(n):
        target = int(total * (k + 0.5) / n)
        cum, i = 0, 0
        while i < len(ss) and cum < target:
            cum += lens[i]
            i += 1
        buf, j = "", i
        while j < len(ss) and len(K.hz(buf)) < 800:
            buf += ss[j]
            j += 1
        if len(K.hz(buf)) >= WIN_MIN:
            out.append(buf)
    return out


def main() -> int:
    data = {}
    for name, p in CORPORA.items():
        if not p.exists():
            print("缺失: %s" % name)
            continue
        t = read_any(p)
        ws = windows(t)
        data[name] = [G.edge_cv(w, SEPS) for w in ws]
        print("  %-18s 全文汉字 %8d  窗 %d  edge_cv 均 %.3f 中 %.3f SD %.3f"
              % (name, len(K.hz(t)), len(data[name]), st.mean(data[name]),
                 st.median(data[name]), st.stdev(data[name]) if len(data[name]) > 1 else 0))

    hum = [G.edge_cv(BPS.clip(t, 680), SEPS) for t in BPS.human_anchors(40)]
    mach_d = ROOT / "results" / "pool_n19" / "a_p12_v2"
    fs = [f for f in sorted(mach_d.glob("s1c*.md")) if ".skel" not in f.name and ".meta" not in f.name][:200]
    mach = [G.edge_cv(f.read_text(encoding="utf-8-sig"), SEPS) for f in fs]
    print("  参照：三位作者 中 %.3f ／ 机器 中 %.3f" % (st.median(hum), st.median(mach)))

    pooled = [v for xs in data.values() for v in xs]
    med = st.median(pooled)
    print("\n网文合并 n=%d 中位 %.3f 均 %.3f" % (len(pooled), med, st.mean(pooled)))
    print("J1：中位 %.3f ⇒ %s" % (med, "网文人类也在人类带（≥0.50）⇒ 体裁解释被排除" if med >= 0.50 else
                                   ("网文人类掉到机器附近（≤0.45）⇒ 我的结论要退回" if med <= 0.45 else "未能证明（0.45–0.50 灰区）")))
    for name, xs in data.items():
        a, raw, ci = G.sym_auc_ci(mach, xs)
        print("J2：%s vs 机器 对称 AUC %.3f（原始 %.3f）CI[%.2f,%.2f]" % (name, a, raw, *ci))
    if len(data) == 2:
        a, raw, _ = G.sym_auc_ci(list(data.values())[0], list(data.values())[1])
        print("J3：两部网文之间 对称 AUC %.3f" % a)
    a_hw = G.sym_auc_ci(hum, pooled)[0]
    print("附：网文合并 vs 三位作者 对称 AUC %.3f" % a_hw)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
