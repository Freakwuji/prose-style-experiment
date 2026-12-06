# -*- coding: utf-8 -*-
"""用中位数口径重做 `plans/368`（作者异质）与 `plans/370`（锚敏感性）（`plans/375` 执行脚本，零调用）

用法：python -X utf8 code/qa_median_recheck.py
"""
from __future__ import annotations

import json
import statistics as st
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import band_twoside as BS           # noqa: E402
import cohesion as K                # noqa: E402
import h_band_lead as HB            # noqa: E402
import qa_anchor_sensitivity as AS  # noqa: E402

AXES = ["O3c", "O3", "S1", "C2", "C", "Bc", "ci"]
FRACS = [0.15, 0.30, 0.45, 0.60, 0.75]
WIN = 800
MAX_WORKS = 8


def windows(text):
    """与 `plans/368` 同形：5 个位于 FRACS 处、约 WIN 汉字的中段窗口。"""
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


def author_texts(name):
    kind, root = HB.PEERS[name]
    pairs = HB.load_files(root) if kind == "files" else HB.load_sections(root)
    ts = [t for _, t in pairs if len(K.hz(t)) >= 600]
    return ts[:MAX_WORKS]


def main() -> int:
    print("=== C1：作者异质（中位数定位置、SD 定尺度；口径见 plans/375 §二）===")
    per = {}
    for name in HB.PEERS:
        vals = {a: [] for a in AXES}
        for t in author_texts(name):
            for w in windows(t):
                f = BS.feat(w)
                for a in AXES:
                    vals[a].append(f[a])
        nwin = len(vals["O3c"])
        med = {a: st.median(vals[a]) for a in AXES}
        sds = {}
        for a in AXES:
            v = vals[a]
            sd = st.stdev(v) if len(v) > 1 else 0.0
            sds[a] = 1.96 * 1.253 * sd / (len(v) ** 0.5)   # 中位数的 95%CI 半宽
        per[name] = dict(med=med, mean={a: st.mean(vals[a]) for a in AXES}, hw=sds, n=nwin)
        print("  %-4s 窗口 %d" % (name, nwin))

    print("\n%-5s %9s %9s %9s %8s %8s %s" % ("轴", "何夕", "王晋康", "韩松", "极差", "2*hw", "标记"))
    flagged = 0
    for a in AXES:
        vs = [per[n]["med"][a] for n in per]
        spread = max(vs) - min(vs)
        hw = st.mean([per[n]["hw"][a] for n in per])
        flag = spread > 2 * hw
        flagged += flag
        print("%-5s %9.2f %9.2f %9.2f %8.2f %8.2f %s"
              % (a, per["何夕"]["med"][a], per["王晋康"]["med"][a], per["韩松"]["med"][a],
                 spread, 2 * hw, "依赖" if flag else "同质"))
    print("\n依赖轴数 %d/7 ⇒ C1「锚是混合物」%s（判据 ≥4/7）"
          % (flagged, "成立" if flagged >= 4 else "不成立"))

    print("\n--- 均值 vs 中位数（三位作者）---")
    for a in AXES:
        print("%-5s 中位: %s | 均值: %s"
              % (a,
                 " ".join("%7.1f" % per[n]["med"][a] for n in per),
                 " ".join("%7.1f" % per[n]["mean"][a] for n in per)))

    print("\n=== C2：锚敏感性（中位数锚）===")
    exp = json.loads((ROOT / "results" / "qa_arm_features.json").read_text(encoding="utf-8"))
    A = dict(BS.H)
    tot = sum(per[n]["n"] for n in per)
    Bp = {a: sum(per[n]["med"][a] * per[n]["n"] for n in per) / tot for a in AXES}
    anchors = {"A_H": A, "Bp_中位混合": Bp}
    for n in per:
        anchors["Cp_" + n] = per[n]["med"]

    use = {k: v["rows"] for k, v in exp["arms"].items() if len(v["rows"]) >= 60}
    rates = {nm: {k: AS.strict_v1(rows, an) for k, rows in use.items()} for nm, an in anchors.items()}
    verdict = False
    for nm in anchors:
        if nm == "A_H":
            continue
        rho = AS.spearman(rates["A_H"], rates[nm])
        if rho < 0.80:
            verdict = True
        print("  %-12s rho=%6.3f  %s" % (nm, rho, "FLAG rho<0.80" if rho < 0.80 else "ok"))
    meanA = sum(rates["A_H"].values()) / len(use)
    shift = sum(rates["Bp_中位混合"].values()) / len(use) - meanA
    print("  Bp-A 严格率整体位移 %+.2f pp（均值版 +3.59 pp）" % (100 * shift))
    print("  ⇒ C2「排名对锚敏感」%s" % ("成立" if verdict else "不成立"))

    out = ROOT / "results" / "qa_median_recheck.json"
    out.write_text(json.dumps(dict(per_author=per, flagged=flagged,
                                   sensitivity="sensitive" if verdict else "robust",
                                   bp_minus_a_pp=100 * shift), ensure_ascii=False, indent=1),
                   encoding="utf-8")
    print("\n已写 %s" % out.relative_to(ROOT))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
