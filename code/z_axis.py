# -*- coding: utf-8 -*-
"""第二十六轮五轮（R131–R135）：复合 z 里哪一项在干活——单项贡献拆解。

plans/132 只报了复合 score 的 AUC 0.881，不知道四项谁在区分人机。
本批拆开算：单项 z 的 AUC（含两方向）、单项通过率、去掉一项后的复合 AUC。

  R131 单项 z 的 AUC（单向 / 双侧 |z|）
  R132 单项通过率（z ≤ 1.645 与 |z| ≤ 1.645）
  R133 去掉任一项后的复合 AUC（贡献量）
  R134 与 v1 绝对阈值口径的单项 AUC 对比
  R135 交付 plans/137 + 守卫优先级

用法：python -X utf8 code/z_axis.py --round all --json
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import hard_pack as HP               # noqa: E402
import mix_dose as M                 # noqa: E402
import z_gate as ZG                  # noqa: E402

SEED = 20261203
OUT = ROOT / "results" / "z_axis.json"
Z = ZG.Z
KEYS = ("o3", "s1", "sp", "delta")


def one(z: dict, k: str) -> float:
    """单向：越大越差。"""
    return z[k]


def two(z: dict, k: str) -> float:
    """双侧：偏离越大越差。"""
    return abs(z[k])


def auc(hs: list[float], ms: list[float]) -> float:
    win, n = 0.0, 0
    for h in hs:
        for m in ms:
            n += 1
            win += 1.0 if h < m else (0.5 if h == m else 0.0)
    return round(win / n, 3)


def r131(hs: list[dict], ms: list[dict], stat: dict) -> dict:
    print("== R131 单项 z 的 AUC（人写 %d vs 机器 %d）" % (len(hs), len(ms)))
    print("   %-6s %8s %8s" % ("项", "单向", "双侧|z|"))
    res = {}
    for k in KEYS:
        a1 = auc([one(ZG.zscore(h, stat), k) for h in hs], [one(ZG.zscore(m, stat), k) for m in ms])
        a2 = auc([two(ZG.zscore(h, stat), k) for h in hs], [two(ZG.zscore(m, stat), k) for m in ms])
        res[k] = {"one_sided": a1, "two_sided": a2}
        print("   %-6s %8.3f %8.3f" % (k, a1, a2))
    best = max(res.items(), key=lambda kv: kv[1]["two_sided"])
    print("   → 双侧最强：%s（%.3f）" % (best[0], best[1]["two_sided"]))
    print("   → 注意 S1 单向 AUC 只有 %.3f：机器稿 S1 比人写**更低**，单向上界抓不到它"
          % res["s1"]["one_sided"])
    return res


def r132(hs: list[dict], ms: list[dict], stat: dict) -> dict:
    print("\n== R132 单项通过率（z ≤ %.3f / |z| ≤ %.3f）" % (Z, Z))
    res = {}
    for k in KEYS:
        h1 = round(100.0 * sum(1 for h in hs if one(ZG.zscore(h, stat), k) <= Z) / len(hs), 1)
        m1 = round(100.0 * sum(1 for m in ms if one(ZG.zscore(m, stat), k) <= Z) / len(ms), 1)
        h2 = round(100.0 * sum(1 for h in hs if two(ZG.zscore(h, stat), k) <= Z) / len(hs), 1)
        m2 = round(100.0 * sum(1 for m in ms if two(ZG.zscore(m, stat), k) <= Z) / len(ms), 1)
        res[k] = {"one": [h1, m1], "two": [h2, m2]}
        print("   %-6s 单向 人 %5.1f%%/机 %5.1f%%｜双侧 人 %5.1f%%/机 %5.1f%%"
              % (k, h1, m1, h2, m2))
    return res


def r133(hs: list[dict], ms: list[dict], stat: dict) -> dict:
    print("\n== R133 去掉任一项：复合 AUC 的变化（复合用双侧）")
    full = auc([ZG.score(ZG.zscore(h, stat)) for h in hs], [ZG.score(ZG.zscore(m, stat)) for m in ms])
    res = {"full": full}
    print("   全四项 AUC %.3f" % full)
    for drop in KEYS:
        rest = [k for k in KEYS if k != drop]
        f = lambda z, rest=rest: max(two(z, k) for k in rest)  # noqa: E731
        a = auc([f(ZG.zscore(h, stat)) for h in hs], [f(ZG.zscore(m, stat)) for m in ms])
        res[drop] = {"auc_without": a, "delta": round(full - a, 3)}
        print("   去掉 %-6s AUC %.3f（掉 %.3f）" % (drop, a, full - a))
    best = max(((k, v["delta"]) for k, v in res.items() if k != "full"), key=lambda kv: kv[1])
    print("   → 贡献最大的是 %s（去掉后掉 %.3f）" % (best[0], best[1]))
    return res


def r134(hs: list[dict], ms: list[dict]) -> dict:
    print("\n== R134 v1 绝对阈值口径的单项 AUC（对照）")
    v1 = {"o3": lambda f: f["o3"] / 824.0,
          "s1": lambda f: f["s1"] / 143.0,
          "sp": lambda f: abs(f["sp"] - 65) / 25.0,
          "delta": lambda f: f["delta"] / 117.0}
    res = {}
    for k in KEYS:
        a = auc([v1[k](h) for h in hs], [v1[k](m) for m in ms])
        res[k] = a
        print("   %-6s AUC %.3f" % (k, a))
    return res


def r135(r131res, r132res, r133res, r134res) -> dict:
    print("\n== R135 守卫优先级（按双侧单项 AUC 排）")
    order = sorted(KEYS, key=lambda k: -r131res[k]["two_sided"])
    for i, k in enumerate(order, 1):
        print("   %d. %-6s 双侧AUC %.3f｜单向 %.3f｜复合掉 %.3f"
              % (i, k, r131res[k]["two_sided"], r131res[k]["one_sided"], r133res[k]["delta"]))
    print("   → 主判据 O3long；S1 必须改双侧（机器是「连接词过少」而非过多）")
    return {"order": order, "top": order[0], "second": order[1], "full_auc": r133res["full"],
            "s1_one_sided": r131res["s1"]["one_sided"], "s1_two_sided": r131res["s1"]["two_sided"]}


def main() -> int:
    ap = __import__("argparse").ArgumentParser()
    ap.add_argument("--round", default="all")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    hs = [ZG.feats(x["human"]) for x in HP.specs()[:200]]
    ms = [ZG.feats(m["text"]) for m in M.machine_texts(M.scene_of_id())][:60]
    stat = ZG.summarise(hs)
    cur = json.loads(OUT.read_text(encoding="utf-8")) if OUT.exists() else {}
    r131res = r131(hs, ms, stat)
    r132res = r132(hs, ms, stat)
    r133res = r133(hs, ms, stat)
    r134res = r134(hs, ms)
    r135res = r135(r131res, r132res, r133res, r134res)
    cur.update({"r131": r131res, "r132": r132res, "r133": r133res,
                "r134": r134res, "r135": r135res, "meta": {"seed": SEED, "z": Z}})
    if a.json:
        OUT.write_text(json.dumps(cur, ensure_ascii=False, indent=1), encoding="utf-8", newline="")
        print("\n→ results/z_axis.json")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
