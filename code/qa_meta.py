# -*- coding: utf-8 -*-
"""qa_meta —— 跨批 meta 分析（把若干"同批内差值"合成一个估计）。

为什么需要它：A 线的每一次同窗对比都是 **批内** 差值（漂移在两臂间是共模的），
但单批 n=120 的率判据只能检出 ≥17pp（`plans/289`）。把**多批的批内差值**按逆方差加权合并，
能在**不新增任何调用**的前提下，把可检出量级压到 10–12pp，并给出异质性（I²）。

只读：从 `results/pool_n19/<tag>/s*c*.md` 直接算，不写池、不调 API。
输出写到 `results/qa_meta_<name>.json`（A 线写范围内）。

用法：
  python -X utf8 code/qa_meta.py --name clean_s1_state ^
      --pair "P15:a_p15_s1_nodense:a_p15_s1_base" ^
      --pair "P20:a_p20_s1_nodense:a_p20_s1_base"
"""
from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import qa_metrics as Q  # noqa: E402


def rate(rows: list[dict], kind: str) -> tuple[int, int]:
    """返回 (命中数, n)。kind: gate / clean / zeroC3。"""
    if kind == "gate":
        k = sum(1 for r in rows if Q.len_ok(r))
    elif kind == "clean":
        k = sum(1 for r in rows if Q.len_ok(r) and r["C3"] == 0)
    elif kind == "zeroC3":
        k = sum(1 for r in rows if r["C3"] == 0)
    else:
        raise ValueError(kind)
    return k, len(rows)


AXES = ("O3c", "O3", "S1", "C2", "C3", "C", "Bc", "ci", "len")


def contrast_mean(tag_a: str, tag_b: str, axis: str) -> dict:
    """均值差（处理 − 对照），SE 用两臂样本方差。用于 O3c/ci/S1/C 等连续轴。"""
    ra, rb = Q.load(tag_a), Q.load(tag_b)
    xa = [r[axis] for r in ra]
    xb = [r[axis] for r in rb]
    na, nb = len(xa), len(xb)
    ma = sum(xa) / na
    mb = sum(xb) / nb
    va = sum((x - ma) ** 2 for x in xa) / (na - 1)
    vb = sum((x - mb) ** 2 for x in xb) / (nb - 1)
    d = ma - mb
    se = math.sqrt(va / na + vb / nb)
    return {"a": tag_a, "b": tag_b, "n_a": na, "n_b": nb,
            "p_a": ma, "p_b": mb, "delta": d, "se": se,
            "ci": (d - 1.96 * se, d + 1.96 * se),
            "z": d / se if se else 0.0}


def contrast(tag_a: str, tag_b: str, kind: str) -> dict:
    ra, rb = Q.load(tag_a), Q.load(tag_b)
    ka, na = rate(ra, kind)
    kb, nb = rate(rb, kind)
    pa, pb = ka / na, kb / nb
    d = pa - pb
    se = math.sqrt(pa * (1 - pa) / na + pb * (1 - pb) / nb)
    return {"a": tag_a, "b": tag_b, "n_a": na, "n_b": nb,
            "p_a": pa, "p_b": pb, "delta": d, "se": se,
            "ci": (d - 1.96 * se, d + 1.96 * se),
            "z": d / se if se else 0.0}


def pool(items: list[dict]) -> dict:
    """固定效应 + DerSimonian-Laird 随机效应。"""
    w = [1.0 / (it["se"] ** 2) for it in items]
    sw = sum(w)
    fe = sum(wi * it["delta"] for wi, it in zip(w, items)) / sw
    se_fe = math.sqrt(1.0 / sw)
    q = sum(wi * (it["delta"] - fe) ** 2 for wi, it in zip(w, items))
    df = len(items) - 1
    c = sw - sum(wi ** 2 for wi in w) / sw if len(items) > 1 else 0.0
    tau2 = max(0.0, (q - df) / c) if c > 0 else 0.0
    i2 = max(0.0, (q - df) / q) * 100 if q > 0 else 0.0
    wr = [1.0 / (it["se"] ** 2 + tau2) for it in items]
    swr = sum(wr)
    re = sum(wi * it["delta"] for wi, it in zip(wr, items)) / swr
    se_re = math.sqrt(1.0 / swr)
    return {"k": len(items), "fe": fe, "se_fe": se_fe,
            "fe_ci": (fe - 1.96 * se_fe, fe + 1.96 * se_fe),
            "re": re, "se_re": se_re,
            "re_ci": (re - 1.96 * se_re, re + 1.96 * se_re),
            "Q": q, "df": df, "tau2": tau2, "I2": i2,
            "weights_re": [round(wi / swr, 3) for wi in wr]}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--name", required=True)
    ap.add_argument("--pair", action="append", required=True,
                    help="标签:处理臂:对照臂（处理 − 对照）")
    ap.add_argument("--kind", action="append", default=None,
                    help="gate / clean / zeroC3，可重复；默认三者都算")
    a = ap.parse_args()

    pairs = []
    for p in a.pair:
        parts = p.split(":")
        if len(parts) != 3:
            raise SystemExit("--pair 格式应为 标签:处理臂:对照臂，收到 %r" % p)
        pairs.append(tuple(parts))
    kinds = a.kind or ["gate", "clean", "zeroC3"]

    out: dict = {}
    for kind in kinds:
        if kind.startswith("axis:"):
            axis = kind.split(":", 1)[1]
            if axis not in AXES:
                raise SystemExit("未知轴 %r；可选 %s" % (axis, ", ".join(AXES)))
            items = [dict(label=lb, **contrast_mean(ta, tb, axis)) for lb, ta, tb in pairs]
            unit = ""
        else:
            items = [dict(label=lb, **contrast(ta, tb, kind)) for lb, ta, tb in pairs]
            unit = "pp"
        p = pool(items) if len(items) > 1 else None
        out[kind] = {"items": items, "pooled": p}
        print("=== %s ===" % kind)
        for it in items:
            if unit:  # 率：×100 显示
                print("  %-4s %5.1f%%(n=%d) vs %5.1f%%(n=%d)  Δ=%+6.1fpp  SE=%4.1f  CI[%+5.1f,%+5.1f]  z=%4.2f"
                      % (it["label"], 100 * it["p_a"], it["n_a"], 100 * it["p_b"], it["n_b"],
                         100 * it["delta"], 100 * it["se"],
                         100 * it["ci"][0], 100 * it["ci"][1], it["z"]))
            else:  # 均值轴
                print("  %-7s %8.2f(n=%d) vs %8.2f(n=%d)  Δ=%+7.2f  SE=%5.2f  CI[%+6.2f,%+6.2f]  z=%4.2f"
                      % (it["label"], it["p_a"], it["n_a"], it["p_b"], it["n_b"],
                         it["delta"], it["se"], it["ci"][0], it["ci"][1], it["z"]))
        if p:
            m = 100.0 if unit else 1.0
            print("  —— 合并 k=%d：固定效应 %+.2f%s CI[%+.2f,%+.2f]；随机效应 %+.2f%s CI[%+.2f,%+.2f]；I²=%.0f%%（tau²=%.6f）"
                  % (p["k"], m * p["fe"], unit, m * p["fe_ci"][0], m * p["fe_ci"][1],
                     m * p["re"], unit, m * p["re_ci"][0], m * p["re_ci"][1], p["I2"], p["tau2"]))
            print("      可检出的 MDE（合并后 SE×2.8）：%.2f%s" % (m * 2.8 * p["se_re"], unit))
        print()

    path = ROOT / "results" / ("qa_meta_%s.json" % a.name)
    path.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8", newline="")
    print("→ %s" % path.relative_to(ROOT))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
