# -*- coding: utf-8 -*-
"""第十六轮五轮（R76–R80）：配方能不能迁移——把「靶向 8 对 + 合并 b=4」用到别的稿上。

`plans/123` 的配方是在 c18b 12 篇上选出来的（8%→50%），有过拟合风险。
本批把它搬到两组没参与调参的稿上：

  R76 wave3 60 篇基线（四条验收）
  R77 配方迁移：靶向 8 + 合并 b=4 → 四条验收变化（逐篇配对）
  R78 跨语料迁移：xauth v01–v04 机侧（网文底稿）
  R79 消融：只靶向 / 只合并 / 两者
  R80 交付 plans/126 + 配方说明书（参数 + 红线 + 何时不该用）

用法：python -X utf8 code/recipe_migrate.py --round all --json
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

import gate_final as GF              # noqa: E402
import hard_pack as HP               # noqa: E402
import mix_dose as M                 # noqa: E402
import rewrite_spec as RS            # noqa: E402
import short_merge as SM             # noqa: E402

SEED = 20261203
OUT = ROOT / "results" / "recipe_migrate.json"


def apply_recipe(t: str, pairs: int = 8, budget: int = 4) -> str:
    rng = random.Random(SEED)
    return SM.merge_short(RS.targeted(t, pairs, rng), budget)


def summarize(name: str, texts: list[str]) -> dict:
    rows = [RS.check(t) for t in texts]
    pct = {q: round(100.0 * sum(1 for r in rows if r[q]) / len(rows), 1)
           for q in ("o3", "sp", "delta", "s1", "all")}
    print("   %-14s n=%3d｜O3long %5.1f%%｜句长 %5.1f%%｜Δ %5.1f%%｜S1 %5.1f%%｜全过 %5.1f%%"
          % (name, len(rows), pct["o3"], pct["sp"], pct["delta"], pct["s1"], pct["all"]))
    return {"n": len(rows), "pct": pct,
            "median": {"O3long": round(st.median([r["O3long"] for r in rows])),
                       "sent_p90": st.median([r["sent_p90"] for r in rows]),
                       "delta": round(st.median([r["delta"] for r in rows]))}}


def r76(machines: list[str]) -> dict:
    print("== R76 wave3 60 篇基线（这些稿没参与配方调参）")
    return summarize("wave3 基线", machines[:60])


def r77(machines: list[str]) -> dict:
    print("\n== R77 配方迁移到 wave3")
    texts = [apply_recipe(t) for t in machines[:60]]
    res = summarize("wave3+配方", texts)
    base = [RS.check(t) for t in machines[:60]]
    new = [RS.check(t) for t in texts]
    gains = {q: round(100.0 * sum(1 for a, b in zip(base, new) if b[q] and not a[q]) / len(base), 1)
             for q in ("o3", "sp", "delta", "all")}
    print("   → 逐篇新增通过：O3long %+.1f%%｜句长 %+.1f%%｜Δ %+.1f%%｜全过 %+.1f%%"
          % (gains["o3"], gains["sp"], gains["delta"], gains["all"]))
    return {"all": res, "gains": gains}


def r78() -> dict:
    print("\n== R78 跨语料迁移：xauth v01–v04 机侧（网文底稿）")
    packs = GF.pack_texts()
    res = {}
    for tag in ("xauth_v01", "xauth_v02", "xauth_v03", "xauth_v04"):
        if tag not in packs:
            continue
        mix = packs[tag]["mix"]
        base = RS.check(mix[0]) if mix else {}
        before = summarize(tag + " 基线", mix)
        after = summarize(tag + " +配方", [apply_recipe(t) for t in mix])
        res[tag] = {"before": before["pct"], "after": after["pct"]}
    return res


def r79(machines: list[str]) -> dict:
    print("\n== R79 消融（wave3 60 篇）")
    res = {}
    variants = {"只靶向8": lambda t: RS.targeted(t, 8, random.Random(SEED)),
                "只合并4": lambda t: SM.merge_short(t, 4),
                "两者": apply_recipe}
    for name, fn in variants.items():
        res[name] = summarize(name, [fn(t) for t in machines[:60]])["pct"]
    return res


def r80(r76res, r77res, r78res, r79res) -> dict:
    print("\n== R80 交付：配方说明书的数据结论")
    b = r76res["pct"]["all"]
    a = r77res["all"]["pct"]["all"]
    print("   wave3 全过率 %.1f%% → %.1f%%（%+.1f 点）" % (b, a, a - b))
    trans = []
    for tag, v in r78res.items():
        trans.append("%s %.0f%%→%.0f%%" % (tag[-3:], v["before"]["all"], v["after"]["all"]))
    print("   跨语料（网文）：%s" % "、".join(trans))
    best = max(r79res.items(), key=lambda kv: kv[1]["all"])
    print("   消融最佳：%s（全过 %.0f%%）" % (best[0], best[1]["all"]))
    ok = a > b + 10
    print("   → 配方%s迁移" % ("可" if ok else "不能直接"))
    return {"wave3_before": b, "wave3_after": a, "delta_pp": round(a - b, 1),
            "xauth": {k: [v["before"]["all"], v["after"]["all"]] for k, v in r78res.items()},
            "ablation_best": best[0], "transferable": ok}


def main() -> int:
    ap = __import__("argparse").ArgumentParser()
    ap.add_argument("--round", default="all")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    machines = [m["text"] for m in M.machine_texts(M.scene_of_id())][:60]
    print("wave3 %d 篇\n" % len(machines))
    cur = json.loads(OUT.read_text(encoding="utf-8")) if OUT.exists() else {}
    r76res = r76(machines)
    r77res = r77(machines)
    r78res = r78()
    r79res = r79(machines)
    r80res = r80(r76res, r77res, r78res, r79res)
    cur.update({"r76": r76res, "r77": r77res, "r78": r78res, "r79": r79res, "r80": r80res,
                "meta": {"seed": SEED, "n_wave3": len(machines)}})
    if a.json:
        OUT.write_text(json.dumps(cur, ensure_ascii=False, indent=1), encoding="utf-8", newline="")
        print("\n→ results/recipe_migrate.json")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
