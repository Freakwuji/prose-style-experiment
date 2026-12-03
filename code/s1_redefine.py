# -*- coding: utf-8 -*-
"""第二十八轮五轮（R141–R145）：把 S1 从「每千字」改成「每句占比」再试一次。

plans/138 的结论是 S1 双峰、不能当守卫。但那是「每千字」口径——窗口长短会改变分母。
换成「句首连接词句 / 总句数」这个比例，看它是不是连续量、能不能区分人机。

  R141 S1ps 分布（锚 / 6 书 / 机器）
  R142 S1ps 的 AUC 与分档通过率
  R143 与 O3long 的相关（是否共线）
  R144 长度稳健性
  R145 交付 plans/139 + 是否纳入 v3.3

用法：python -X utf8 code/s1_redefine.py --round all --json
"""
from __future__ import annotations

import json
import statistics as st
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import hard_pack as HP               # noqa: E402
import metric_sensitivity as MS      # noqa: E402
import mix_dose as M                 # noqa: E402
import multi_corpus as MC            # noqa: E402
import z_gate as ZG                  # noqa: E402
from cohesion import CONNECT, hz, split_sents, starts_with  # noqa: E402

SEED = 20261203
OUT = ROOT / "results" / "s1_redefine.json"
GRID = (0.0, 5.0, 10.0, 15.0, 20.0, 25.0, 30.0)


def s1ps(t: str) -> float:
    """句首连接词句占比（%）。"""
    sents = [s for s in split_sents(t) if len(hz(s)) >= 5]
    if not sents:
        return 0.0
    hit = sum(1 for s in sents if starts_with(s, CONNECT))
    return 100.0 * hit / len(sents)


def q(v, p):
    v = sorted(v)
    return v[int(p * (len(v) - 1))]


def auc(hs, ms):
    win, n = 0.0, 0
    for h in hs:
        for m in ms:
            n += 1
            win += 1.0 if h < m else (0.5 if h == m else 0.0)
    return round(win / n, 3)


def r141(books) -> dict:
    print("== R141 S1ps 分布（句首连接词句占比 %）")
    anchors = [s1ps(x["human"]) for x in HP.specs()[:200]]
    humans = [s1ps(t) for ts in books.values() for t in ts]
    machines = [s1ps(m["text"]) for m in M.machine_texts(M.scene_of_id())][:60]
    res = {}
    for name, v in (("锚", anchors), ("6书人写", humans), ("机器", machines)):
        res[name] = {"median": round(st.median(v), 1), "p25": round(q(v, .25), 1),
                     "p75": round(q(v, .75), 1), "zero_pct": round(100.0 * sum(1 for x in v if x <= 0.01) / len(v), 1)}
        print("   %-7s 中位 %5.1f%%｜p25 %5.1f%%｜p75 %5.1f%%｜0 占比 %5.1f%%"
              % (name, res[name]["median"], res[name]["p25"], res[name]["p75"], res[name]["zero_pct"]))
    return res


def r142(books) -> dict:
    print("\n== R142 S1ps 的 AUC 与分档")
    humans = [s1ps(t) for ts in books.values() for t in ts]
    machines = [s1ps(m["text"]) for m in M.machine_texts(M.scene_of_id())][:60]
    a_lo = auc(humans, machines)
    print("   AUC（人写高=像人，正向）%.3f｜反向 %.3f" % (a_lo, 1 - a_lo))
    grid = []
    for g in GRID:
        hp = round(100.0 * sum(1 for x in humans if x >= g) / len(humans), 1)
        mp = round(100.0 * sum(1 for x in machines if x >= g) / len(machines), 1)
        grid.append({"floor": g, "human": hp, "machine": mp})
        print("   ≥ %4.1f%%：人写 %5.1f%%｜机器 %5.1f%%" % (g, hp, mp))
    return {"auc": a_lo, "grid": grid}


def spearman(a, b):
    def rank(v):
        order = sorted(range(len(v)), key=lambda i: v[i])
        r = [0.0] * len(v)
        for pos, i in enumerate(order):
            r[i] = pos
        return r
    ra, rb = rank(a), rank(b)
    ma, mb = st.mean(ra), st.mean(rb)
    num = sum((x - ma) * (y - mb) for x, y in zip(ra, rb))
    den = (sum((x - ma) ** 2 for x in ra) * sum((y - mb) ** 2 for y in rb)) ** 0.5 or 1e-9
    return round(num / den, 3)


def r143(books) -> dict:
    print("\n== R143 与 O3long 的相关（共线检查）")
    humans = [t for ts in books.values() for t in ts]
    machines = [m["text"] for m in M.machine_texts(M.scene_of_id())][:60]
    res = {}
    for name, texts in (("人写", humans), ("机器", machines)):
        a = [s1ps(t) for t in texts]
        b = [ZG.feats(t)["o3"] for t in texts]
        rho = spearman(a, b)
        res[name] = rho
        print("   %-4s Spearman(S1ps, O3long) = %+.3f" % (name, rho))
    print("   → |ρ| %s 0.5，%s共线" % ("小于" if max(abs(v) for v in res.values()) < 0.5 else "超过",
                                   "不" if max(abs(v) for v in res.values()) < 0.5 else ""))
    return res


def r144() -> dict:
    print("\n== R144 长度稳健性（S1ps 中位）")
    text = MC.book_paths()[0].read_text(encoding="utf-8", errors="replace")
    res = {}
    for L in (300, 500, 700, 900):
        ws = MS.windows(text, L)
        v = [s1ps(t) for t in ws]
        res[str(L)] = round(st.median(v), 1)
        print("   %4d 字：中位 %5.1f%%" % (L, res[str(L)]))
    print("   → 极差 %.1f 个点" % (max(res.values()) - min(res.values())))
    return res


def r145(r141res, r142res, r143res, r144res) -> dict:
    print("\n== R145 是否纳入 v3.3")
    print("   S1ps AUC %.3f（vs S1 每千字的 0.213）" % r142res["auc"])
    print("   0 占比：人写 %s%% / 机器 %s%%" % (r141res["6书人写"]["zero_pct"], r141res["机器"]["zero_pct"]))
    print("   与 O3long 相关 %s / %s；长度极差 %.1f 点"
          % (r143res["人写"], r143res["机器"], max(r144res.values()) - min(r144res.values())))
    use = r142res["auc"] > 0.6 and max(r144res.values()) - min(r144res.values()) < 20
    print("   → %s" % ("可作软诊断（不作硬阈值）" if use else "仍不作判据"))
    return {"auc": r142res["auc"], "usable": use}


def main() -> int:
    ap = __import__("argparse").ArgumentParser()
    ap.add_argument("--round", default="all")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    books = MC.load(20)
    cur = json.loads(OUT.read_text(encoding="utf-8")) if OUT.exists() else {}
    r141res = r141(books)
    r142res = r142(books)
    r143res = r143(books)
    r144res = r144()
    r145res = r145(r141res, r142res, r143res, r144res)
    cur.update({"r141": r141res, "r142": r142res, "r143": r143res, "r144": r144res,
                "r145": r145res, "meta": {"seed": SEED}})
    if a.json:
        OUT.write_text(json.dumps(cur, ensure_ascii=False, indent=1), encoding="utf-8", newline="")
        print("\n→ results/s1_redefine.json")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
