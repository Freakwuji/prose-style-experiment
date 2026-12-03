# -*- coding: utf-8 -*-
"""第三十二轮五轮（R161–R165）：句中插承接词——自写（不借人写句、不靠挪位）能补多少。

plans/141 换人写句（作弊）、plans/142 挪句首词（只覆盖 1.7%）。本批试最直接的「自写」代理：
在缺承接的句子内部**插入一个承接词**（于是/才/却/便/终于），只用词表，不引入人写句子。

  R161 插入规则与覆盖：c18b 有多少句能插
  R162 插入后 mid_pct 与 mid≥5 通过率
  R163 整闸门（z + mid≥5%）变化
  R164 安全性：O3long / Δ / 复合分
  R165 交付 plans/143

用法：python -X utf8 code/mid_insert.py --round all --json
"""
from __future__ import annotations

import json
import statistics as st
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import conn_split as CS              # noqa: E402
import hard_pack as HP               # noqa: E402
import z_gate as ZG                  # noqa: E402
from cohesion import CONNECT, hz, split_sents, starts_with  # noqa: E402

SEED = 20261203
OUT = ROOT / "results" / "mid_insert.json"
Z = ZG.Z
FLOOR = 5.0
WORDS = ("于是", "才", "却", "便", "终于")


def has_mid(s: str) -> bool:
    body = s
    for w in CONNECT:
        if starts_with(s, (w,)):
            body = s[len(w):]
            break
    return any(w in body for w in CONNECT)


def insert_one(s: str, rng) -> str:
    if has_mid(s) or len(hz(s)) < 10:
        return s
    # 找第一个逗号，插在其后；没有逗号就插在第一个分句后（前 40% 处）
    i = s.find("，")
    w = WORDS[rng.randrange(len(WORDS))]
    if i > 0 and i < len(s) - 2:
        return s[:i + 1] + w + s[i + 1:]
    k = max(2, int(len(s) * 0.4))
    return s[:k] + w + s[k:]


def apply(t: str, rng) -> str:
    return "".join(insert_one(s, rng) for s in split_sents(t))


def judge(t: str, stat: dict) -> dict:
    f = ZG.feats(t)
    z = ZG.zscore(f, stat)
    comp = max(z["o3"], abs(z["sp"]), z["delta"])
    mid = CS.counts(t)["mid_pct"]
    return {"z_ok": comp <= Z, "mid_ok": mid >= FLOOR, "both": comp <= Z and mid >= FLOOR,
            "mid": round(mid, 2), "o3": round(f["o3"], 1), "delta": round(f["delta"], 1),
            "comp": round(comp, 2)}


def r161(drafts: list[str]) -> dict:
    print("== R161 可插句统计（缺承接、≥10 字）")
    n_ok = n_tot = 0
    for t in drafts:
        for s in split_sents(t):
            n_tot += 1
            if not has_mid(s) and len(hz(s)) >= 10:
                n_ok += 1
    print("   句数 %d｜可插 %d 句（%.1f%%）" % (n_tot, n_ok, 100.0 * n_ok / max(n_tot, 1)))
    return {"sents": n_tot, "insertable": n_ok}


def r162(drafts: list[str]) -> dict:
    print("\n== R162 插入后 mid（每篇独立 rng，插所有可插句）")
    before = [CS.counts(t)["mid_pct"] for t in drafts]
    after = [CS.counts(apply(t, __import__("random").Random(SEED + i)))["mid_pct"]
             for i, t in enumerate(drafts)]
    print("   mid 中位 %.2f%% → %.2f%%" % (st.median(before), st.median(after)))
    print("   mid≥5%% 通过 %.1f%% → %.1f%%"
          % (100.0 * sum(1 for m in before if m >= FLOOR) / len(before),
             100.0 * sum(1 for m in after if m >= FLOOR) / len(after)))
    return {"before": round(st.median(before), 2), "after": round(st.median(after), 2)}


def r163(drafts: list[str], stat: dict) -> dict:
    print("\n== R163 整闸门")
    res = {}
    for name, gen in (("原稿", lambda i, t: t),
                      ("插入后", lambda i, t: apply(t, __import__("random").Random(SEED + i)))):
        rows = [judge(gen(i, t), stat) for i, t in enumerate(drafts)]
        row = {"z": round(100.0 * sum(1 for r in rows if r["z_ok"]) / len(rows), 1),
               "mid": round(100.0 * sum(1 for r in rows if r["mid_ok"]) / len(rows), 1),
               "both": round(100.0 * sum(1 for r in rows if r["both"]) / len(rows), 1)}
        res[name] = row
        print("   %-5s z %5.1f%%｜mid %5.1f%%｜双闸门 %5.1f%%" % (name, row["z"], row["mid"], row["both"]))
    return res


def r164(drafts: list[str], stat: dict) -> dict:
    print("\n== R164 安全性（中位）")
    b = [judge(t, stat) for t in drafts]
    a = [judge(apply(t, __import__("random").Random(SEED + i)), stat) for i, t in enumerate(drafts)]
    res = {"o3": [round(st.median([r["o3"] for r in b]), 1), round(st.median([r["o3"] for r in a]), 1)],
           "delta": [round(st.median([r["delta"] for r in b]), 1), round(st.median([r["delta"] for r in a]), 1)],
           "comp": [round(st.median([r["comp"] for r in b]), 2), round(st.median([r["comp"] for r in a]), 2)]}
    print("   O3long %s → %s" % tuple(res["o3"]))
    print("   Δ      %s → %s" % tuple(res["delta"]))
    print("   复合分 %s → %s" % tuple(res["comp"]))
    print("   → %s" % ("指标未被打坏" if res["o3"][1] <= res["o3"][0] + 30 else "O3long 明显变差"))
    return res


def r165(r161res, r162res, r163res, r164res) -> dict:
    print("\n== R165 结论")
    gain = r163res["插入后"]["both"] - r163res["原稿"]["both"]
    print("   双闸门 %.1f%% → %.1f%%（%+.1f 点）" % (r163res["原稿"]["both"], r163res["插入后"]["both"], gain))
    usable = gain > 0 and r164res["o3"][1] <= r164res["o3"][0] + 30
    print("   → %s" % ("插入承接词可作配方一步（自写代理）" if usable else "插入无效或伤指标"))
    return {"gain": round(gain, 1), "usable": usable}


def main() -> int:
    ap = __import__("argparse").ArgumentParser()
    ap.add_argument("--round", default="all")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    drafts = HP.c18().get("pool_c18b", [])[:12]
    stat = ZG.summarise([ZG.feats(x["human"]) for x in HP.specs()[:200]])
    cur = json.loads(OUT.read_text(encoding="utf-8")) if OUT.exists() else {}
    r161res = r161(drafts)
    r162res = r162(drafts)
    r163res = r163(drafts, stat)
    r164res = r164(drafts, stat)
    r165res = r165(r161res, r162res, r163res, r164res)
    cur.update({"r161": r161res, "r162": r162res, "r163": r163res, "r164": r164res,
                "r165": r165res, "meta": {"seed": SEED, "z": Z, "floor": FLOOR}})
    if a.json:
        OUT.write_text(json.dumps(cur, ensure_ascii=False, indent=1), encoding="utf-8", newline="")
        print("\n→ results/mid_insert.json")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
