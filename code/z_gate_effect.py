# -*- coding: utf-8 -*-
"""第二十二轮五轮（R111–R115）：在 z 口径下重测 c18b 干预——「8%→50%」是不是阈值造出来的。

plans/132 采纳了 z 口径（人写 73.3% / 机器 5.8% / 长度极差 8.4 点）。
那 plans/123 的结论（靶向 8 + 合并 4，把 c18b 从 8% 抬到 50%）在新口径下还成立吗？

  R111 用 200 段人写锚建 z 基准（四指标 mean/sd）
  R112 c18b 基线：v1 口径 vs z 口径的通过率
  R113 配方后：v1 口径 vs z 口径的通过率
  R114 c18b 失败时是哪一项 z 最大（定位主因）
  R115 交付 plans/133 + 结论（干预效应是不是阈值伪影）

用法：python -X utf8 code/z_gate_effect.py --round all --json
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
import recipe_migrate as RM          # noqa: E402
import rewrite_spec as RS            # noqa: E402
import short_merge as SM             # noqa: E402
from cohesion_repair import metrics as crm  # noqa: E402
import z_gate as ZG                  # noqa: E402

SEED = 20261203
OUT = ROOT / "results" / "z_gate_effect.json"
Z = ZG.Z


def feats(t: str) -> dict:
    m = crm(t)
    return {"o3": m["O3long"], "s1": m["S1"], "sp": m["sent_p90"], "delta": RS.delta(t, 3)}


def r111() -> dict:
    humans = [x["human"] for x in HP.specs()][:200]
    fs = [feats(t) for t in humans]
    stat = ZG.summarise(fs)
    print("== R111 人写锚 z 基准（n=%d）" % len(fs))
    for k, (m, s) in stat.items():
        print("   %-6s 均值 %7.1f｜sd %6.1f" % (k, m, s))
    return {k: [round(m, 1), round(s, 1)] for k, (m, s) in stat.items()}


def eval_set(texts: list[str], stat: dict) -> dict:
    fs = [feats(t) for t in texts]
    zs = [ZG.zscore(f, stat) for f in fs]
    scores = [ZG.score(z) for z in zs]
    v1 = [RS.check(t) for t in texts]
    return {"n": len(texts),
            "v1_pct": round(100.0 * sum(1 for r in v1 if r["all"]) / len(texts), 1),
            "z_pct": round(100.0 * sum(1 for s in scores if s <= Z) / len(texts), 1),
            "score_median": round(st.median(scores), 2),
            "z_median": {k: round(st.median([z[k] for z in zs]), 2) for k in ("o3", "s1", "sp", "delta")},
            "scores": scores}


def r112(drafts: list[str], stat: dict) -> dict:
    print("\n== R112 c18b 基线：v1 口径 vs z 口径")
    res = eval_set(drafts, stat)
    print("   v1 全过 %.1f%%｜z 全过 %.1f%%｜score 中位 %.2f" %
          (res["v1_pct"], res["z_pct"], res["score_median"]))
    print("   z 中位：O3long %+.2f｜S1 %+.2f｜句长 %+.2f｜Δ %+.2f"
          % (res["z_median"]["o3"], res["z_median"]["s1"], res["z_median"]["sp"], res["z_median"]["delta"]))
    return res


def r113(drafts: list[str], stat: dict) -> dict:
    print("\n== R113 配方后（靶向 8 + 合并 4）")
    texts = [RM.apply_recipe(t) for t in drafts]
    res = eval_set(texts, stat)
    print("   v1 全过 %.1f%%｜z 全过 %.1f%%｜score 中位 %.2f" %
          (res["v1_pct"], res["z_pct"], res["score_median"]))
    print("   z 中位：O3long %+.2f｜S1 %+.2f｜句长 %+.2f｜Δ %+.2f"
          % (res["z_median"]["o3"], res["z_median"]["s1"], res["z_median"]["sp"], res["z_median"]["delta"]))
    return res


def r114(drafts: list[str], stat: dict, r112res: dict) -> dict:
    print("\n== R114 c18b 失败时哪一项 z 最大（定位主因）")
    fs = [feats(t) for t in drafts]
    zs = [ZG.zscore(f, stat) for f in fs]
    bad = [(i, ZG.score(z), z) for i, z in enumerate(zs) if ZG.score(z) > Z]
    cnt = {"o3": 0, "s1": 0, "sp": 0, "delta": 0}
    for _i, _s, z in bad:
        key = max(("o3", "s1", "sp", "delta"), key=lambda k: abs(z[k]) if k == "sp" else z[k])
        cnt[key] += 1
    print("   不过的稿 %d 篇｜主因计数 %s" % (len(bad), cnt))
    for k, v in cnt.items():
        if v:
            print("     %-6s 主导 %d 篇" % (k, v))
    return {"n_bad": len(bad), "dominant": cnt}


def r115(r111res, r112res, r113res, r114res) -> dict:
    print("\n== R115 结论：干预效应是不是阈值伪影")
    gain_v1 = r113res["v1_pct"] - r112res["v1_pct"]
    gain_z = r113res["z_pct"] - r112res["z_pct"]
    print("   v1 口径：%.0f%% → %.0f%%（%+.0f 点）" % (r112res["v1_pct"], r113res["v1_pct"], gain_v1))
    print("   z  口径：%.0f%% → %.0f%%（%+.0f 点）" % (r112res["z_pct"], r113res["z_pct"], gain_z))
    same = gain_v1 > 0 and gain_z > 0
    print("   → 两种口径都变好（%s），但幅度差 %.0f 点 ⇒ 效应%s阈值伪影"
          % ("是" if same else "否", gain_v1 - gain_z, "不是纯" if same else "可能是"))
    return {"gain_v1": round(gain_v1, 1), "gain_z": round(gain_z, 1),
            "not_artifact": same}


def main() -> int:
    ap = __import__("argparse").ArgumentParser()
    ap.add_argument("--round", default="all")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    drafts = HP.c18().get("pool_c18b", [])[:12]
    print("c18b %d 篇\n" % len(drafts))
    cur = json.loads(OUT.read_text(encoding="utf-8")) if OUT.exists() else {}
    r111res = r111()
    stat = {k: (v[0], v[1]) for k, v in r111res.items()}
    r112res = r112(drafts, stat)
    r113res = r113(drafts, stat)
    r114res = r114(drafts, stat, r112res)
    r115res = r115(r111res, r112res, r113res, r114res)
    for k in ("r112", "r113"):
        pass
    cur.update({"r111": r111res,
                "r112": {k: v for k, v in r112res.items() if k != "scores"},
                "r113": {k: v for k, v in r113res.items() if k != "scores"},
                "r114": r114res, "r115": r115res,
                "meta": {"seed": SEED, "z": Z}})
    if a.json:
        OUT.write_text(json.dumps(cur, ensure_ascii=False, indent=1), encoding="utf-8", newline="")
        print("\n→ results/z_gate_effect.json")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
