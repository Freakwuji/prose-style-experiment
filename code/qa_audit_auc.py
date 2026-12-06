# -*- coding: utf-8 -*-
"""`plans/397`：AUC 类数字自查（补 `396` 的盲区）。只读、零调用。

覆盖：`381`（人机 0.983）、`382`（三作者中位与机器 vs 作者 AUC）、`387`（无机神皇 0.992）、
`388`（网文 0.981/0.948）、`389`（教科书 0.998）。

用法：python -X utf8 code/qa_audit_auc.py
"""
from __future__ import annotations

import statistics as st
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import band_twoside as BS                                   # noqa: E402
import build_pool_specs as BPS                              # noqa: E402
import cohesion as K                                        # noqa: E402
import h_band_lead as HB                                    # noqa: E402
import qa_p3_cvgate as G                                    # noqa: E402
from qa_p3_other_genre import SRC, docx_text, windows    # 5 分位中段窗（1 参数）
from qa_p3_webnovel import CORPORA, read_any, windows as nw   # 077 用的 40/60 窗构造

SEPS = "，、；：,;:"
TOL = 0.012
res = []


def chk(label, got, want):
    ok = abs(got - want) <= TOL
    res.append((ok, label))
    print("%s %-42s 实得 %.3f  期望 %.3f" % ("PASS" if ok else "**漂移**", label, got, want))


def ecv(t):
    return G.edge_cv(t, SEPS)


def machine_texts(n=200):
    d = ROOT / "results" / "pool_n19" / "a_p12_v2"
    fs = [f for f in sorted(d.glob("s1c*.md")) if ".skel" not in f.name and ".meta" not in f.name][:n]
    return [f.read_text(encoding="utf-8-sig") for f in fs]


def main() -> int:
    mach = [ecv(t) for t in machine_texts()]
    print("机器 n=%d 中位 %.3f\n" % (len(mach), st.median(mach)))

    # 381
    hum = [ecv(BPS.clip(t, 680)) for t in BPS.human_anchors(40)]
    chk("381 人机对称 AUC（开篇 40 vs 机器）", G.sym_auc_ci(mach, hum)[0], 0.983)

    # 387
    chaps = sorted(SRC.glob("第*/word/document.xml"))
    mw = []
    for p in chaps:
        mw.extend(windows(docx_text(p))[:5])
    mw = mw[:40]
    chk("387 无机神皇中段 %d 窗 vs 机器" % len(mw), G.sym_auc_ci(mach, [ecv(t) for t in mw])[0], 0.992)

    # 388
    for name, p in CORPORA.items():
        if not p.exists():
            print("  缺失 %s" % name)
            continue
        v = [ecv(w) for w in nw(read_any(p))]
        chk("388 %s vs 机器" % name[:14], G.sym_auc_ci(mach, v)[0], 0.981 if "神秘" in name else 0.948)

    # 389
    tb = Path(r"D:\My World\Study\Program Practise\学习\资料底本\计算机网络\习题\释疑与习题解答_第8版_全文.txt")
    if tb.exists():
        v = [ecv(w) for w in nw(read_any(tb), 60)]
        chk("389 教科书 vs 机器", G.sym_auc_ci(mach, v)[0], 0.998)

    # 382
    print()
    for name, want_mu, want_md, want_auc in (("何夕", 0.579, 0.559, 0.993), ("王晋康", 0.541, 0.532, 0.984), ("韩松", 0.540, 0.538, 0.976)):
        kind, root = HB.PEERS[name]
        pairs = HB.load_files(root) if kind == "files" else HB.load_sections(root)
        ts = []
        for _, t in pairs:
            if len(K.hz(t)) < 600:
                continue
            c = BPS.clip(t, 680)
            if len(K.hz(c)) >= 400:
                ts.append(c)
        v = [ecv(t) for t in ts]
        chk("382 %s 均值（n=%d）" % (name, len(v)), st.mean(v), want_mu)
        chk("382 %s 中位（n=%d）" % (name, len(v)), st.median(v), want_md)
        chk("382 机器 vs %s" % name, G.sym_auc_ci(mach, v)[0], want_auc)

    bad = [r for r in res if not r[0]]
    print("\n合计 %d 项，通过 %d，漂移 %d" % (len(res), len(res) - len(bad), len(bad)))
    if bad:
        print("漂移项：" + "；".join(b[1] for b in bad))
        return 2
    print("PASS")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
