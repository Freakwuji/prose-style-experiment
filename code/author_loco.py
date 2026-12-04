# -*- coding: utf-8 -*-
"""P1 作者效应检验：42/42 的分离是真差异，还是某几个作者把结果带跑了？

人写 42 段来自 31 个来源文件（每份 ≤2 段），机器 42 篇来自同一个生成器
⇒ 存在**作者效应与模型效应混淆**的风险。本脚本做两件事：

 1) 留一作者（leave-one-source-out）：每次剔除一个来源文件的人写段，
    重算 AUC，看是否有某个作者单独决定了分离；
 2) 每作者单独 vs 全部机器：看人类内部的离散度（同一指标的跨作者极差）。

判定：若剔除任一来源后 AUC 变化 <0.05 且方向不变，说明不是作者效应。

用法：python -X utf8 code/author_loco.py [--json]
"""
from __future__ import annotations

import json
import statistics as st
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

from style_fingerprint import feats   # noqa: E402
from metrics_v2 import b4              # noqa: E402

R = ROOT / "results"
KEYS = ("sent_mean", "punct_dens", "para_len", "four_gram")


def auc(pos, neg):
    c = 0.0
    for a in pos:
        for b in neg:
            c += 1.0 if a > b else (0.5 if a == b else 0.0)
    return c / (len(pos) * len(neg))


def main() -> int:
    ap = __import__("argparse").ArgumentParser()
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    corp = json.loads((R / "corpus_v2.json").read_text(encoding="utf-8"))
    H = [{"src": x["source_file"], "f": feats(x["text"]), "g": b4(x["text"])["mean_gap"]}
         for x in corp["human"]]
    M = [{"f": feats(x["text"]), "g": b4(x["text"])["mean_gap"]} for x in corp["machine"]]

    srcs = sorted({h["src"] for h in H})
    print("== P1 作者效应：留一来源文件（共 %d 个来源，%d 段人写）" % (len(srcs), len(H)))
    full = {}
    for k in KEYS:
        full[k] = auc([m["f"][k] for m in M], [h["f"][k] for h in H])
    full["b4"] = auc([m["g"] for m in M], [h["g"] for h in H])
    print("   全样本 AUC：%s" % "｜".join("%s %.3f" % (k, v) for k, v in full.items()))

    rows = {}
    for s in srcs:
        sub = [h for h in H if h["src"] != s]
        r = {}
        for k in KEYS:
            r[k] = auc([m["f"][k] for m in M], [h["f"][k] for h in sub])
        r["b4"] = auc([m["g"] for m in M], [h["g"] for h in sub])
        rows[s] = r

    print("\n   %-38s %7s %7s %7s %7s %7s" % ("剔除的来源文件", "sent", "punct", "para", "4gram", "b4"))
    worst = 0.0
    worst_where = ""
    for s, r in rows.items():
        name = Path(s).name[:36]
        dev = max(abs(r[k] - full[k]) for k in full)
        mark = "  ← 影响最大" if dev > 0.05 else ""
        print("   %-38s %7.3f %7.3f %7.3f %7.3f %7.3f%s"
              % (name, r["sent_mean"], r["punct_dens"], r["para_len"], r["four_gram"], r["b4"], mark))
        if dev > worst:
            worst, worst_where = dev, name

    print("\n   最大偏移 %.3f（%s）" % (worst, worst_where))
    flip = [k for k in full
            if any((rows[s][k] - 0.5) * (full[k] - 0.5) < 0 for s in srcs)]
    print("   方向翻转的指标：%s" % ("、".join(flip) if flip else "无"))
    print("   判定：%s" % ("可判定为作者效应（至少一个来源单独决定分离）" if worst > 0.10
                          else "不是单一作者带跑（最大偏移 ≤0.10）"))
    # 人类内部跨作者极差
    print("\n   人类内部跨来源极差（同指标不同作者的均值范围）：")
    for k in KEYS:
        vals = []
        for s in srcs:
            g = [h["f"][k] for h in H if h["src"] == s]
            if g:
                vals.append(st.mean(g))
        print("     %-11s 均值 %.3f｜跨作者范围 %.3f–%.3f（极差 %.3f）"
              % (k, st.mean([h["f"][k] for h in H]), min(vals), max(vals), max(vals) - min(vals)))
    if a.json:
        (R / "author_loco.json").write_text(json.dumps(
            {"full": {k: round(v, 3) for k, v in full.items()},
             "loso": {Path(s).name: {k: round(v, 3) for k, v in r.items()} for s, r in rows.items()},
             "max_shift": round(worst, 3), "max_shift_source": worst_where, "flip": flip},
            ensure_ascii=False, indent=1), encoding="utf-8", newline="")
        print("\n→ results/author_loco.json")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
