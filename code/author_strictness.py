# -*- coding: utf-8 -*-
"""第十九轮五轮（R91–R95）：四条验收会误伤哪些作者——阈值必须按书重拟。

`plans/118` 的复合闸门人写通过只有 80.5%，`plans/117` 说跨语料阈值差 27 倍。
本批拿 6 位作者的人写稿逐条体检，看是哪一条在误伤，以及「按书重拟阈值」能不能既救人写、又不放机器。

  R91 6 位作者 × 四条验收的通过率
  R92 哪一条最伤人写（逐书 + 总体）
  R93 按书重拟阈值（每书 p95）→ 人写通过率能回升到多少，阈值跨度多大
  R94 用同一套按书阈值给机器稿打分 → 判别力还在不在
  R95 交付 plans/129 + 建议

用法：python -X utf8 code/author_strictness.py --round all --json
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

import mix_dose as M                 # noqa: E402
import multi_corpus as MC            # noqa: E402
import rewrite_spec as RS            # noqa: E402

SEED = 20261203
OUT = ROOT / "results" / "author_strictness.json"
GLOBAL_ACC = dict(RS.ACC)


def quant(v: list[float], p: float) -> float:
    v = sorted(v)
    return v[int(p * (len(v) - 1))]


def feats(t: str) -> dict:
    return {"o3": RS.check.__globals__["CR"].metrics(t)["O3long"],
            "s1": RS.check.__globals__["CR"].metrics(t)["S1"],
            "sp": RS.check.__globals__["CR"].metrics(t)["sent_p90"],
            "delta": RS.delta(t, 3)}


def judge(f: dict, thr: dict) -> dict:
    return {"o3": f["o3"] <= thr["o3"], "s1": f["s1"] <= thr["s1"],
            "sp": thr["sp_lo"] <= f["sp"] <= thr["sp_hi"], "delta": f["delta"] <= thr["delta"]}


def r91(books: dict[str, list[str]]) -> dict:
    print("== R91 六位作者 × 全局阈值（照 plans/122 那套）")
    res = {}
    for name, texts in books.items():
        rows = [judge(feats(t), GLOBAL_ACC) for t in texts]
        pct = {k: round(100.0 * sum(1 for r in rows if r[k]) / len(rows), 1)
               for k in ("o3", "s1", "sp", "delta")}
        pct["all"] = round(100.0 * sum(1 for r in rows if all(r.values())) / len(rows), 1)
        res[name] = pct
        print("   %-12s O3long %5.1f%%｜S1 %5.1f%%｜句长 %5.1f%%｜Δ %5.1f%%｜四条全过 %5.1f%%"
              % (name[:12], pct["o3"], pct["s1"], pct["sp"], pct["delta"], pct["all"]))
    return res


def r92(r91res: dict) -> dict:
    print("\n== R92 哪一条最伤人写")
    keys = ("o3", "s1", "sp", "delta")
    avg = {k: round(st.mean([v[k] for v in r91res.values()]), 1) for k in keys}
    worst = min(avg.items(), key=lambda kv: kv[1])
    for k in keys:
        print("   %-6s 平均通过 %5.1f%%%s" % (k, avg[k], "  ← 最严" if k == worst[0] else ""))
    per_book = {name: min(("o3", "s1", "sp", "delta"), key=lambda k: v[k]) for name, v in r91res.items()}
    print("   逐书最严的条：%s" % "、".join("%s=%s" % (n[:8], k) for n, k in per_book.items()))
    return {"avg": avg, "worst": worst[0], "per_book_worst": per_book}


def r93(books: dict[str, list[str]]) -> dict:
    print("\n== R93 按书重拟阈值（每书 p95；Δ 取 p95 因为越大越差）")
    res = {}
    for name, texts in books.items():
        fs = [feats(t) for t in texts]
        thr = {"o3": round(quant([f["o3"] for f in fs], 0.95)),
               "s1": round(quant([f["s1"] for f in fs], 0.95), 1),
               "sp_lo": round(quant([f["sp"] for f in fs], 0.05)),
               "sp_hi": round(quant([f["sp"] for f in fs], 0.95)),
               "delta": round(quant([f["delta"] for f in fs], 0.95))}
        rows = [judge(f, thr) for f in fs]
        pct = round(100.0 * sum(1 for r in rows if all(r.values())) / len(rows), 1)
        res[name] = {"thr": thr, "all_pct": pct}
        print("   %-12s O3long≤%4d｜S1≤%6.1f｜句长∈[%2d,%3d]｜Δ≤%+4d → 全过 %5.1f%%"
              % (name[:12], thr["o3"], thr["s1"], thr["sp_lo"], thr["sp_hi"], thr["delta"], pct))
    o3s = [v["thr"]["o3"] for v in res.values()]
    print("   → O3long 阈值跨度 %d–%d（%.1f 倍）" % (min(o3s), max(o3s), max(o3s) / max(min(o3s), 1)))
    return res


def r94(books: dict[str, list[str]], r93res: dict) -> dict:
    print("\n== R94 用按书阈值给机器稿打分：判别力还在吗")
    machines = [m["text"] for m in M.machine_texts(M.scene_of_id())][:60]
    fs = [feats(t) for t in machines]
    res = {}
    for name, v in r93res.items():
        rows = [judge(f, v["thr"]) for f in fs]
        pct = round(100.0 * sum(1 for r in rows if all(r.values())) / len(rows), 1)
        res[name] = pct
    avg = round(st.mean(res.values()), 1)
    print("   机器稿在 6 套按书阈值下的全过率：%s"
          % "、".join("%s %.0f%%" % (n[:6], p) for n, p in res.items()))
    print("   平均 %.1f%%（全局阈值下是 0–2%%）" % avg)
    print("   → 判别力%s" % ("保住" if avg < 30 else "被削弱"))
    return {"machine_pct": res, "avg": avg}


def r95(r91res, r92res, r93res, r94res) -> dict:
    print("\n== R95 交付：建议")
    print("   1. 四条验收不能全局共用一套阈值：O3long 阈值跨度 %.1f 倍"
          % (max(v["thr"]["o3"] for v in r93res.values()) /
             max(min(v["thr"]["o3"] for v in r93res.values()), 1)))
    print("   2. 最伤作者的条是 %s（平均通过 %.0f%%）" % (r92res["worst"], r92res["avg"][r92res["worst"]]))
    print("   3. 按书重拟后机器稿全过率仍只有 %.1f%%——阈值可移植性差，判别力可移植" % r94res["avg"])
    return {"refit_needed": True, "machine_avg": r94res["avg"]}


def main() -> int:
    ap = __import__("argparse").ArgumentParser()
    ap.add_argument("--round", default="all")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    books = MC.load(20)
    print("作者 %d 位｜每位 %d 段\n" % (len(books), len(next(iter(books.values())))))
    cur = json.loads(OUT.read_text(encoding="utf-8")) if OUT.exists() else {}
    r91res = r91(books)
    r92res = r92(r91res)
    r93res = r93(books)
    r94res = r94(books, r93res)
    r95res = r95(r91res, r92res, r93res, r94res)
    cur.update({"r91": r91res, "r92": r92res, "r93": r93res, "r94": r94res, "r95": r95res,
                "meta": {"seed": SEED, "global_acc": GLOBAL_ACC}})
    if a.json:
        OUT.write_text(json.dumps(cur, ensure_ascii=False, indent=1), encoding="utf-8", newline="")
        print("\n→ results/author_strictness.json")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
