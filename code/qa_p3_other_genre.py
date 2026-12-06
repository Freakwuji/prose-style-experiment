# -*- coding: utf-8 -*-
"""用另一部人类作品（《无机神皇》8 章）检验 `edge_cv` 的题材依赖（`plans/387`，零调用）。

只读 DOCX 解包后的 XML，抽 `<w:t>` 文本；**报告中不输出任何正文**。
主样本 = 每章 5 个中段窗口；副样本 = 每章开篇 680 字。

用法：python -X utf8 code/qa_p3_other_genre.py
"""
from __future__ import annotations

import re
import statistics as st
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import build_pool_specs as BPS   # noqa: E402
import cohesion as K             # noqa: E402
import h_band_lead as HB         # noqa: E402
import qa_p3_cvgate as G         # noqa: E402

SRC = Path(r"D:\My World\Fictions\无机神皇\temp\docx_unpacked")
FRACS = [0.15, 0.30, 0.45, 0.60, 0.75]
WIN = 800
SEPS = "，、；：,;:"
TAGT = re.compile(r"<w:t[^>]*>([^<]*)</w:t>")


def docx_text(p):
    return "".join(TAGT.findall(p.read_text(encoding="utf-8", errors="replace")))


def windows(text):
    ss = K.split_sents(text)
    lens = [len(K.hz(s)) for s in ss]
    total = sum(lens)
    if total <= 0:
        return []
    out, cum, ti, i = [], 0, 0, 0
    targets = [int(total * f) for f in FRACS]
    while ti < len(targets) and i < len(ss):
        cum += lens[i]
        if cum >= targets[ti]:
            buf, j = "", i
            while j < len(ss) and len(K.hz(buf)) < WIN:
                buf += ss[j]
                j += 1
            if len(K.hz(buf)) >= 400:
                out.append(buf)
            ti += 1
        i += 1
    return out


def author_windows():
    out = []
    for name in HB.PEERS:
        kind, root = HB.PEERS[name]
        pairs = HB.load_files(root) if kind == "files" else HB.load_sections(root)
        for _, t in [p for p in pairs if len(K.hz(p[1])) >= 600][:8]:
            c = BPS.clip(t, 680)
            if len(K.hz(c)) >= 400:
                out.append(c)
    return out


def main() -> int:
    chaps = sorted(SRC.glob("第*/word/document.xml"))
    print("章数 %d" % len(chaps))
    main_w, open_w = [], []
    for p in chaps:
        t = docx_text(p)
        hz = len(K.hz(t))
        ws = windows(t)
        main_w.extend(ws)
        c = BPS.clip(t, 680)
        if len(K.hz(c)) >= 400:
            open_w.append(c)
        print("  %-22s 汉字 %6d  中段窗 %d" % (p.parts[-3], hz, len(ws)))

    hum_open = [BPS.clip(t, 680) for t in BPS.human_anchors(40)]
    mach_d = ROOT / "results" / "pool_n19" / "a_p12_v2"
    fs = [f for f in sorted(mach_d.glob("s1c*.md")) if ".skel" not in f.name and ".meta" not in f.name][:200]
    mach_t = [f.read_text(encoding="utf-8-sig") for f in fs]

    def cv(texts):
        return [G.edge_cv(t, SEPS) for t in texts]

    M = cv(main_w)
    O = cv(open_w)
    Hh = cv(hum_open)
    Mm = cv(mach_t)
    print("\n主样本 %d 窗：edge_cv 均 %.3f 中 %.3f SD %.3f" % (len(M), st.mean(M), st.median(M), st.stdev(M)))
    print("副样本 %d 章（开篇680）：均 %.3f 中 %.3f" % (len(O), st.mean(O), st.median(O)))
    print("三位作者锚段 %d 条：均 %.3f 中 %.3f" % (len(Hh), st.mean(Hh), st.median(Hh)))
    print("机器 200 篇：均 %.3f 中 %.3f" % (st.mean(Mm), st.median(Mm)))

    a_hm, raw, ci = G.sym_auc_ci(Mm, M)
    a_ho, _, _ = G.sym_auc_ci(Hh, M)
    a_om, _, _ = G.sym_auc_ci(Mm, O)
    print("\nJ2：本作主样本 vs 机器 对称 AUC %.3f（原始 %.3f）CI[%.2f,%.2f]" % (a_hm, raw, *ci))
    print("J3：本作主样本 vs 三位作者 对称 AUC %.3f" % a_ho)
    print("副：本作开篇 vs 机器 %.3f ／ vs 三位作者 %.3f" % (a_om, G.sym_auc_ci(Hh, O)[0]))

    med = st.median(M)
    print("\nJ1：中位 %.3f ⇒ %s" % (med, "落在人类区间（≥0.50）" if med >= 0.50 else
                                    ("靠近机器（≤0.45）⇒ 依赖作者/题材" if med <= 0.45 else "未能证明（0.45–0.50）")))
    print("J2：%s" % ("仍在（≥0.90）" if a_hm >= 0.90 else "<0.90 ⇒ 人机数依赖人群"))
    print("J3：%s" % ("人群差远小于人机差（≤0.80）" if a_ho <= 0.80 else ">0.80 ⇒ 换人如换机，可迁移性大降"))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
