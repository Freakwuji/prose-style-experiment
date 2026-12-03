# -*- coding: utf-8 -*-
"""Bc 仪器效度检验：现有 Bc 只认人称代词做主语，名词主语一律算「无主」。

四把尺子对比（都用同一批句子切分）：
  Bc_raw    现有口径（= defect_axes）
  Bc_strict 只算「动词开头 且 了/满/完/掉结尾」——最强的裸动词小句信号
  Bc_nodep  排除含「的」的小句（「X的Y+谓语」是名词主语，不是无主）
  Bc_both   strict 且 不含「的」

判据：一把尺子只有能把人锚与 N13 分开（AUC 明显 >0.5）才值得用来判缺陷。
"""
import re
import statistics as st
import sys
from pathlib import Path

sys.path.insert(0, "code")
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
import defect_axes as D
import cue_detect as C
from build_pool_specs import human_anchors


def read(p):
    return p.read_text(encoding="utf-8-sig")


def clauses(text):
    """产出所有「小句」：长句按 ，、； 切，短句整句算一个。"""
    for par in [p for p in re.split(r"\n\s*\n", text) if D.hz(p)]:
        for s in D.sents_of(par):
            h = D.hz(s)
            if not h:
                continue
            if len(h) > 8:
                for cl in re.split(r"[，、；]", s):
                    hc = D.hz(cl)
                    if len(hc) > 1:
                        yield hc
            else:
                yield h


def is_bare(hc):
    """裸动词小句：≤15 字、前 10 字无人称代词、动词开头或 了/满/完/掉 结尾。"""
    return D.no_subject(hc)


def strict(hc):
    return is_bare(hc) and hc[0] in D.VERBS_B and hc.endswith(("了", "满", "完", "掉"))


def rate(text, pred):
    hz = len(D.hz(text))
    if hz < 200:
        return 0.0
    return 1000.0 * sum(1 for hc in clauses(text) if pred(hc)) / hz


VARIANTS = {
    "Bc_raw": lambda hc: is_bare(hc),
    "Bc_strict": lambda hc: strict(hc),
    "Bc_nodep": lambda hc: is_bare(hc) and "的" not in hc,
    "Bc_both": lambda hc: strict(hc) and "的" not in hc,
}

hum = [t if isinstance(t, str) else t[1] for t in human_anchors()]
n13 = [read(f) for f in sorted(Path("results/pool_200").glob("s*n13_*.md"))]
dev = [read(f) for t in ("r26", "r29", "r30") for f in sorted(Path("results/pool_n19", t).glob("s*c*.md"))]

print("%-11s %8s %8s %8s %8s %8s" % ("尺子", "人锚", "N13", "装置", "人/机比", "AUC(人<N13)"))
for name, pred in VARIANTS.items():
    h = [rate(t, pred) for t in hum]
    n = [rate(t, pred) for t in n13]
    d = [rate(t, pred) for t in dev]
    auc = C.auc(n, h)          # N13 比人锚更「坏」的程度
    print("%-11s %8.2f %8.2f %8.2f %8.2f %8.3f"
          % (name, st.median(h), st.median(n), st.median(d),
             st.median(d) / max(st.median(h), 1e-9), auc))

print("\n读法：AUC 越接近 1，说明这把尺子越能把机器稿排在真人稿后面（有效）；接近 0.5 就是没分辨力。")
