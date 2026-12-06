# -*- coding: utf-8 -*-
"""B 线 P4 换人类参考：R1 = 117 个中段窗口（`378`），R2 = `H` 的 40 条开篇锚段（`379`）。

先复现 `H`（中位数），再对两种参考各算一遍「跨场景 AUC 方向」，看判决是否随参考改变。

用法：python -X utf8 code/qa_p4_ref_switch.py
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

import band_twoside as BS        # noqa: E402
import cohesion as K             # noqa: E402
import h_band_lead as HB         # noqa: E402
import build_pool_specs as BPS   # noqa: E402

AXES = ["O3c", "O3", "S1", "C2", "C", "Bc", "ci"]
FRACS = [0.15, 0.30, 0.45, 0.60, 0.75]
WIN = 800
MAX_WORKS = 8


def windows(text):
    ss = K.split_sents(text)
    lens = [len(K.hz(s)) for s in ss]
    total = sum(lens)
    if total <= 0:
        return []
    targets = [int(total * f) for f in FRACS]
    out, cum, ti, i = [], 0, 0, 0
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


def window_feats():
    rows = []
    for name in HB.PEERS:
        kind, root = HB.PEERS[name]
        pairs = HB.load_files(root) if kind == "files" else HB.load_sections(root)
        for t in [t for _, t in pairs if len(K.hz(t)) >= 600][:MAX_WORKS]:
            for w in windows(t):
                rows.append(BS.feat(w))
    return rows


def auc_ci(gen, hum, ax):
    g = sorted(d[ax] for d in gen)
    h = sorted(d[ax] for d in hum)
    ng, nh = len(g), len(h)
    allv = sorted([(v, 0) for v in g] + [(v, 1) for v in h])
    ranks = [0.0] * len(allv)
    i = 0
    while i < len(allv):
        j = i
        while j + 1 < len(allv) and allv[j + 1][0] == allv[i][0]:
            j += 1
        r = (i + j) / 2.0 + 1.0
        for k in range(i, j + 1):
            ranks[k] = r
        i = j + 1
    rg = sum(r for r, (_, lab) in zip(ranks, allv) if lab == 0)
    a = (rg - ng * (ng + 1) / 2.0) / (ng * nh)
    q1 = a / (2 - a)
    q2 = 2 * a * a / (1 + a)
    se = math.sqrt((a * (1 - a) + (ng - 1) * (q1 - a * a) + (nh - 1) * (q2 - a * a)) / (ng * nh))
    return a, (a - 1.96 * se, a + 1.96 * se)


def verdict(auc, ci, scenes):
    up = [s for s in scenes if auc[s] > 0.5]
    dn = [s for s in scenes if auc[s] < 0.5]
    sig_up = [s for s in up if not (ci[s][0] <= 0.5 <= ci[s][1])]
    sig_dn = [s for s in dn if not (ci[s][0] <= 0.5 <= ci[s][1])]
    if sig_up and sig_dn:
        return "不可迁移"
    if not up or not dn:
        return "可迁移" if len(sig_up) + len(sig_dn) >= 3 else "未能证明（同侧但显著<3）"
    return "未能证明（跨0.5仅一侧显著）"


def main() -> int:
    print("=== 一致性检查：40 条锚段的中位数 vs H ===")
    anch = BPS.human_anchors(40)
    A2 = [BS.feat(t) for t in anch]
    hmed = {ax: st.median([d[ax] for d in A2]) for ax in AXES}
    ok = True
    for ax in AXES:
        d = hmed[ax] - BS.H[ax]
        flag = "" if abs(d) <= 0.5 else ("  ← 与 H 不符" if ax != "O3c" else "  （O3c 已知例外）")
        if abs(d) > 0.5 and ax != "O3c":
            ok = False
        print("  %-5s 锚段中位 %8.2f  H %8.2f  Δ %+7.2f%s" % (ax, hmed[ax], BS.H[ax], d, flag))
    print("  锚段数 %d" % len(anch))

    W = window_feats()
    j = json.loads((ROOT / "results" / "qa_arm_features.json").read_text(encoding="utf-8"))
    F = j["fields"]
    byscene = {}
    for t, v in j["arms"].items():
        sc = v["meta"].get("scene_file")
        if not isinstance(sc, int) or len(v["rows"]) < 60:
            continue
        byscene.setdefault(sc, []).extend(dict(zip(F, r)) for r in v["rows"])
    scenes = sorted(byscene)
    print("\n人类：R1 中段窗口 %d、R2 开篇锚段 %d；生成场景 %s" % (len(W), len(A2), scenes))

    refs = {"R1_中段窗口": W, "R2_开篇锚段": A2}
    res = {}
    for rn, H in refs.items():
        print("\n=== %s ===" % rn)
        print("%-5s %s  判决" % ("轴", "".join("  场景%d [CI]" % s for s in scenes)))
        for ax in AXES:
            auc, ci = {}, {}
            for s in scenes:
                auc[s], ci[s] = auc_ci(byscene[s], H, ax)
            res[(rn, ax)] = (auc, ci, verdict(auc, ci, scenes))
            print("%-5s %s  %s" % (ax, "".join("  %.3f[%.2f,%.2f]" % (auc[s], *ci[s]) for s in scenes),
                                   res[(rn, ax)][2]))

    print("\n=== J0：参考依赖性 ===")
    dep = []
    for ax in AXES:
        v1 = res[("R1_中段窗口", ax)][2]
        v2 = res[("R2_开篇锚段", ax)][2]
        if (v1 == "不可迁移") != (v2 == "不可迁移"):
            dep.append(ax)
        print("  %-5s R1=%-22s R2=%-22s %s" % (ax, v1, v2, "← 判决不同" if (v1 == "不可迁移") != (v2 == "不可迁移") else ""))
    print("  ⇒ %s" % ("存在参考依赖的轴：%s" % dep if dep else "判决对参考稳健"))

    out = ROOT / "results" / "qa_p4_ref_switch.json"
    out.write_text(json.dumps({"%s|%s" % (rn, ax): {"auc": res[(rn, ax)][0], "verdict": res[(rn, ax)][2]}
                               for rn in refs for ax in AXES} | {"dependent_axes": dep},
                              ensure_ascii=False, indent=1), encoding="utf-8")
    print("\n已写 results/qa_p4_ref_switch.json")
    return 0 if ok else 2


if __name__ == "__main__":
    raise SystemExit(main())
