# -*- coding: utf-8 -*-
"""第二十四轮五轮（R121–R125）：用同一把尺子（z 口径）给所有干预排名。

前面各批的「提升 X 点」是在不同口径下量的（v1 阈值 / z / 双闸门），不能直接比较。
本批把今晚试过的干预全部放到 z 口径下重测：

  I0 基线｜I1 靶向8对｜I2 局部合并4｜I3 两者｜I4 造长句2处｜I5 换3段（作弊参照）

  R121 c18b 12 篇：六种干预的 z 通过率与 score 中位
  R122 wave3 60 篇：同样六种
  R123 排名一致性：v1 口径的增益 vs z 口径的增益（Spearman）
  R124 改动量 vs 收益（成本代理）
  R125 交付 plans/135 + 排行榜

用法：python -X utf8 code/z_leaderboard.py --round all --json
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

import hard_pack as HP               # noqa: E402
import long_forge as LF              # noqa: E402
import mix_dose as M                 # noqa: E402
import para_rewrite as PR            # noqa: E402
import recipe_migrate as RM          # noqa: E402
import rewrite_spec as RS            # noqa: E402
import short_merge as SM             # noqa: E402
import z_gate as ZG                  # noqa: E402
from cohesion import hz, split_sents  # noqa: E402
from cohesion_repair import metrics as crm  # noqa: E402

SEED = 20261203
OUT = ROOT / "results" / "z_leaderboard.json"
Z = ZG.Z


def feats(t: str) -> dict:
    m = crm(t)
    return {"o3": m["O3long"], "s1": m["S1"], "sp": m["sent_p90"], "delta": RS.delta(t, 3)}


def anchor_stat() -> dict:
    return ZG.summarise([feats(x["human"]) for x in HP.specs()[:200]])


INTERVENTIONS = [
    ("I0 基线", lambda t: t),
    ("I1 靶向8对", lambda t: RS.targeted(t, 8, random.Random(SEED))),
    ("I2 合并4", lambda t: SM.merge_short(t, 4)),
    ("I3 靶向8+合并4", lambda t: RM.apply_recipe(t)),
    ("I4 造长句2", lambda t: LF.forge(t, 2)),
    ("I5 换3段(作弊)", lambda t: PR.swap_worst(t, 3, PR.human_paras())),
]


def eval_set(texts: list[str], stat: dict) -> dict:
    fs = [feats(t) for t in texts]
    zs = [ZG.zscore(f, stat) for f in fs]
    scores = [ZG.score(z) for z in zs]
    v1 = [RS.check(t) for t in texts]
    return {"z_pct": round(100.0 * sum(1 for s in scores if s <= Z) / len(texts), 1),
            "v1_pct": round(100.0 * sum(1 for r in v1 if r["all"]) / len(texts), 1),
            "score_median": round(st.median(scores), 2)}


def rank_on(texts: list[str], stat: dict, label: str) -> dict:
    print("\n== %s（n=%d）" % (label, len(texts)))
    rows = {}
    base_texts = texts
    for name, fn in INTERVENTIONS:
        cur = [fn(t) for t in base_texts]
        r = eval_set(cur, stat)
        r["char_ratio"] = round(st.mean([len(hz(c)) / max(len(hz(b)), 1) for c, b in zip(cur, base_texts)]), 3)
        rows[name] = r
        print("   %-14s z 通过 %5.1f%%｜v1 %5.1f%%｜score 中位 %.2f｜字数比 %.3f"
              % (name, r["z_pct"], r["v1_pct"], r["score_median"], r["char_ratio"]))
    best = max(rows.items(), key=lambda kv: kv[1]["z_pct"])
    print("   → z 口径第一名：**%s**（%.1f%%，基线 %.1f%%）"
          % (best[0], best[1]["z_pct"], rows["I0 基线"]["z_pct"]))
    return rows


def r121(stat: dict) -> dict:
    drafts = HP.c18().get("pool_c18b", [])[:12]
    return rank_on(drafts, stat, "R121 c18b 12 篇")


def r122(stat: dict) -> dict:
    machines = [m["text"] for m in M.machine_texts(M.scene_of_id())][:60]
    return rank_on(machines, stat, "R122 wave3 60 篇")


def spearman(a: list[float], b: list[float]) -> float:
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


def r123(r121res: dict, r122res: dict) -> dict:
    print("\n== R123 排名一致性：v1 口径 vs z 口径")
    out = {}
    for label, rows in (("c18b", r121res), ("wave3", r122res)):
        base_v1 = rows["I0 基线"]["v1_pct"]
        base_z = rows["I0 基线"]["z_pct"]
        names = [k for k in rows if k != "I0 基线"]
        gv = [rows[k]["v1_pct"] - base_v1 for k in names]
        gz = [rows[k]["z_pct"] - base_z for k in names]
        rho = spearman(gv, gz)
        out[label] = {"rho": rho, "gains_v1": dict(zip(names, gv)), "gains_z": dict(zip(names, gz))}
        print("   %-6s Spearman ρ = %+.3f" % (label, rho))
        for k in names:
            print("     %-14s v1 %+5.1f 点｜z %+5.1f 点" % (k, rows[k]["v1_pct"] - base_v1,
                                                       rows[k]["z_pct"] - base_z))
    return out


def r124(r121res: dict, r122res: dict) -> dict:
    print("\n== R124 改动量 vs 收益（成本代理 = 字数比）")
    out = {}
    for label, rows in (("c18b", r121res), ("wave3", r122res)):
        base = rows["I0 基线"]
        pts = [(k, v["z_pct"] - base["z_pct"], abs(v["char_ratio"] - 1.0)) for k, v in rows.items()
               if k != "I0 基线"]
        pts.sort(key=lambda x: -x[1])
        print("   %-6s 收益最高：%s（%+.1f 点，改动 %.1f%%）"
              % (label, pts[0][0], pts[0][1], 100 * pts[0][2]))
        out[label] = [{"name": a, "gain_z": b, "char_change": round(c, 3)} for a, b, c in pts]
    return out


def r125(r121res, r122res, r123res, r124res) -> dict:
    print("\n== R125 排行榜（z 口径，跨两个稿集平均）")
    names = [k for k in r121res]
    board = []
    for k in names:
        avg = round(st.mean([r121res[k]["z_pct"], r122res[k]["z_pct"]]), 1)
        gain = round(st.mean([r121res[k]["z_pct"] - r121res["I0 基线"]["z_pct"],
                              r122res[k]["z_pct"] - r122res["I0 基线"]["z_pct"]]), 1)
        board.append({"name": k, "z_avg": avg, "gain_avg": gain})
    board.sort(key=lambda x: -x["z_avg"])
    for i, b in enumerate(board, 1):
        print("   %d. %-14s 平均 z 通过 %5.1f%%｜平均增益 %+5.1f 点" % (i, b["name"], b["z_avg"], b["gain_avg"]))
    return {"board": board, "rho_c18b": r123res["c18b"]["rho"], "rho_wave3": r123res["wave3"]["rho"]}


def main() -> int:
    ap = __import__("argparse").ArgumentParser()
    ap.add_argument("--round", default="all")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    stat = anchor_stat()
    print("z 基准：200 段人写锚｜阈值 %.3f\n" % Z)
    cur = json.loads(OUT.read_text(encoding="utf-8")) if OUT.exists() else {}
    r121res = r121(stat)
    r122res = r122(stat)
    r123res = r123(r121res, r122res)
    r124res = r124(r121res, r122res)
    r125res = r125(r121res, r122res, r123res, r124res)
    cur.update({"r121": r121res, "r122": r122res, "r123": r123res, "r124": r124res, "r125": r125res,
                "meta": {"seed": SEED, "z": Z}})
    if a.json:
        OUT.write_text(json.dumps(cur, ensure_ascii=False, indent=1), encoding="utf-8", newline="")
        print("\n→ results/z_leaderboard.json")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
