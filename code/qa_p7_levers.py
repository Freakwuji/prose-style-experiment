# -*- coding: utf-8 -*-
"""P7 长度杠杆终局盘点（`plans/373` 预注册的执行脚本，零调用）

对场景 4 的 E 基线与各长度杠杆：实测句数/句长（池内文件）+ 从导出取三端点率（锚=A），
逐杠杆报 Δ / MDE / z，并做"句数是否真的动了"的操纵检验。

用法：python -X utf8 code/qa_p7_levers.py
"""
from __future__ import annotations

import json
import math
import statistics as st
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import cohesion as K  # noqa: E402

LO, HI = 39.13, 78.26
E = "dense,charhook,nobare,nb2,holdobj,zeroana,lema3,seam2"
ND = "charhook,nobare,nb2,holdobj,zeroana,lema3,seam2"

ROLES = [
    ("基线 E", E),
    ("dense4", E + ",dense4"),
    ("long2", E + ",long2"),
    ("long2+short2", E + ",long2,short2"),
    ("去dense", ND),
]


def prop_mde(p1, n1, p2, n2):
    """p 为比例(0-1)。返回百分数单位(pp)。"""
    pb = (p1 * n1 + p2 * n2) / (n1 + n2)
    return 100.0 * 2.8 * math.sqrt(pb * (1 - pb) * (1 / n1 + 1 / n2))


def sent_stats(fill):
    """返回逐臂的 (tag, n, 均句数, 均句长)。"""
    exp = json.loads((ROOT / "results" / "qa_arm_features.json").read_text(encoding="utf-8"))
    out = []
    for t, v in exp["arms"].items():
        m = v["meta"]
        if m.get("scene_file") != 4 or m.get("fill") != fill:
            continue
        d = ROOT / "results" / "pool_n19" / t
        if not d.is_dir():
            continue
        sents, lenses = [], []
        for f in sorted(d.glob("s4c*.md")):
            if ".skel" in f.name or ".meta" in f.name:
                continue
            txt = f.read_text(encoding="utf-8-sig")
            ss = K.split_sents(txt)
            if len(ss) < 3:
                continue
            sents.append(len(ss))
            L = [len(K.hz(s)) for s in ss if len(K.hz(s)) > 0]
            if L:
                lenses.append(st.mean(L))
        if sents:
            out.append((t, len(sents), st.mean(sents), st.mean(lenses),
                        st.stdev(sents) if len(sents) > 1 else 0.0))
    return out


def rates(rows, F):
    g = c = s = 0
    for r in rows:
        d = dict(zip(F, r))
        a = 600 <= d["len"] <= 900
        b = a and d["C3"] == 0
        cc = b and LO <= d["O3c"] <= HI
        g += a
        c += b
        s += cc
    n = len(rows)
    return 100 * g / n, 100 * c / n, 100 * s / n, n


def main() -> int:
    exp = json.loads((ROOT / "results" / "qa_arm_features.json").read_text(encoding="utf-8"))
    F = exp["fields"]

    pool = {}
    for t, v in exp["arms"].items():
        m = v["meta"]
        if m.get("scene_file") == 4 and isinstance(m.get("fill"), str):
            pool.setdefault(m["fill"], []).extend(v["rows"])

    print("=== 场景 4 各长度杠杆（锚=A；句数/句长由池内文件实测）===")
    print("%-14s %6s %6s %7s %7s %7s %7s %7s"
          % ("口径", "臂", "篇", "句数", "句长", "长度门%", "干净稿%", "严格%"))
    base = None
    info = {}
    for label, fill in ROLES:
        ss = sent_stats(fill)
        if not ss:
            print("%-14s （导出无此配置或无文件）" % label)
            continue
        n_doc = sum(x[1] for x in ss)
        sents = sum(x[1] * x[2] for x in ss) / n_doc
        lens = sum(x[1] * x[3] for x in ss) / n_doc
        wvar = sum(x[1] * (x[4] ** 2) for x in ss) / n_doc
        g, c, s, n = rates(pool[fill], F)
        info[label] = dict(n=n, sents=sents, sent_sd=math.sqrt(max(0.0, wvar)),
                           sent_len=lens, gate=g, clean=c, strict=s)
        if label == "基线 E":
            base = info[label]
        print("%-14s %6d %6d %7.2f %7.2f %7.1f %7.1f %7.1f"
              % (label, len(ss), n_doc, sents, lens, g, c, s))

    if not base:
        print("缺基线，退出")
        return 1

    print("\n=== 逐杠杆 Δ / MDE / z（vs 基线 E）===")
    print("%-14s %-16s %8s %8s %6s %s" % ("杠杆", "端点", "Δ(pp)", "MDE(pp)", "z", "判决"))
    for label in info:
        if label == "基线 E":
            continue
        d = info[label]
        # 操纵检验：句数
        dsn = d["sents"] - base["sents"]
        mde_sn = 2.8 * math.sqrt(base["sent_sd"] ** 2 / base["n"] + d["sent_sd"] ** 2 / d["n"])
        manip = abs(dsn) > mde_sn
        print("%-14s %-16s %+8.2f %8.2f %6.2f %s"
              % (label, "句数(操纵检验)", dsn, mde_sn, abs(dsn) / mde_sn,
                 "✅ 动了" if manip else "❌ 未证明动了（空指令）"))
        for ep, nm in (("gate", "长度门"), ("clean", "干净稿"), ("strict", "严格")):
            dd = d[ep] - base[ep]
            mde = prop_mde(base[ep] / 100, base["n"], d[ep] / 100, d["n"])
            z = abs(dd) / mde if mde else 0.0
            verdict = ("✅ 抬升" if dd > 0 else "❌ 下降") if z > 1 else "未能证明"
            if not manip:
                verdict += "（空指令）"
            print("%-14s %-16s %+8.2f %8.2f %6.2f %s" % ("", nm, dd, mde, z, verdict))

    print("\n注：句数 MDE 用实测逐篇 SD（按臂加权方差）；比例 MDE 已换算为 pp；判据见 `plans/373` §四。")
    out = ROOT / "results" / "qa_p7_levers.json"
    out.write_text(json.dumps(info, ensure_ascii=False, indent=1), encoding="utf-8")
    print("已写 %s" % out.relative_to(ROOT))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
