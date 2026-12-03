# -*- coding: utf-8 -*-
"""第三十五轮五轮（R176–R180）：人写为什么只有 30% 过——失败归因与放宽方案。

plans/145 发现人写 120 段在同一定稿闸门下只有 30.0%（z 69.2% ∩ mid 带 40.8%）。
本批拆失败原因，并试两种放宽。

  R176 失败归因：z 不过 / mid 偏低 / mid 偏高 / 双不过
  R177 按长度分层（300/500/700/900）的失败率与主因
  R178 把 mid 上界放宽到 p90（26.67%）后的通过率
  R179 把 z 放宽到 2.0（约 95.5% 分位）后的通过率
  R180 交付 plans/146 + 投稿筛法建议

用法：python -X utf8 code/human_why.py --round all --json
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

SEED = 20261203
OUT = ROOT / "results" / "human_why.json"
Z = ZG.Z
LO, HI = 5.0, 18.0


def why(t: str, stat: dict, zlim: float = Z, hi: float = HI) -> str:
    f = ZG.feats(t)
    z = ZG.zscore(f, stat)
    comp = max(z["o3"], abs(z["sp"]), z["delta"])
    mid = CS.counts(t)["mid_pct"]
    if comp <= zlim and LO <= mid <= hi:
        return "过"
    if comp > zlim and mid < LO:
        return "z不过+mid低"
    if comp > zlim and mid > hi:
        return "z不过+mid高"
    if comp > zlim:
        return "z不过"
    return "mid低" if mid < LO else "mid高"


def r176(books, stat) -> dict:
    print("== R176 人写 120 段失败归因")
    humans = [t for ts in books.values() for t in ts]
    rows = [why(t, stat) for t in humans]
    res = {}
    for k in ("过", "z不过", "mid低", "mid高", "z不过+mid低", "z不过+mid高"):
        n = rows.count(k)
        res[k] = round(100.0 * n / len(rows), 1)
        print("   %-12s %5.1f%%（%d 段）" % (k, res[k], n))
    return res


def r177(stat) -> dict:
    print("\n== R177 按长度分层（窗口来自同一本书）")
    text = MC.book_paths()[0].read_text(encoding="utf-8", errors="replace")
    res = {}
    for L in (300, 500, 700, 900):
        ws = MS.windows(text, L)
        rows = [why(t, stat) for t in ws]
        res[str(L)] = {"过": round(100.0 * rows.count("过") / len(rows), 1),
                       "z不过": round(100.0 * sum(1 for r in rows if r.startswith("z")) / len(rows), 1),
                       "mid低": round(100.0 * rows.count("mid低") / len(rows), 1)}
        print("   %4d 字：过 %5.1f%%｜z不过 %5.1f%%｜mid低 %5.1f%%"
              % (L, res[str(L)]["过"], res[str(L)]["z不过"], res[str(L)]["mid低"]))
    return res


def r178(books, stat) -> dict:
    print("\n== R178 mid 上界放宽到 26.67%（人写 p90）")
    humans = [t for ts in books.values() for t in ts]
    machines = [m["text"] for m in M.machine_texts(M.scene_of_id())][:60]
    drafts = HP.c18().get("pool_c18b", [])[:12]
    ins = [MI.apply(t, random.Random(SEED + i)) for i, t in enumerate(drafts)]
    res = {}
    for name, texts in (("人写", humans), ("机器", machines), ("原稿", drafts), ("插词", ins)):
        p = round(100.0 * sum(1 for t in texts if why(t, stat, Z, 26.67) == "过") / len(texts), 1)
        res[name] = p
        print("   %-4s 通过 %5.1f%%" % (name, p))
    return res


def r179(books, stat) -> dict:
    print("\n== R179 z 放宽到 2.0（mid 带仍 [5,18]）")
    humans = [t for ts in books.values() for t in ts]
    machines = [m["text"] for m in M.machine_texts(M.scene_of_id())][:60]
    drafts = HP.c18().get("pool_c18b", [])[:12]
    ins = [MI.apply(t, random.Random(SEED + i)) for i, t in enumerate(drafts)]
    res = {}
    for name, texts in (("人写", humans), ("机器", machines), ("原稿", drafts), ("插词", ins)):
        p = round(100.0 * sum(1 for t in texts if why(t, stat, 2.0, HI) == "过") / len(texts), 1)
        res[name] = p
        print("   %-4s 通过 %5.1f%%" % (name, p))
    return res


def r180(r176res, r177res, r178res, r179res) -> dict:
    print("\n== R180 结论")
    top = max(((k, v) for k, v in r176res.items() if k != "过"), key=lambda kv: kv[1])
    print("   人写失败主因：%s（%.1f%%）" % (top[0], top[1]))
    print("   放宽 mid 上界：人写 %.1f%%（机器 %.1f%%）" % (r178res["人写"], r178res["机器"]))
    print("   放宽 z 到 2.0：人写 %.1f%%（机器 %.1f%%）" % (r179res["人写"], r179res["机器"]))
    print("   → 建议：投稿筛稿用「宽 z(2.0) + mid 带[5,26.67]」，接受机器 20–30% 混入；")
    print("     写作验收仍以人工读为核心，自动线只做预警。")
    return {"main_reason": max(((k, v) for k, v in r176res.items() if k != "过"),
                               key=lambda kv: kv[1])[0],
            "loose_band_human": r178res["人写"], "loose_z_human": r179res["人写"]}


def main() -> int:
    ap = __import__("argparse").ArgumentParser()
    ap.add_argument("--round", default="all")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    books = MC.load(20)
    stat = ZG.summarise([ZG.feats(x["human"]) for x in HP.specs()[:200]])
    cur = json.loads(OUT.read_text(encoding="utf-8")) if OUT.exists() else {}
    r176res = r176(books, stat)
    r177res = r177(stat)
    r178res = r178(books, stat)
    r179res = r179(books, stat)
    r180res = r180(r176res, r177res, r178res, r179res)
    cur.update({"r176": r176res, "r177": r177res, "r178": r178res, "r179": r179res,
                "r180": r180res, "meta": {"seed": SEED, "z": Z, "band": [LO, HI]}})
    if a.json:
        OUT.write_text(json.dumps(cur, ensure_ascii=False, indent=1), encoding="utf-8", newline="")
        print("\n→ results/human_why.json")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
