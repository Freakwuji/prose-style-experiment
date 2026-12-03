# -*- coding: utf-8 -*-
"""第二十五轮五轮（R126–R130）：稳健 z 口径——用中位/MAD 代替均值/sd。

O3long 与 S1 的分布是右偏的（人写锚 O3long 均值 599.6、sd 170.6，但中位只有 640…等等，
均值比中位还低，说明左偏）。无论偏哪边，均值/sd 都会被尾部拖走。本批换稳健统计：

  z_x = (x − 中位) / (1.4826 × MAD)

  R126 四项分布的偏度与尾部（锚 200 段）
  R127 MAD-z：6 书人写全过率
  R128 MAD-z：机器 60 篇 + c18b 配方前后
  R129 与 mean/sd 口径对比（通过率、AUC）
  R130 交付 plans/136 + 建议

用法：python -X utf8 code/robust_z.py --round all --json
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
import mix_dose as M                 # noqa: E402
import multi_corpus as MC            # noqa: E402
import recipe_migrate as RM          # noqa: E402
import rewrite_spec as RS            # noqa: E402
import z_gate as ZG                  # noqa: E402

SEED = 20261203
OUT = ROOT / "results" / "robust_z.json"
Z = ZG.Z
KEYS = ("o3", "s1", "sp", "delta")


def med(v: list[float]) -> float:
    return st.median(v)


def mad(v: list[float]) -> float:
    m = med(v)
    return 1.4826 * med([abs(x - m) for x in v]) or 1e-6


def stat_robust(fs: list[dict]) -> dict:
    return {k: (med([f[k] for f in fs]), mad([f[k] for f in fs])) for k in KEYS}


def zr(f: dict, stat: dict) -> dict:
    return {k: (f[k] - stat[k][0]) / stat[k][1] for k in KEYS}


def score(z: dict) -> float:
    return max(z["o3"], z["s1"], abs(z["sp"]), z["delta"])


def r126() -> dict:
    fs = [ZG.feats(x["human"]) for x in HP.specs()[:200]]
    print("== R126 四项分布：均值/中位 vs sd/MAD（锚 200 段）")
    res = {}
    for k in KEYS:
        v = [f[k] for f in fs]
        m, s = st.mean(v), st.pstdev(v)
        md, dv = med(v), mad(v)
        skew = sum(((x - m) / (s or 1e-9)) ** 3 for x in v) / len(v)
        res[k] = {"mean": round(m, 1), "median": round(md, 1), "sd": round(s, 1),
                  "mad": round(dv, 1), "skew": round(skew, 2)}
        print("   %-6s 均值 %7.1f｜中位 %7.1f｜sd %6.1f｜MAD %6.1f｜偏度 %+.2f"
              % (k, m, md, s, dv, skew))
    print("   → sd/MAD 比：%s" % "、".join("%s %.2f" % (k, res[k]["sd"] / res[k]["mad"]) for k in KEYS))
    return res


def r127(books: dict[str, list[str]], cache: dict) -> dict:
    print("\n== R127 MAD-z 口径：人写 6 书（score ≤ %.3f）" % Z)
    res = {}
    for name, fs in cache.items():
        stat = stat_robust(fs)
        # 留一法
        scores = []
        for i, f in enumerate(fs):
            s2 = stat_robust([g for j, g in enumerate(fs) if j != i])
            scores.append(score(zr(f, s2)))
        pct = round(100.0 * sum(1 for x in scores if x <= Z) / len(scores), 1)
        res[name] = {"pass_pct": pct, "score_median": round(med(scores), 2)}
        print("   %-12s 全过 %5.1f%%｜score 中位 %.2f" % (name[:12], pct, res[name]["score_median"]))
    avg = round(st.mean([v["pass_pct"] for v in res.values()]), 1)
    print("   → 平均 %.1f%%（mean/sd 口径是 73.3%%）" % avg)
    return {"per_book": res, "avg": avg}


def r128(cache: dict) -> dict:
    print("\n== R128 MAD-z：机器 60 篇 + c18b")
    machines = [m["text"] for m in M.machine_texts(M.scene_of_id())][:60]
    mfs = [ZG.feats(t) for t in machines]
    anchor_fs = [ZG.feats(x["human"]) for x in HP.specs()[:200]]
    stat = stat_robust(anchor_fs)
    m_pct = round(100.0 * sum(1 for f in mfs if score(zr(f, stat)) <= Z) / len(mfs), 1)
    drafts = HP.c18().get("pool_c18b", [])[:12]
    out = {"machine_pct": m_pct}
    print("   机器 60 篇全过 %.1f%%（mean/sd 口径 5.8%%）" % m_pct)
    for name, texts in (("c18b 基线", drafts), ("c18b 配方后", [RM.apply_recipe(t) for t in drafts])):
        fs = [ZG.feats(t) for t in texts]
        pct = round(100.0 * sum(1 for f in fs if score(zr(f, stat)) <= Z) / len(fs), 1)
        out[name] = pct
        print("   %-10s 全过 %.1f%%（mean/sd 口径 %s%%）"
              % (name, pct, "58.3" if "基线" in name else "75.0"))
    return out


def r129(cache: dict, r127res: dict, r128res: dict) -> dict:
    print("\n== R129 两口径对比")
    machines = [m["text"] for m in M.machine_texts(M.scene_of_id())][:60]
    mfs = [ZG.feats(t) for t in machines]
    anchor_fs = [ZG.feats(x["human"]) for x in HP.specs()[:200]]
    sr, sm = stat_robust(anchor_fs), ZG.summarise(anchor_fs)
    aucs = {}
    for label, stat, fn in (("MAD", sr, zr), ("mean/sd", sm, ZG.zscore)):
        hs = [score(fn(f, stat)) for f in anchor_fs]
        ms = [score(fn(f, stat)) for f in mfs]
        win = 0.0
        n = 0
        for h in hs:
            for m in ms:
                n += 1
                win += 1.0 if h < m else (0.5 if h == m else 0.0)
        aucs[label] = round(win / n, 3)
        print("   %-8s AUC %.3f｜人写全过 %.1f%%｜机器 %.1f%%"
              % (label, aucs[label],
                 r127res["avg"] if label == "MAD" else 73.3,
                 r128res["machine_pct"] if label == "MAD" else 5.8))
    print("   → MAD 口径 %s" % ("更好" if aucs["MAD"] > aucs["mean/sd"] else "没有更好"))
    return aucs


def r130(r126res, r127res, r128res, r129res) -> dict:
    print("\n== R130 建议")
    print("   sd/MAD 比最大的是 %s（%.2f）——尾部最重，最该用稳健统计"
          % max(((k, v["sd"] / v["mad"]) for k, v in r126res.items()), key=lambda x: x[1]))
    print("   MAD 口径：人写 %.1f%%｜机器 %.1f%%｜AUC %.3f"
          % (r127res["avg"], r128res["machine_pct"], r129res["MAD"]))
    print("   c18b：基线 %.0f%% → 配方 %.0f%%" % (r128res["c18b 基线"], r128res["c18b 配方后"]))
    return {"human": r127res["avg"], "machine": r128res["machine_pct"],
            "auc": r129res["MAD"], "c18b_before": r128res["c18b 基线"],
            "c18b_after": r128res["c18b 配方后"]}


def main() -> int:
    ap = __import__("argparse").ArgumentParser()
    ap.add_argument("--round", default="all")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    books = MC.load(20)
    cache = {name: [ZG.feats(t) for t in texts] for name, texts in books.items()}
    print("书 %d 本 × %d 段\n" % (len(books), len(next(iter(cache.values())))))
    cur = json.loads(OUT.read_text(encoding="utf-8")) if OUT.exists() else {}
    r126res = r126()
    r127res = r127(books, cache)
    r128res = r128(cache)
    r129res = r129(cache, r127res, r128res)
    r130res = r130(r126res, r127res, r128res, r129res)
    cur.update({"r126": r126res, "r127": r127res, "r128": r128res, "r129": r129res, "r130": r130res,
                "meta": {"seed": SEED, "z": Z}})
    if a.json:
        OUT.write_text(json.dumps(cur, ensure_ascii=False, indent=1), encoding="utf-8", newline="")
        print("\n→ results/robust_z.json")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
