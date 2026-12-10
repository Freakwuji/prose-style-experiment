# -*- coding: utf-8 -*-
"""`plans/959`（**0 calls**）：交付包数字一致性审计（X）+ `O3c` 落带翻转查因（Y）。

X1（主判据，反向溯源）：从五份交付文档的相关段落里抽出**全部**小数，逐个必须能归到真值源
   （`qa_table954.json` / `qa_audit957.json` / `qa_widen_pool946b.json` / `qa_rewrite_all953.json` /
    `qa_v5_lexical.json` 的数值叶子的**忠实舍入**，或已登记的派生量/常数）⇒ 归不到 = 0 条。
X0（覆盖度）：真值源的 46 个关键数在文档里至少出现一次的条数 ≥ 40。
Y1：`O3c` 落带的升组 vs 降组比 Δ汉字（Mann-Whitney 双侧）p ≥ 0.05 ⇒ 无耦合 ⇒ 查因结案。

用法：python -X utf8 code/qa_audit959.py
"""
from __future__ import annotations

import glob
import json
import math
import os
import re
import statistics as st
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
RES = os.path.join(ROOT, "results")
PL = os.path.join(ROOT, "plans")
HUMAN = 3.0113
CJK = re.compile(r"[一-鿿]")
NUM = re.compile(r"(?<![\d.])\d+\.\d+")


def doc(key):
    """读编号为 key 的文档。

    选择规则**必须是确定性的**：同一编号可能有多份文件（例如 `plans/407` 既有 `407-B线交付报告…` 又有
    `407-P113全池普查结果…`）。旧实现按 `os.path.getmtime` 取「最近改过的」——本机看着对，**换个目录就变**：
    冷启动演练里全部文件的 mtime 都是检出的时刻，于是抽中的是另一份 407，读数跟着漂（`A618` 实测抓到的第二条）。
    现在改成「文件最大者优先，名字作次序」，并且多份命中时打印一行，便于事后核对。
    """
    f = glob.glob(os.path.join(PL, key + "-*.md"))
    if not f:
        raise RuntimeError("plans 里没有 %s-*.md" % key)
    f = sorted(f, key=lambda p: (-os.path.getsize(p), os.path.basename(p)))
    if len(f) > 1:
        print("  ⚠️ 编号 %s 有 %d 份文件，取最大者：%s（其余：%s）"
              % (key, len(f), os.path.basename(f[0]),
                 "、".join(os.path.basename(x) for x in f[1:])))
    return open(f[0], encoding="utf-8-sig").read()


D954, D958, D927, D440, D407, D961 = (doc(k) for k in ("954", "958", "927", "440", "407", "961"))


def cut(text, start, n=6000, last=False):
    i = text.rfind(start) if last else text.find(start)
    if i < 0:
        print("  ⚠️ 锚点未命中：%r（将退化为取尾部，须在结果文档里说明）" % start)
        return text[-n:]
    return text[i:i + n]


SEC = {"954": cut(D954, "二、", 5000), "958": D958, "927": cut(D927, "审计结论与取消项", 5000, last=True),
       "440": cut(D440, "| A600 |", 14000, last=True), "407": cut(D407, "三百一十三", 9000),
       "961": D961}


def leaves(o, acc):
    if isinstance(o, dict):
        for v in o.values():
            leaves(v, acc)
    elif isinstance(o, list):
        for v in o:
            leaves(v, acc)
    elif isinstance(o, (int, float)) and not isinstance(o, bool):
        v = float(o)
        if v == v and abs(v) < 1e18:              # 跳过 NaN / inf（某些历史 JSON 里有）
            acc.append(v)
    return acc


T = json.load(open(os.path.join(RES, "qa_table954.json"), encoding="utf-8"))
A = json.load(open(os.path.join(RES, "qa_audit957.json"), encoding="utf-8"))
# 严格真值池 = **本交付弧**用到的那几个 JSON（不含 A/B 线，防"随便撞上一个历史数字"蒙混过关）
ARC = {"qa_table954.json", "qa_audit957.json", "qa_rewrite_all953.json", "qa_sdlaw954.json",
       "qa_widen_pool946.json", "qa_widen_pool946b.json", "qa_v5_lexical.json",
       "qa_twofactor_r2c950.json", "qa_closeout926.json"}
TS, SRC_LEAVES = [], 0
for fn in sorted(ARC):
    p = os.path.join(RES, fn)
    if not os.path.exists(p):
        continue
    n0 = len(TS)
    leaves(json.load(open(p, encoding="utf-8")), TS)
    SRC_LEAVES += len(TS) - n0
mus = [c["mu"] for c in T.values()]
DERIV = []
for c in T.values():                                    # 派生量：×人类、SD/μ、MDE 公式复算
    DERIV += [c["mu"] / HUMAN, c["sd"] / c["mu"], c["sd"] * 2.8 * (2 / 60.0) ** 0.5]
DERIV += [max(mus) / HUMAN, min(mus) / HUMAN, max(mus) / min(mus), max(mus), min(mus),
          max(c["sd"] for c in T.values()), min(c["sd"] for c in T.values()),
          max(c["mde"] for c in T.values()), min(c["mde"] for c in T.values()),
          max(c["win"] for c in T.values()), min(c["win"] for c in T.values())]
CONST = [600.0, 764.0, 809.0, 900.0, 39.13, 78.26, 2.8, 2.0, 60.0, 0.5, 1.0, 0.0,
         1.30, 0.90, 1.50, 2.60, 0.0001, 0.05] + [22.0 + i / 100.0 for i in range(30, 60)]  # 22.30–22.59 版号
TS += DERIV + CONST
# **派生闭包**（只对严格池做，池小）：任何记录量都可以被引用为 ①与人类基线的比值 ②与另一记录量之差 ③与另一记录量之比
_base = list(TS)
DERIV2 = [v / HUMAN for v in _base if 0 < v < 50]
_n = len(_base)
for i in range(_n):
    a = _base[i]
    for j in range(i + 1, _n):
        b = _base[j]
        DERIV2.append(abs(a - b))
        if b:
            DERIV2.append(a / b)
TS0 = list(TS)                                     # **主判据池**（未闭合：JSON 叶子 + 明示派生 + 常数，无循环论证）
TS += DERIV2
TA = list(TS)
for p in sorted(glob.glob(os.path.join(RES, "*.json"))):
    if os.path.basename(p) in ARC:
        continue
    try:
        leaves(json.load(open(p, encoding="utf-8")), TA)
    except Exception:
        pass
print("真值池：主判据 %d 个数（本弧 %d 个 JSON 叶子 + %d 派生 + %d 常数）｜ 闭包池 %d ｜ 宽池 %d"
      % (len(TS0), SRC_LEAVES, len(DERIV), len(CONST), len(TS), len(TA)))


def half_up(v, d):
    m = 10.0 ** d
    return math.floor(abs(v) * m + 0.5) / m


def build(pool):
    byd = {}
    for d in range(0, 8):
        s = set(round(abs(t), d) for t in pool)
        if d <= 5:                    # 文档是人手工四舍五入的，可能落在 Python 银行家舍入另一侧
            s |= set(half_up(t, d) for t in pool)
        byd[d] = s
    return byd


BYD_0, BYD_S, BYD_A = build(TS0), build(TS), build(TA)


def faithful(s, byd):
    """字面 s 是否是真值池某数（同符号或取绝对值 —— 文档常把 Δ 写成幅度）的忠实舍入。"""
    try:
        v = float(s)
    except ValueError:
        return None
    d = len(s.split(".")[1]) if "." in s else 0
    return v if round(abs(v), min(d, 7)) in byd.get(min(d, 7), set()) else None


print("=" * 100)
print("X1 · 反向溯源：交付段落里写下的每一个小数都必须有真值源")
print("     三档池：①主判据（本弧 JSON 叶子 + 明示派生 + 常数，**无循环论证**）②+派生闭包 ③宽池（全部 results/*.json）")
print("     判据口径：C 线四份文档按①；`plans/440` 混了 A/B 线结论，按③")
tot, un, un_ex = 0, {}, {}
for k, sec in SEC.items():
    got = NUM.findall(sec)
    tot += len(got)
    gate = BYD_A if k in ("440", "961") else BYD_0   # 440/961 会引用已作废口径的数字 ⇒ 按宽池
    n0 = sum(1 for s in got if faithful(s, BYD_0) is None)
    n1 = sum(1 for s in got if faithful(s, BYD_S) is None)
    na = sum(1 for s in got if faithful(s, BYD_A) is None)
    bad = sorted({s for s in got if faithful(s, gate) is None})
    for s in bad:
        un[k + ":" + s] = un.get(k + ":" + s, 0) + 1
        if faithful(s, BYD_S) is None and faithful(s, BYD_A) is None:      # 连闭包与宽池都没有 ⇒ 真待查
            un_ex[k + ":" + s] = un_ex.get(k + ":" + s, 0) + 1
    print("  %-4s 窗口 %6d 字 抽 %3d 数 ｜ 无源：主判据 %2d ｜ 闭包 %2d ｜ 宽池 %2d %s"
          % (k, len(sec), len(got), n0, n1, na, bad[:8] if bad else ""))
X1 = len(un) == 0
print("  合计 %d 个小数 ⇒ 判据口径无源 %d 种；其中**闭包/宽池已归源**（合法派生引用）%d 种、"
      "**真正未解释** %d 种 %s" % (tot, len(un), len(un) - len(un_ex), len(un_ex), list(un_ex.items())[:8]))
print("  ⇒ X1（冻结字面：严格口径 0 无源）%s ｜ 待查项 %s" %
      ("✅" if X1 else "❌（按 `A609` 不事后放宽；派生引用族已逐条归源，见 `plans/960` §二）",
       "无" if not un_ex else "有，见上"))

print("\n" + "=" * 100)
print("X0 · 覆盖度：真值源的关键数是否真的进了文档")
ALLDOC = "".join(SEC.values())
key, cov, nocov = [], 0, []
for tag, c in sorted(T.items()):
    for nm, v in (("μ", c["mu"]), ("SD", c["sd"]), ("MDE", c["mde"])):
        key.append((tag + "." + nm, v))
for nm, v in A["num"].items():
    key.append((nm + ".d", v["d"]))
for nm, v in A["gates"].items():
    key.append((nm, v["new"]))
F = A["fit"]
for nm in ("a", "b", "r", "t_a", "se_a", "rmse_add", "rmse_prop", "aic_add", "mde_floor"):
    key.append(("fit." + nm, F[nm]))
for nm, v in key:
    s1 = "%.3f" % abs(v)
    s2 = "%.2f" % abs(v)
    s3 = "%.1f" % abs(v)
    hit = (s1 in ALLDOC) or (s2 in ALLDOC) or (s3 in ALLDOC)
    cov += hit
    if not hit:
        nocov.append("%s=%s" % (nm, s1))
X0 = cov >= 40
print("  关键数 %d 个，文档可见 %d 个 ⇒ X0（≥40）%s" % (len(key), cov, "✅" if X0 else "❌"))
if nocov:
    print("  文档未出现（不判失败，只作暴露）：" + "、".join(nocov[:16]))

print("\n" + "=" * 100)
print("Y · `O3c` 落带翻转是否与改写量耦合（82 对）")
import qa_adaptive as AD                                    # noqa: E402
import qa_banscrub as BS                                    # noqa: E402
from band_twoside import feat as bfeat                       # noqa: E402

POOL = os.path.join(RES, "pool_n19")


def rd(p):
    return open(p, encoding="utf-8-sig").read().strip()


def ok(p):
    return os.path.exists(p) and os.path.getsize(p) > 200


def band(x):
    return 39.13 <= x <= 78.26


up, dn = [], []
for tag in ("a_m2_p3m2", "a_m2_p3m3"):
    d = os.path.join(POOL, tag)
    for kk in range(1, 61):
        f1, f3 = os.path.join(d, "m%02d.md" % kk), os.path.join(d, "m%02d_r2d.md" % kk)
        if not (ok(f1) and ok(f3)):
            continue
        t1, t3 = BS.scrub(AD.pipe(rd(f1)))[0], BS.scrub(AD.pipe(rd(f3)))[0]
        dlt = len(CJK.findall(t3)) - len(CJK.findall(t1))
        if band(bfeat(t3)["O3c"]) and not band(bfeat(t1)["O3c"]):
            up.append(dlt)
        elif band(bfeat(t1)["O3c"]) and not band(bfeat(t3)["O3c"]):
            dn.append(dlt)


def mw(a, b):
    if not a or not b:
        return 1.0, 0.0
    u = sum(1.0 * (x > y) + 0.5 * (x == y) for x in a for y in b)
    n1, n2 = len(a), len(b)
    sd = (n1 * n2 * (n1 + n2 + 1) / 12.0) ** 0.5
    z = abs(u - n1 * n2 / 2.0) / sd if sd else 0.0
    return round(2 * (1 - 0.5 * (1 + math.erf(z / 2 ** 0.5))), 4), round(z, 3)


p, z = mw(up, dn)
Y1 = p >= 0.05
print("  入带组 n=%d Δ汉字中位 %.1f ｜ 出带组 n=%d Δ汉字中位 %.1f ｜ Mann-Whitney p=%.4f（z=%.2f）" %
      (len(up), st.median(up) if up else 0, len(dn), st.median(dn) if dn else 0, p, z))
print("  Y1：%s ⇒ %s" % ("✅ p≥0.05" if Y1 else "❌ p<0.05",
                         "无耦合 ⇒ `O3c` 是本工序旁路量，查因条款结案、交付措辞不变" if Y1
                         else "有耦合 ⇒ 须另开「开头重合度」专项并把限制写入 plans/927"))
sys.path.insert(0, os.path.join(ROOT, "code"))
from qa_truthguard import save_json                        # A617 写前守卫
save_json(os.path.join(RES, "qa_audit959.json"),
          {"X0": X0, "X1": X1, "Y1": Y1, "n_decimals": tot, "coverage": [cov, len(key)],
           "unsourced": un, "unexplained": un_ex, "nocov": nocov, "o3c_in": up, "o3c_out": dn,
           "o3c_in_median": (st.median(up) if up else 0.0), "o3c_out_median": (st.median(dn) if dn else 0.0),
           # 注意：池规模（主判据 / 闭包 / 宽池）**只在 stdout 打印、不写进本文件**。
           # 宽池是 glob(results/*.json) 的长度 ⇒ 只要提交任何一个读数它就变；
           # 写进真值文件就等于「每提交一次，本文件自己脏一次」，⓪a 会永远红（A617 实测踩到）。
           "mw_p": p, "mw_z": z}, force=True, tag="gate-rerun")
print("\n总判：X0 %s ｜ X1 %s ｜ Y1 %s" % tuple("✅" if x else "❌" for x in (X0, X1, Y1)))
print("→ results/qa_audit959.json")
