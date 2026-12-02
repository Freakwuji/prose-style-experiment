# -*- coding: utf-8 -*-
"""R63（零 API）：把"刘慈欣"问句（L）下的所有两两对比汇总成 Bradley–Terry 排序。

只用 L 问句的读数（H 问句与 S 问句单独处理，混入会污染刻度）。
每个记录贡献一次 Bernoulli 观测：左臂是否获胜。
"""
from __future__ import annotations

import json
import math
import sys
from pathlib import Path

import numpy as np
from scipy.optimize import minimize

ROOT = Path(__file__).resolve().parent.parent
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

P50 = ROOT / "results" / "program_r50.json"
P51 = ROOT / "results" / "program_r51.json"
P52 = ROOT / "results" / "program_r52.json"
P53 = ROOT / "results" / "program_r53.json"
OUT = ROOT / "results" / "bt_r63.json"


def load(p: Path) -> dict:
    return json.loads(p.read_text(encoding="utf-8")).get("data", {}) if p.exists() else {}


def obs_from(recs: dict, left: str, right: str, flag="left_is_A", need_frame: str | None = None):
    out = []
    for k, v in recs.items():
        if not isinstance(v, dict) or k == "summary":
            continue
        if need_frame and f"|{need_frame}|" not in k:
            continue
        p = v.get("pick")
        if p not in ("A", "B"):
            continue
        la = v.get(flag, True)
        out.append((left, right, 1 if ((p == "A") if la else (p == "B")) else 0))
    return out


def main() -> int:
    d50, d51, d52, d53 = load(P50), load(P51), load(P52), load(P53)
    O = []
    O += obs_from(d50.get("R29", {}), "d", "q", "d_is_A")
    O += obs_from(d50.get("R30", {}), "c", "t")
    O += obs_from(d52.get("R38", {}), "c", "t")
    O += obs_from(d53.get("R43", {}), "r44", "t", need_frame="L")
    O += obs_from(d53.get("R44", {}), "r44", "c", need_frame="L")
    O += obs_from(d53.get("R45", {}), "real", "r44", need_frame="L")
    O += obs_from(d53.get("R46", {}), "real", "t", need_frame="L")
    O += obs_from(d53.get("R48", {}), "r44", "t", need_frame="L")
    O += obs_from(d53.get("R51", {}), "real", "r44", need_frame="L")
    O += obs_from(d53.get("R56", {}), "r44", "t", need_frame="L")
    O += obs_from(d53.get("R57", {}), "r44", "d", need_frame="L")
    O += obs_from(d53.get("R58", {}), "r44", "q", need_frame="L")
    if d53.get("R61"):
        O += obs_from(d53.get("R61", {}), "real", "d", need_frame="L")
    arms = sorted({a for o in O for a in o[:2]})
    idx = {a: i for i, a in enumerate(arms)}
    print(f"观测数 {len(O)}，臂 {arms}")

    def nll(theta):
        t = np.concatenate([[0.0], theta])          # real 固定为 0 作基准
        s = 0.0
        for L, R, y in O:
            dlt = t[idx[L]] - t[idx[R]]
            # y=1: sigmoid(dlt); y=0: sigmoid(-dlt)
            s -= math.log(1 / (1 + math.exp(-dlt))) if y else math.log(1 / (1 + math.exp(dlt)))
        return s

    theta0 = np.zeros(len(arms) - 1)
    res = minimize(nll, theta0, method="BFGS")
    t = np.concatenate([[0.0], res.x])
    # 以最高者为 0 重排
    order = sorted(arms, key=lambda a: -t[idx[a]])
    top = t[idx[order[0]]]
    print(f"\n=== Bradley–Terry 排序（L 问句，对数强度，以最强为 0）===")
    for a in order:
        print(f"  {a:<6} {t[idx[a]] - top:+.2f}")
    # 简单 bootstrap 给顺序稳定性
    rng = np.random.default_rng(0)
    wins = {a: 0 for a in arms}
    for _ in range(400):
        sample = [O[i] for i in rng.integers(0, len(O), len(O))]
        def nll2(th):
            tt = np.concatenate([[0.0], th]); s = 0.0
            for L, R, y in sample:
                dlt = tt[idx[L]] - tt[idx[R]]
                s -= math.log(1 / (1 + math.exp(-dlt))) if y else math.log(1 / (1 + math.exp(dlt)))
            return s
        r = minimize(nll2, theta0, method="BFGS")
        tt = np.concatenate([[0.0], r.x])
        wins[sorted(arms, key=lambda a: -tt[idx[a]])[0]] += 1
    print("\n  bootstrap（400 次）中排名第一的频率：",
          {a: round(c / 400, 2) for a, c in wins.items() if c})
    OUT.write_text(json.dumps({"arms": arms, "strength": {a: float(t[idx[a]] - top) for a in arms},
                               "n_obs": len(O)}, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"\n→ {OUT.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
