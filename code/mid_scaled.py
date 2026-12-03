# -*- coding: utf-8 -*-
"""第三十六轮五轮（R181–R185）：长度分层的 mid 带——上界随窗口长度走。

plans/146：人写最大杀手是 mid 上界（18% 判死 21.7%），且 700 字档 mid 低占 50%。
本批让 mid 带随长度变（长窗口允许更高上界、短窗口下界更松）。

  R181 各书 × 各长度的 mid 分位（人写）
  R182 分层带：[max(2, p25), p90] 按长度插值
  R183 分层带下的通过率（人写 / 机器 / 原稿 / 插词）
  R184 与固定带 [5,18] 的对比
  R185 交付 plans/147 + 是否替换 v3.4

用法：python -X utf8 code/mid_scaled.py --round all --json
"""
from __future__ import annotations

import json
import random
import statistics as st
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import conn_split as CS              # noqa: E402
import hard_pack as HP               # noqa: E402
import metric_sensitivity as MS      # noqa: E402
import mid_insert as MI              # noqa: E402
import mix_dose as M                 # noqa: E402
import multi_corpus as MC            # noqa: E402
import z_gate as ZG                  # noqa: E402
from cohesion import hz              # noqa: E402

SEED = 20261203
OUT = ROOT / "results" / "mid_scaled.json"
Z = ZG.Z
LENS = (300, 500, 700, 900)
FB = {300: (2.0, 18.75), 500: (5.0, 21.0), 700: (3.0, 26.67), 900: (3.0, 27.78)}


def q(v, p):
    v = sorted(v)
    return v[int(p * (len(v) - 1))]


def band_for(text: str) -> tuple[float, float]:
    L = len(hz(text))
    if L <= 300:
        return FB[300]
    if L <= 500:
        return FB[500]
    if L <= 700:
        return FB[700]
    return FB[900]


def ok(t: str, stat: dict, scaled: bool = True) -> bool:
    f = ZG.feats(t)
    z = ZG.zscore(f, stat)
    comp = max(z["o3"], abs(z["sp"]), z["delta"])
    mid = CS.counts(t)["mid_pct"]
    lo, hi = band_for(t) if scaled else (5.0, 18.0)
    return comp <= Z and lo <= mid <= hi


def r181(books) -> dict:
    print("== R181 各书 × 长度的人写 mid 分位（p25 / p50 / p90）")
    res = {}
    for name, ts in books.items():
        text = ts[0]
        lens = sorted({min(LENS, key=lambda L: abs(L - len(hz(t)))) for t in ts[:40]})
        row = {}
        for L in lens:
            ws = MS.windows(text, L) or ts
            v = [CS.counts(t)["mid_pct"] for t in ws]
            row[str(L)] = [round(q(v, .25), 1), round(st.median(v), 1), round(q(v, .9), 1)]
        res[name] = row
        print("   %-10s %s" % (name[:10], row))
    return res


def r182() -> dict:
    print("\n== R182 分层带（按长度）")
    for L in LENS:
        print("   %4d 字 → [%4.1f, %5.2f]" % (L, FB[L][0], FB[L][1]))
    return {str(L): [FB[L][0], FB[L][1]] for L in LENS}


def r183(books, stat) -> dict:
    print("\n== R183 分层带下的通过率（z 复合 + 分层 mid 带）")
    humans = [t for ts in books.values() for t in ts]
    machines = [m["text"] for m in M.machine_texts(M.scene_of_id())][:60]
    drafts = HP.c18().get("pool_c18b", [])[:12]
    ins = [MI.apply(t, random.Random(SEED + i)) for i, t in enumerate(drafts)]
    res = {}
    for name, texts in (("人写", humans), ("机器", machines), ("原稿", drafts), ("插词", ins)):
        p = round(100.0 * sum(1 for t in texts if ok(t, stat)) / len(texts), 1)
        res[name] = p
        print("   %-4s 通过 %5.1f%%" % (name, p))
    return res


def r184(books, stat) -> dict:
    print("\n== R184 对比：固定带 [5,18] vs 分层带")
    humans = [t for ts in books.values() for t in ts]
    machines = [m["text"] for m in M.machine_texts(M.scene_of_id())][:60]
    res = {}
    for name, texts in (("人写", humans), ("机器", machines)):
        fixed = round(100.0 * sum(1 for t in texts if ok(t, stat, scaled=False)) / len(texts), 1)
        scaled = round(100.0 * sum(1 for t in texts if ok(t, stat)) / len(texts), 1)
        res[name] = {"fixed": fixed, "scaled": scaled}
        print("   %-4s 固定 %5.1f%% → 分层 %5.1f%%（%+.1f）" % (name, fixed, scaled, scaled - fixed))
    return res


def r185(r183res, r184res) -> dict:
    print("\n== R185 结论")
    gain = r184res["人写"]["scaled"] - r184res["人写"]["fixed"]
    print("   人写 %.1f%% → %.1f%%（%+.1f 点）；机器 %.1f%% → %.1f%%"
          % (r184res["人写"]["fixed"], r184res["人写"]["scaled"], gain,
             r184res["机器"]["fixed"], r184res["机器"]["scaled"]))
    keep = gain > 3 and r184res["机器"]["scaled"] <= r184res["机器"]["fixed"] + 5
    print("   → %s" % ("分层带可替换固定带（v3.5）" if keep else "分层带增益有限，维持 v3.4"))
    return {"gain": round(gain, 1), "keep": keep,
            "human": r183res["人写"], "machine": r183res["机器"], "insert": r183res["插词"]}


def main() -> int:
    ap = __import__("argparse").ArgumentParser()
    ap.add_argument("--round", default="all")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    books = MC.load(20)
    stat = ZG.summarise([ZG.feats(x["human"]) for x in HP.specs()[:200]])
    cur = json.loads(OUT.read_text(encoding="utf-8")) if OUT.exists() else {}
    r181res = r181(books)
    r182res = r182()
    r183res = r183(books, stat)
    r184res = r184(books, stat)
    r185res = r185(r183res, r184res)
    cur.update({"r181": r181res, "r182": r182res, "r183": r183res, "r184": r184res,
                "r185": r185res, "meta": {"seed": SEED, "z": Z, "bands": r182res}})
    if a.json:
        OUT.write_text(json.dumps(cur, ensure_ascii=False, indent=1), encoding="utf-8", newline="")
        print("\n→ results/mid_scaled.json")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
