# -*- coding: utf-8 -*-
"""`plans/957`（**0 calls**）：`_r2d` 全篇改写九算子副作用审计（A）+ SD–μ 律合并拟合（B）。

A：两格 82 对同篇「原稿 vs `_r2d`」，**两侧同走** `scrub(AD.pipe(raw))[0]` 再算算子；
   每条报配对均值 Δ、配对 MDE、是否超 MDE、精确双侧符号检验 p。
B：从磁盘按四种口径重算**格级**（n=60）(μ, SD) 点，合并拟合比例式与加性式，
   判加性截距是否非零（|a|/SE ≥ 2 ⇒ `A593` 比例式作废、`A604` 的 MDE 地板成立）。

用法：python -X utf8 code/qa_audit957.py
"""
from __future__ import annotations

import json
import math
import os
import statistics as st
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import qa_adaptive as AD                       # noqa: E402
import qa_v5_lexical as LEX                    # noqa: E402
from band_twoside import feat as bfeat          # noqa: E402
from qa_banscrub import scrub                   # noqa: E402
from qa_widen_ban939 import delivery            # noqa: E402
from qa_widen_ban937 import measure             # noqa: E402

AD.CAP[0] = 60
POOL = os.path.join(ROOT, "results", "pool_n19")
TAB = os.path.join(ROOT, "results", "qa_table954.json")
OUT = os.path.join(ROOT, "results", "qa_audit957.json")
CELLS = ["a_m2_p3m2", "a_m2_p3m3"]
ALL = ["a_mat2_p1", "a_m2_p1m2", "a_m2_p1m3", "a_mat2_p2", "a_m2_p2m2",
       "a_m2_p2m3", "a_mat2_p3", "a_m2_p3m2", "a_m2_p3m3"]
NUM = [("cliche", "↓"), ("TTR_chars", "↑"), ("TTR_bigram", "↑"),
       ("quad_rep", "↓"), ("head_share", "↓"), ("func", "中性"), ("qe", "中性")]
DIRS = {"cliche", "TTR_chars", "TTR_bigram", "quad_rep", "head_share"}


def rd(p):
    return open(p, encoding="utf-8-sig").read().strip()


def ok(p):
    return os.path.exists(p) and os.path.getsize(p) > 200


def norm(raw):
    return scrub(AD.pipe(raw))[0]


def rich(raw):
    """同一归一路径上的全部算子（两侧必须都走这里 —— A596/A598 教训）。"""
    t = norm(raw)
    f, b, m = LEX.feats(t), bfeat(t), measure(t)
    d = dict(f)
    d.update(C3=b["C3"], O3c=b["O3c"], cjk=m["cjk"], win=m["win"],
             c3ok=(b["C3"] == 0), inband=(39.13 <= b["O3c"] <= 78.26),
             ok764=(764 <= m["cjk"] <= 900))
    d["cliche"] = delivery(raw)["cliche"]        # 交付口径套话（与九格表完全同源）
    return d


def sign_p(up, down):
    """精确双侧符号检验（忽略相等项）。"""
    n, k = up + down, min(up, down)
    if n == 0:
        return 1.0
    tail = sum(math.comb(n, i) for i in range(0, k + 1)) * (0.5 ** n)
    return min(1.0, 2.0 * tail)


def pstats(old, new):
    d = [n - o for o, n in zip(old, new)]
    n = len(d)
    sd = st.stdev(d) if n > 1 else 0.0
    mean = st.mean(d) if n else 0.0
    up = sum(1 for x in d if x > 0)
    down = sum(1 for x in d if x < 0)
    return dict(n=n, old=round(st.mean(old), 4), new=round(st.mean(new), 4),
                d=round(mean, 4), sd=round(sd, 4),
                mde=round(2.8 * sd / (n ** 0.5), 4) if n else 0.0,
                up=up, down=down, p=round(sign_p(up, down), 6))


def fit(pts):
    n = len(pts)
    mx = st.mean(p[0] for p in pts)
    my = st.mean(p[1] for p in pts)
    Sxy = sum((x - mx) * (y - my) for x, y in pts)
    Sxx = sum((x - mx) ** 2 for x, _ in pts)
    Syy = sum((y - my) ** 2 for _, y in pts)
    b = Sxy / Sxx
    a = my - b * mx
    res = [y - (a + b * x) for x, y in pts]
    rss_a = sum(r * r for r in res)
    s2 = rss_a / (n - 2)
    se_a = (s2 * (1.0 / n + mx * mx / Sxx)) ** 0.5
    r_a = Sxy / ((Sxx * Syy) ** 0.5)
    k = [sum(x * y for x, y in pts) / sum(x * x for x, _ in pts)]      # 比例式（过原点）
    rss_p = sum((y - k[0] * x) ** 2 for x, y in pts)
    r_p = Sxy / ((Sxx * Syy) ** 0.5)

    def aic(rss, kk):
        return n * math.log(rss / n) + 2 * kk
    return dict(n=n, a=round(a, 4), b=round(b, 4), se_a=round(se_a, 4),
                t_a=round(a / se_a, 3) if se_a else 0.0, r=round(r_a, 4),
                rmse_add=round((rss_a / n) ** 0.5, 4), k_prop=round(k[0], 4),
                rmse_prop=round((rss_p / n) ** 0.5, 4),
                aic_add=round(aic(rss_a, 2), 2), aic_prop=round(aic(rss_p, 1), 2),
                mu_min=round(min(x for x, _ in pts), 3), mu_max=round(max(x for x, _ in pts), 3),
                mde_floor=round(2.8 * (2.0 / 60.0) ** 0.5 * a, 4))


def main():
    out = {}
    print("=" * 104)
    print("A · `_r2d` 同篇配对九算子审计（两侧同走 scrub(pipe(·))[0]）")
    rows, w0 = [], True
    tab = json.load(open(TAB, encoding="utf-8"))
    for tag in CELLS:
        d = os.path.join(POOL, tag)
        old, new = [], []
        for kk in range(1, 61):
            f1, f3 = os.path.join(d, "m%02d.md" % kk), os.path.join(d, "m%02d_r2d.md" % kk)
            if ok(f1) and ok(f3):
                old.append(rich(rd(f1)))
                new.append(rich(rd(f3)))
        # W0 = 格级自检：按最终优先级（_r2d > _r2c > _lay > 原稿）复算**全 60 篇**的 μ，
        #      与 954 表比（配对的 82 篇只是子集，不能当格级读数比 —— 见 957 执行前补记）
        cell = []
        for kk in range(1, 61):
            base = os.path.join(d, "m%02d.md" % kk)
            if not ok(base):
                continue
            pick = base
            for suf in ("_r2d", "_r2c", "_lay", "_r2"):
                f = os.path.join(d, "m%02d%s.md" % (kk, suf))
                if ok(f):
                    pick = f
                    break
            cell.append(delivery(rd(pick))["cliche"])
        mu = st.mean(cell)
        dev = abs(mu - tab[tag]["mu"])
        w0 = w0 and dev <= 0.05
        print("  %s 配对 n=%d ｜ 格级（全 %d 篇，最终优先级）μ=%.3f vs 954 表 %.3f（|Δ| %.4f）%s" %
              (tag, len(new), len(cell), mu, tab[tag]["mu"], dev, "✅" if dev <= 0.05 else "❌"))
        rows.append((tag, old, new))
    out["W0"] = w0
    print("-" * 104)
    print("%-12s %3s %9s %9s %9s %8s %6s %-22s" %
          ("算子", "向", "原稿", "_r2d", "Δ", "配对MDE", "p", "判定"))
    bad = []
    for name, arrow in NUM:
        o = [r[name] for _, old, new in rows for r in old]
        nw = [r[name] for _, old, new in rows for r in new]
        s = pstats(o, nw)
        worse = (arrow == "↓" and s["d"] > 0) or (arrow == "↑" and s["d"] < 0)
        if name not in DIRS:
            jd = "中性（不判方向）"
        elif not worse:
            jd = "不劣化（方向为优或持平）"
        elif abs(s["d"]) > s["mde"]:
            jd = "**劣化且超配对 MDE**"
            bad.append(name)
        else:
            jd = "方向劣化但在 MDE 内（未能证明）"
        print("%-12s %3s %9.4f %9.4f %9.4f %8.4f %6.4f %s" %
              (name, arrow, s["old"], s["new"], s["d"], s["mde"], s["p"], jd))
        out.setdefault("num", {})[name] = dict(arrow=arrow, **s, verdict=jd)
    print("-" * 104)
    gates = [("C3==0 比例", "c3ok"), ("O3c 落带比例", "inband"), ("764-900 合规比例", "ok764")]
    gate_r = {}
    for nm, key in gates:
        o = [1.0 * r[key] for _, old, new in rows for r in old]
        nw = [1.0 * r[key] for _, old, new in rows for r in new]
        s = pstats(o, nw)
        s["old"], s["new"] = 100 * s["old"], 100 * s["new"]
        s["d"] = 100 * s["d"]
        s["mde"] = 100 * s["mde"]
        print("%-16s %6.1f%% → %6.1f%%  Δ %+.2fpp（配对 MDE %.2fpp，p %.4f，翻转 升%d/降%d/平%d）" %
              (nm, s["old"], s["new"], s["d"], s["mde"], s["p"],
               s["up"], s["down"], s["n"] - s["up"] - s["down"]))
        gate_r[nm] = s
    out["gates"] = gate_r
    W1 = len(bad) == 0
    W2 = gate_r["C3==0 比例"]["d"] >= 0
    W3 = gate_r["O3c 落带比例"]["d"] >= -2.0
    W4 = gate_r["764-900 合规比例"]["d"] >= -2.0
    print("-" * 104)
    print("W0 %s ｜ W1 劣化且超 MDE 的算子数 = %d %s%s ｜ W2 %s ｜ W3 %s ｜ W4 %s" %
          ("✅" if w0 else "❌", len(bad), "✅" if W1 else "❌",
           ("（点名：%s）" % "、".join(bad)) if bad else "",
           "✅" if W2 else "❌", "✅" if W3 else "❌", "✅" if W4 else "❌"))
    out["W1"], out["W2"], out["W3"], out["W4"], out["bad"] = W1, W2, W3, W4, bad

    print("\n" + "=" * 104)
    print("B · SD–μ 律合并拟合（格级 n=60 点，四口径重算，0 calls）")
    pts, seen, plabel = [], set(), []
    for tag in ALL:
        d = os.path.join(POOL, tag)
        for ver, pri in (("原稿", []), ("_r2", ["_r2"]), ("_r2c", ["_r2c", "_r2"]),
                         ("最终", ["_r2d", "_r2c", "_lay", "_r2"])):
            ms = []
            for kk in range(1, 61):
                base = os.path.join(d, "m%02d.md" % kk)
                if not ok(base):
                    continue
                pick = base
                for suf in pri:
                    f = os.path.join(d, "m%02d%s.md" % (kk, suf))
                    if ok(f):
                        pick = f
                        break
                ms.append(delivery(rd(pick))["cliche"])
            if len(ms) < 30:
                continue
            mu, sd = st.mean(ms), st.stdev(ms)
            key = (round(mu, 3), round(sd, 3))
            if key in seen:
                continue
            seen.add(key)
            pts.append((mu, sd))
            plabel.append("%s|%s" % (tag, ver))
            print("   %-12s %-4s n=%d μ %7.3f SD %7.3f  SD/μ %.2f" % (tag, ver, len(ms), mu, sd, sd / mu))
    F = fit(pts)
    print("-" * 104)
    print("合并 %d 点，μ 覆盖 %.3f–%.3f" % (F["n"], F["mu_min"], F["mu_max"]))
    print("  比例式（`A593`）：SD = %.3f·μ  RMSE %.4f  AIC %.1f" % (F["k_prop"], F["rmse_prop"], F["aic_prop"]))
    print("  加性式（`A604`）：SD = %.3f + %.3f·μ（r %.3f）RMSE %.4f  AIC %.1f" %
          (F["a"], F["b"], F["r"], F["rmse_add"], F["aic_add"]))
    print("  截距检验：a = %.3f，SE %.3f ⇒ **|a|/SE = %.2f**（W5 阈 ≥2）⇒ %s" %
          (F["a"], F["se_a"], abs(F["t_a"]),
           "**加性项非零 ⇒ `A593` 比例式作废、MDE 硬地板 = %.3f 成立**" % F["mde_floor"]
           if abs(F["t_a"]) >= 2 else "**加性项未能证明非零 ⇒ `A604` 的 MDE 地板降级为未证明**"))
    W5 = abs(F["t_a"]) >= 2
    F["pts"] = [[round(x, 3), round(y, 3), plabel[i]] for i, (x, y) in enumerate(pts)]
    out["fit"] = F
    out["W5"] = W5
    out["pass_A"] = bool(w0 and W1 and W2 and W3 and W4)
    if w0 and W1 and W2 and W3 and W4:
        jd_a = "✅ 全部通过 ⇒ 可写「`_r2d` 在九个机器算子上无测得副作用」，取稿优先级保留 `_r2d` 优先"
    elif not W1:
        jd_a = "❌ W1 不成立 ⇒ **点名算子（%s）**，`_r2d` 降回 `_r2c` 之后，且交付措辞必须加注代价" % ("、".join(bad) or "无")
    else:
        miss = [n for n, f in (("W2", W2), ("W3", W3), ("W4", W4)) if not f]
        jd_a = ("⚠️ W1 成立但门控项 %s 未达 ⇒ 按冻结总判第三支：**只降级、不改措辞、另开批查因**"
                "（注：`_r2c` 与 `_r2d` 两集合互斥 ⇒ 降级是 **no-op**，九格表不变）" % "、".join(miss))
    print("\n总判：A 部分 %s ｜ B 部分 W5 %s" % (jd_a, "✅ 加性项非零" if W5 else "❌ 未能证明"))
    sys.path.insert(0, os.path.join(ROOT, "code"))
    from qa_truthguard import save_json                    # A617 写前守卫
    save_json(OUT, out)
    print("→ results/qa_audit957.json")


if __name__ == "__main__":
    main()
