# -*- coding: utf-8 -*-
"""B 线 P4：跨场景判别方向迁移（`plans/378` 执行脚本，零调用）。

人类侧 = 40 条锚文本的中段窗口（同 `plans/368` 窗口），逐窗口 `BS.feat`；
生成侧 = 导出里各场景 n>=60 的臂合并。
AUC = P(生成 > 人类)，Mann–Whitney 秩法；CI 用 Hanley–McNeil 近似。

用法：python -X utf8 code/qa_p4_scene_transfer.py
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

import band_twoside as BS   # noqa: E402
import cohesion as K        # noqa: E402
import h_band_lead as HB    # noqa: E402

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


def human_feats():
    rows = []
    for name in HB.PEERS:
        kind, root = HB.PEERS[name]
        pairs = HB.load_files(root) if kind == "files" else HB.load_sections(root)
        ts = [t for _, t in pairs if len(K.hz(t)) >= 600]
        for t in ts[:MAX_WORKS]:
            for w in windows(t):
                rows.append(BS.feat(w))
    return rows


def auc_ci(gen, hum, ax):
    g = sorted(d[ax] for d in gen)
    h = sorted(d[ax] for d in hum)
    ng, nh = len(g), len(h)
    # 秩和法：AUC = (sum of ranks of g - ng(ng+1)/2) / (ng*nh)，并列取平均秩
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
    u = rg - ng * (ng + 1) / 2.0
    a = u / (ng * nh)
    q1 = a / (2 - a)
    q2 = 2 * a * a / (1 + a)
    se = math.sqrt((a * (1 - a) + (ng - 1) * (q1 - a * a) + (nh - 1) * (q2 - a * a)) / (ng * nh))
    return a, (a - 1.96 * se, a + 1.96 * se)


def main() -> int:
    hum = human_feats()
    print("人类窗口 n=%d" % len(hum))
    j = json.loads((ROOT / "results" / "qa_arm_features.json").read_text(encoding="utf-8"))
    F = j["fields"]
    byscene = {}
    for t, v in j["arms"].items():
        sc = v["meta"].get("scene_file")
        if not isinstance(sc, int) or len(v["rows"]) < 60:
            continue
        byscene.setdefault(sc, []).extend(dict(zip(F, r)) for r in v["rows"])
    print("场景：", {k: len(v) for k, v in sorted(byscene.items())})

    res = {}
    print("\n%-5s %s" % ("轴", "".join("  场景%d AUC [CI]            " % s for s in sorted(byscene))))
    for ax in AXES:
        line = "%-5s" % ax
        for s in sorted(byscene):
            a, (lo, hi) = auc_ci(byscene[s], hum, ax)
            res[(ax, s)] = (a, lo, hi)
            line += "  %.3f [%.2f,%.2f]%s" % (a, lo, hi, " " if lo <= 0.5 <= hi else "*")
        print(line)

    print("\n=== 各场景 vs 人类的轴中位数（中位数口径）===")
    hmed = {ax: st.median([d[ax] for d in hum]) for ax in AXES}
    print("%-5s %9s %s" % ("轴", "人类", "".join("  场景%d" % s for s in sorted(byscene))))
    for ax in AXES:
        print("%-5s %9.2f %s" % (ax, hmed[ax],
              "".join("%8.1f" % st.median([d[ax] for d in byscene[s]]) for s in sorted(byscene))))
    print("\n=== J1：方向迁移判决 ===")
    for ax in AXES:
        aucs = {s: res[(ax, s)][0] for s in sorted(byscene)}
        sig = {s: not (res[(ax, s)][1] <= 0.5 <= res[(ax, s)][2]) for s in aucs}
        up = [s for s, a in aucs.items() if a > 0.5]
        dn = [s for s, a in aucs.items() if a < 0.5]
        sig_up = [s for s in up if sig[s]]
        sig_dn = [s for s in dn if sig[s]]
        if sig_up and sig_dn:
            verdict = "不可迁移（两侧都有显著场景）"
        elif not up or not dn:
            verdict = ("可迁移" if len(sig_up) + len(sig_dn) >= 3
                       else "未能证明（同侧但显著场景<3）")
        else:
            verdict = "未能证明（跨 0.5 但仅一侧显著）"
        spread = max(aucs.values()) - min(aucs.values())
        tag = "；J2 强度极差 %.3f%s" % (spread, " >0.10 强度大幅变化" if spread > 0.10 else "")
        print("  %-5s 上%s 下%s 显著上%s 显著下%s ⇒ %s%s"
              % (ax, sorted(up), sorted(dn), sorted(sig_up), sorted(sig_dn), verdict, tag))

    out = ROOT / "results" / "qa_p4_scene_transfer.json"
    out.write_text(json.dumps({"n_human": len(hum),
                               "auc": {"%s|%d" % k: v for k, v in res.items()},
                               "n_by_scene": {str(k): len(v) for k, v in byscene.items()}},
                              ensure_ascii=False, indent=1), encoding="utf-8")
    print("\n已写 results/qa_p4_scene_transfer.json")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
