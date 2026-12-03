# -*- coding: utf-8 -*-
"""「Bc 高低」与「人评是否觉得不像人」是否同向——预注册的关联检验（票到才出数）。

背景（`plans/90` §3）：Bc（无主小句）在本项目装置上是刘慈欣的 2.4–2.7 倍，但
判者线的经验（§8.4）是「缺陷密度与偏好方向相反」。如果 Bc 真的指示人味，
那么**Bc 越高的组，机器段被选为「更像人」的比例应该越低**。

预注册（收卷前写死，见 `plans/91` §4）：
  H1：池内 n≥6 票的组上，Bc 与「机器被选比例」的 Spearman ρ **< 0**；
  H0：ρ ≥ 0（Bc 不指示人味 / 方向相反）。
判读：只报 ρ 与置换 p，不下「显著/不显著」的二分结论；n 不足即拒答，不硬算。

用法：
    python -X utf8 code/pool_bc_vs_votes.py            # 看状态
    python -X utf8 code/pool_bc_vs_votes.py --json     # 出数并存 results/pool_bc_votes.json
"""
from __future__ import annotations

import argparse
import json
import random
import sys
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

from defect_axes import CJK, rates   # noqa: E402
from make_board import rows_of       # noqa: E402
from h6_summary import resolve       # noqa: E402  「甲/乙 + ord → 臂名」的唯一权威实现

TAG = "pool"
MIN_N = 6
MIN_U = 3      # 每组至少这么多个不同评者，防「同人重复」把 n 灌大


def count_by_item(rows: list[dict], keys: dict) -> tuple[dict, dict, int]:
    """按组统计「机器被选 / 人类被选」，返回 (per, 跳过的坏行数)。

    两个口径坑（2026-12-03 实测）：
    1. 库里 `pick` 存的是**页面位置**「甲/乙」，不是边名；`ord`（'0'/'1' 字符串）决定
       该次展示甲乙是否对调。必须一起还原，否则整体颠倒。
    2. 早先这里直接把原始 pick 与 'a'/'b' 比 —— 等于**每一票都记成「人类」**：
       p_machine 恒 0 ⇒ spearman 退化为 0.0，而它看起来像一份正常读数。
       还原统一走 `h6_summary.resolve`（h7_report.py 同一条实现）。
    回归口径：拿 h6 的真实 28 票（7 人）跑本函数，应得 机器 16 / 人类 12。
    """
    per = defaultdict(Counter)
    per_u = defaultdict(set)
    bad = 0
    for r in rows:
        if r["item"] not in keys:
            continue
        try:
            arm = resolve(keys, r["item"], (r.get("pick") or "").strip(),
                          int(r.get("ord") or 0))
        except (KeyError, ValueError):
            bad += 1
            continue
        per[r["item"]]["机器" if arm != "人类" else "人类"] += 1
        per_u[r["item"]].add(r.get("uid") or "?")
    return per, per_u, bad


def spearman(xs: list[float], ys: list[float]) -> float:
    def rank(v):
        order = sorted(range(len(v)), key=lambda i: v[i])
        r = [0.0] * len(v)
        i = 0
        while i < len(order):
            j = i
            while j + 1 < len(order) and v[order[j + 1]] == v[order[i]]:
                j += 1
            avg = (i + j) / 2.0 + 1
            for k in range(i, j + 1):
                r[order[k]] = avg
            i = j + 1
        return r
    rx, ry = rank(xs), rank(ys)
    n = len(xs)
    mx, my = sum(rx) / n, sum(ry) / n
    num = sum((a - mx) * (b - my) for a, b in zip(rx, ry))
    den = (sum((a - mx) ** 2 for a in rx) * sum((b - my) ** 2 for b in ry)) ** 0.5
    return num / den if den else 0.0


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()

    idx = {}
    for f in ("pool_index.json", "pool_index_v2.json", "pool_index_v3.json"):
        p = ROOT / "results" / f
        if p.exists():
            idx.update(json.loads(p.read_text(encoding="utf-8"))["index"])
    keys = {}
    for d in ("eval_keys", "eval_keys_v2", "eval_keys_v3"):
        for f in (ROOT / "results" / d).glob("pool*_v*.json"):
            keys.update(json.loads(f.read_text(encoding="utf-8")))

    rows = rows_of("select uid,item,pick,ord from eval_answers where tag like 'pool%'")
    per, per_u, bad = count_by_item(rows, keys)
    if bad:
        print("⚠ %d 条票的 item/pick 与答案键对不上，已跳过（不静默吞掉）" % bad)

    # 同人重复：票数够 ≠ 样本够。每组还要有 ≥MIN_U 个不同评者，否则「一个人投 6 次」会伪造出 6 票。
    usable = [it for it, c in per.items()
              if sum(c.values()) >= MIN_N and len(per_u.get(it, ())) >= MIN_U]
    print("票：%d 条 / %d 人；被看到的组 %d 个，其中 n≥%d 且评者≥%d 的 %d 个"
          % (len(rows), len({r["uid"] for r in rows}), len(per), MIN_N, MIN_U, len(usable)))
    if len(usable) < 8:
        print("n≥%d 且评者≥%d 的组不足 8 个（当前 %d），按预注册**拒答**：不做关联估计。"
          % (MIN_N, MIN_U, len(usable)))
        print("下一步：把 /eval/pool/ 发出去收票；票进来后重跑本脚本。")
        return 0

    pts = []
    for it in usable:
        meta = idx.get(it)
        if not meta:
            continue
        f = ROOT / meta["file"]
        if not f.exists():
            continue
        t = f.read_text(encoding="utf-8", errors="replace")
        if len(CJK.findall(t)) < 300:
            continue
        c = per[it]
        n = c["机器"] + c["人类"]
        pts.append({"item": it, "bc": rates(t)["Bc"], "p_machine": c["机器"] / n, "n": n,
                    "device": meta["device"], "scene": meta["scene"]})
    xs = [p["bc"] for p in pts]
    ys = [p["p_machine"] for p in pts]
    rho = spearman(xs, ys)
    rnd = random.Random(2026)
    cnt = 0
    for _ in range(4000):
        rnd.shuffle(xs)
        if abs(spearman(xs, ys)) >= abs(rho):
            cnt += 1
    print("n=%d 组，Bc 与机器被选比例：ρ = %.3f（置换 p≈%.3f）"
          % (len(pts), rho, (cnt + 1) / 4001.0))
    print("预注册方向：ρ < 0 ⇒ Bc 高 = 人评更认不出机器（Bc 指示人味）")
    for dev in sorted({p["device"] for p in pts}):
        sub = [p for p in pts if p["device"] == dev]
        if len(sub) >= 6:
            print("  %s：ρ = %.3f（n=%d）" % (dev, spearman([p["bc"] for p in sub],
                                                         [p["p_machine"] for p in sub]), len(sub)))

    if a.json:
        (ROOT / "results" / "pool_bc_votes.json").write_text(json.dumps(
            {"n_groups": len(pts), "spearman": round(rho, 3),
             "perm_p": round((cnt + 1) / 4001.0, 3), "points": pts},
            ensure_ascii=False, indent=1), encoding="utf-8")
        print("→ results/pool_bc_votes.json")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
