# -*- coding: utf-8 -*-
"""C2 剂量阶梯的**可行性实测**（纯本地，零调用）：四档插回各自动了多少、能用多少篇。

C2（`docs/待批实验清单.md` C 节）要把 C1 的「一个标记」扩成 k / k+1 / k+2 / k+3 四档，
看识破率是否单调。开工前必须先回答两件本地就能答的事，否则 9 600 次是赌：

1. **良率**：每篇要有 ≥ k 个「可插回的触发词位置」。C1 已经证明 36/120 篇连 1 个都没有；
   档位越高可用篇越少 ⇒ 四档的 n 会不等，必须先看数字。
2. **各档剂量与串轴**：ΔC 是否近似线性放大（若是，剂量轴被仪器量子污染，
   「剂量—反应」这个词就说不成）；其余六轴是否仍按住（|Δ/SD| ≤ 0.10）。

器械与 C1 同一个（`code/qq_c1_insert.py` 的 build 逻辑），只把 k 固定成档位值。
用法：python -X utf8 code/qq_c2_doses.py
输出：results/qq_c2_doses.json
"""
from __future__ import annotations

import json
import statistics as st
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import defect_axes as D  # noqa: E402
from batch_stats import feat  # noqa: E402
from defect_axes import hz  # noqa: E402

SRC = ROOT / "results" / "qq_p161_simoff_texts.json"
SDJ = ROOT / "results" / "mainarm_axes.json"
OUT = ROOT / "results" / "qq_c2_doses.json"
AX = ["O3c", "O3", "S1", "C2", "C", "Bc", "ci"]
FILLER = "的了着"


def slots_of(simoff: str, base: str):
    import difflib
    sm = difflib.SequenceMatcher(a=simoff, b=base, autojunk=False)
    return [(i1, base[j1:j2]) for tag, i1, i2, j1, j2 in sm.get_opcodes()
            if tag == "insert" and any(x == base[j1:j2] for x in ("好像", "如同", "仿佛", "宛如", "像"))]


def build_at(simoff: str, picks, fills):
    """在两臂同批删除 need 个虚词后，处理臂插回 picks。返回 (treat, ctrl) 或 None。"""
    need = sum(len(w) for _p, w in picks)
    if len(fills) < need:
        return None
    del_pos = sorted(fills[-need:])

    def drop(t):
        for p in sorted(del_pos, reverse=True):
            t = t[:p] + t[p + 1:]
        return t
    ctrl = drop(simoff)
    treat = ctrl
    shifted = [(p - sum(1 for d in del_pos if d < p), w) for p, w in picks]
    for p, w in sorted(shifted, reverse=True):
        treat = treat[:p] + w + treat[p:]
    return treat, ctrl


def main() -> int:
    tx = json.loads(SRC.read_text(encoding="utf-8"))["texts"]
    sd = json.loads(SDJ.read_text(encoding="utf-8"))["sd_lean6"]
    prepared = {}
    for key in sorted(tx):
        e = tx[key]
        base = (e.get("base") or "").strip()
        off = (e.get("new") or "").strip()
        sl = slots_of(off, base)
        fl = [m.start() for m in __import__("re").finditer("[%s]" % FILLER, off)]
        if sl:
            prepared[key] = {"base": base, "off": off, "slots": sl, "fills": fl,
                             "pair": e.get("pair")}
    rep = {"per_dose": {}, "yield_chain": {k: sum(1 for v in prepared.values()
                                                  if len(v["slots"]) >= k) for k in (1, 2, 3, 4)}}
    print("有可插标记的篇数：%d / %d" % (len(prepared), len(tx)))
    print("各档良率：%s" % rep["yield_chain"])
    for k in (1, 2, 3, 4):
        dC, dlen, six = [], [], {a: [] for a in AX if a != "C"}
        fam = {}
        for key, v in prepared.items():
            if len(v["slots"]) < k:
                continue
            r = build_at(v["off"], v["slots"][:k], v["fills"])
            if r is None:
                continue
            treat, ctrl = r
            a, b = feat(treat), feat(ctrl)
            dC.append(a["C"] - b["C"])
            dlen.append(len(hz(treat)) - len(hz(ctrl)))
            for ax in six:
                six[ax].append(abs(a[ax] - b[ax]) / sd[ax])
            fam.setdefault(v["pair"], []).append(a["C"] - b["C"])
            _ = D  # 保留引用，避免 linter 误删
        if not dC:
            continue
        rep["per_dose"][k] = {
            "n": len(dC), "families": {kk: len(vv) for kk, vv in sorted(fam.items())},
            "dC_median": round(st.median(dC), 4),
            "dC_by_family": {kk: round(st.median(vv), 3) for kk, vv in sorted(fam.items())},
            "six_axis_median_abs_sd": {ax: round(st.median(vs), 3) for ax, vs in six.items()},
            "six_axis_max_abs_sd": {ax: round(max(vs), 3) for ax, vs in six.items()},
            "n_texts_breaching_0p10_sd": sum(1 for i in range(len(dC))
                                             if any(abs(vs[i]) > 0.10 for vs in six.values())),
            "len_max_abs": max(abs(x) for x in dlen),
        }
        print("  k=%d：n=%d 篇｜ΔC 中位 %+.4f/千字｜六轴最大 |Δ/SD| %.3f｜字数差最大 %d 字"
              % (k, len(dC), st.median(dC),
                 max(max(vs) for vs in six.values()), max(abs(x) for x in dlen)))
    line = [rep["per_dose"][k]["dC_median"] for k in sorted(rep["per_dose"])]
    if len(line) >= 2:
        rep["dC_linearity"] = [round(line[i + 1] / line[i], 3) for i in range(len(line) - 1)]
        print("  相邻档 ΔC 比值：%s（≈1 ⇒ 仪器量子主导，剂量轴被污染；≈(k+1)/k ⇒ 近似线性）"
              % rep["dC_linearity"])
    OUT.write_text(json.dumps(rep, ensure_ascii=False, indent=1), encoding="utf-8")
    print("已写 %s" % OUT.name)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
