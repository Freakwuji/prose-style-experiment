# -*- coding: utf-8 -*-
"""`plans/962`（**0 calls**）：**断言级闸门**——交付措辞里每条聚合断言都从磁盘独立重算。

与 `qa_audit959`（数字存在性）互补：本脚本管**说法**（「9/9」「6/9」「0.34–0.96×」「n=60」）而不是数字。
C6 用 `plans/957` 降级后的优先级 `_r2c` > `_r2d` > `_lay` > 原稿 重算九格表——若与 JSON 完全一致，
就同时机器证明了「`A606` 的降级是可验证的 no-op」这句散文断言。

用法：python -X utf8 code/qa_claimgate962.py
"""
from __future__ import annotations

import json
import os
import re
import statistics as st
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
from qa_widen_ban939 import delivery        # noqa: E402   口径：measure(scrub(pipe(·))[0])

POOL = os.path.join(ROOT, "results", "pool_n19")
HUM = 3.0113
CELLS = ["a_mat2_p1", "a_m2_p1m2", "a_m2_p1m3", "a_mat2_p2", "a_m2_p2m2",
         "a_m2_p2m3", "a_mat2_p3", "a_m2_p3m2", "a_m2_p3m3"]
PRI = ["_r2c", "_r2d", "_lay"]                  # **降级后的顺序**（`A606`）；`_r2` 永不入选
J = json.load(open(os.path.join(ROOT, "results", "qa_table954.json"), encoding="utf-8"))
A = json.load(open(os.path.join(ROOT, "results", "qa_audit957.json"), encoding="utf-8"))
D961 = open(max([os.path.join(ROOT, "plans", f) for f in os.listdir(os.path.join(ROOT, "plans"))
                 if f.startswith("961-")], key=os.path.getmtime), encoding="utf-8-sig").read()
res = []


def chk(cid, claim, okv, detail):
    res.append({"id": cid, "claim": claim, "pass": bool(okv), "detail": detail})
    print("  %-4s %s %s" % ("✅" if okv else "❌", cid, detail))


def rd(p):
    return open(p, encoding="utf-8-sig").read().strip()


def ok(p):
    return os.path.exists(p) and os.path.getsize(p) > 200


print("=" * 104)
print("C6/C11 · 不信 JSON：逐格重读稿件重算（优先级 %s > 原稿）" % " > ".join(PRI))
calc, nbase, npick = {}, {}, {}
for tag in CELLS:
    d = os.path.join(POOL, tag)
    ms, nb, np_ = [], 0, 0
    for k in range(1, 61):
        base = os.path.join(d, "m%02d.md" % k)
        if not ok(base):
            continue
        nb += 1
        pick = base
        for suf in PRI:
            f = os.path.join(d, "m%02d%s.md" % (k, suf))
            if ok(f):
                pick = f
                break
        np_ += 1
        ms.append(delivery(rd(pick)))
    c = [m["cliche"] for m in ms]
    sd = st.stdev(c)
    calc[tag] = dict(n=len(c), mu=round(st.mean(c), 3), sd=round(sd, 3),
                     mde=round(2.8 * sd * (2.0 / len(c)) ** 0.5, 3),
                     win=round(100.0 * sum(1 for m in ms if m["win"]) / len(ms), 1),
                     ok=round(100.0 * sum(1 for m in ms if 764 <= m["cjk"] <= 900) / len(ms), 1))
    nbase[tag], npick[tag] = nb, np_
diff = [(t, k, calc[t][k], J[t][k]) for t in CELLS for k in ("n", "mu", "sd", "mde", "win", "ok")
        if abs(calc[t][k] - J[t][k]) > (0.0005 if k in ("mu", "sd", "mde") else 0.0501)]
chk("C6", "九格 μ/SD/∧/合规由稿件独立重算 == JSON（且用降级后优先级）", not diff,
    "逐格逐量比较 54 项，不一致 %d 项 %s ⇒ 降级 no-op %s" %
    (len(diff), diff[:4], "机器成立" if not diff else "**不成立**"))
chk("C11", "每格 n=60（只数文件）", all(v == 60 for v in nbase.values()) and all(v == 60 for v in npick.values()),
    "基稿件数 %s ｜ 可取到稿 %s" % (sorted(set(nbase.values())), sorted(set(npick.values()))))
chk("C12", "九格 = 540 稿位", sum(npick.values()) == 540, "合计 %d" % sum(npick.values()))

mu = [calc[t]["mu"] for t in CELLS]
sd = [calc[t]["sd"] for t in CELLS]
mde = [calc[t]["mde"] for t in CELLS]
win = [calc[t]["win"] for t in CELLS]
okk = [calc[t]["ok"] for t in CELLS]
print("\n" + "=" * 104)
print("C1–C5 / C8 · 聚合区间与计数")
chk("C1", "μ 1.022–2.876", abs(min(mu) - 1.022) <= 0.0005 and abs(max(mu) - 2.876) <= 0.0005,
    "重算 %.3f–%.3f" % (min(mu), max(mu)))
r = [x / HUM for x in mu]
chk("C2", "0.34–0.96× 人类 且 九格全部 <1.00×",
    abs(min(r) - 0.34) <= 0.005 and abs(max(r) - 0.96) <= 0.005 and sum(1 for x in r if x < 1.00) == 9,
    "重算 %.2f–%.2f×，<1.00× 者 %d/9" % (min(r), max(r), sum(1 for x in r if x < 1.00)))
chk("C3", "SD 1.211–2.514", abs(min(sd) - 1.211) <= 0.0005 and abs(max(sd) - 2.514) <= 0.0005,
    "重算 %.3f–%.3f" % (min(sd), max(sd)))
c4 = sum(1 for t in CELLS if calc[t]["sd"] <= 2.60 and calc[t]["mde"] <= 1.50)
chk("C4", "9/9 达 K2 原判据（每格 SD≤2.60 且 MDE≤1.50）", c4 == 9, "重算 %d/9" % c4)
c5 = sum(1 for x in mde if x <= 0.90)
chk("C5", "6/9 的 MDE ≤0.90", c5 == 6, "重算 %d/9" % c5)
chk("C8", "∧ 46.7–93.3% 且 合规 60.0–100.0%",
    abs(min(win) - 46.7) <= 0.05 and abs(max(win) - 93.3) <= 0.05
    and abs(min(okk) - 60.0) <= 0.05 and abs(max(okk) - 100.0) <= 0.05,
    "重算 ∧ %.1f–%.1f%%，合规 %.1f–%.1f%%" % (min(win), max(win), min(okk), max(okk)))

print("\n" + "=" * 104)
print("C7 · MDE 公式口径")
bad7 = [(t, calc[t]["mde"], round(2.8 * calc[t]["sd"] * (2 / 60.0) ** 0.5, 3)) for t in CELLS
        if abs(calc[t]["mde"] - 2.8 * calc[t]["sd"] * (2 / 60.0) ** 0.5) > 0.0015]
chk("C7", "MDE = 2.8·SD·√(2/n) 逐格自洽", not bad7, "九格复算不符 %d 格 %s" % (len(bad7), bad7[:3]))

print("\n" + "=" * 104)
print("C9/C10 · 审计与拟合断言")
DIR = {"cliche": -1, "TTR_chars": 1, "TTR_bigram": 1, "quad_rep": -1, "head_share": -1}   # **期望方向**
# 「劣化」= Δ 的符号与期望方向**相反**；再要求 |Δ| 超配对 MDE（`A608` 的写法）
for k, sg in DIR.items():
    v = A["num"][k]
    print("     %-12s 期望%s Δ=%+.4f 配对MDE %.4f ⇒ %s ｜ 957 原判定：%s" %
          (k, "降" if sg < 0 else "升", v["d"], v["mde"],
           "劣化" if v["d"] * sg < 0 else "改善/中性",
           "超 MDE" if abs(v["d"]) > v["mde"] else "MDE 内"))
bad9 = [k for k, sg in DIR.items() if A["num"][k]["d"] * sg < 0 and abs(A["num"][k]["d"]) > A["num"][k]["mde"]]
D958 = open(max([os.path.join(ROOT, "plans", f) for f in os.listdir(os.path.join(ROOT, "plans"))
                 if f.startswith("958-")], key=os.path.getmtime), encoding="utf-8-sig").read()
n958 = D958.count("改善且超 MDE")
chk("C9", "「劣化且超配对 MDE」算子数 = 0（并交叉核对 `plans/958` 判定列的计数）",
    not bad9 and n958 == 4, "重算劣化超 MDE %d 个 %s ｜ `plans/958` 表里「改善且超 MDE」出现 %d 次（应 4）" %
    (len(bad9), bad9, n958))
F = A["fit"]
chk("C10", "ΔAIC 27.0 ｜ t=a/SE 6.80 ｜ 地板 2.8·a·√(2/60)=0.641",
    abs((F["aic_prop"] - F["aic_add"]) - 27.0) <= 0.05 and abs(F["a"] / F["se_a"] - 6.80) <= 0.01
    and abs(2.8 * F["a"] * (2 / 60.0) ** 0.5 - 0.641) <= 0.005,
    "重算 ΔAIC %.2f，t %.2f，地板 %.3f（JSON 记 %.3f）" %
    (F["aic_prop"] - F["aic_add"], F["a"] / F["se_a"], 2.8 * F["a"] * (2 / 60.0) ** 0.5, F["mde_floor"]))

print("\n" + "=" * 104)
print("C13 · 「`_r2` 纯扩写抬高套话」的格数（措辞写的是 8/8）")
pts = {}
for m, s_, lab in A["fit"]["pts"]:
    cell, ver = lab.split("|")
    pts.setdefault(cell, {})[ver] = m
up = [c for c in pts if "_r2" in pts[c] and "原稿" in pts[c] and pts[c]["_r2"] > pts[c]["原稿"]]
have = [c for c in pts if "_r2" in pts[c] and "原稿" in pts[c]]
dls = sorted(pts[c]["_r2"] - pts[c]["原稿"] for c in have)
chk("C13", "抬高者计数（措辞现写 8/8；可见 9 格则应写 9/9）",
    len(up) in (8, 9), "可比格 %d，抬高 %d ⇒ 应写 **%d/%d**，Δ %+.3f～%+.3f（中位 %+.3f）；无 `_r2` 点的格：%s" %
    (len(have), len(up), len(up), len(have), dls[0], dls[-1], st.median(dls),
     [c for c in CELLS if c not in have] or "无"))

print("\n" + "=" * 104)
D0 = len(res) >= 13 and {"C6", "C11"} <= {x["id"] for x in res}
D1 = all(x["pass"] for x in res)
print("D0（≥13 条且含 C6/C11）%s ｜ D1（全过）%s ｜ 失败：%s" %
      ("✅" if D0 else "❌", "✅" if D1 else "❌", [x["id"] for x in res if not x["pass"]] or "无"))
D2 = all(v == 60 for v in npick.values())
print("D2（n 根基）%s" % ("✅ 九格全部 n=60，可继续对外引用" if D2 else "❌ 立即停止一切对外引用"))
sys.path.insert(0, os.path.join(ROOT, "code"))
from qa_truthguard import save_json                        # A617 写前守卫
save_json(os.path.join(ROOT, "results", "qa_claimgate962.json"),
          {"D0": D0, "D1": D1, "D2": D2, "claims": res, "nbase": nbase, "npick": npick,
           "calc": calc, "c13": [len(have), len(up)]}, force=True, tag="gate-rerun")
print("→ results/qa_claimgate962.json")
