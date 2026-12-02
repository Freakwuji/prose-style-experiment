# -*- coding: utf-8 -*-
"""R76（零 API）：更新 Bradley–Terry —— 纳入 d_uneven / d_spec 后的全臂排序。"""
from __future__ import annotations

import json
import math
import sys
from pathlib import Path

import numpy as np
from scipy.optimize import minimize

ROOT = Path(__file__).resolve().parent.parent
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
import bt_r63 as B  # noqa: E402

OUT = ROOT / "results" / "bt_r76.json"


def main() -> int:
    d50, d52, d53 = B.load(B.P50), B.load(B.P52), B.load(B.P53)
    O = []
    O += B.obs_from(d50.get("R29", {}), "d", "q", "d_is_A")
    O += B.obs_from(d50.get("R30", {}), "c", "t")
    O += B.obs_from(d52.get("R38", {}), "c", "t")
    O += B.obs_from(d53.get("R43", {}), "r44", "t", need_frame="L")
    O += B.obs_from(d53.get("R44", {}), "r44", "c", need_frame="L")
    O += B.obs_from(d53.get("R45", {}), "real", "r44", need_frame="L")
    O += B.obs_from(d53.get("R46", {}), "real", "t", need_frame="L")
    O += B.obs_from(d53.get("R48", {}), "r44", "t", need_frame="L")
    O += B.obs_from(d53.get("R51", {}), "real", "r44", need_frame="L")
    O += B.obs_from(d53.get("R56", {}), "r44", "t", need_frame="L")
    O += B.obs_from(d53.get("R57", {}), "r44", "d", need_frame="L")
    O += B.obs_from(d53.get("R58", {}), "r44", "q", need_frame="L")
    O += B.obs_from(d53.get("R61", {}), "real", "d", need_frame="L")
    O += B.obs_from(d53.get("R68", {}), "d_uneven", "d", need_frame="L")
    O += B.obs_from(d53.get("R70d", {}), "d_spec", "d", need_frame="L")
    O += B.obs_from(d53.get("R70u", {}), "d_spec", "d_uneven", need_frame="L")
    O += B.obs_from(d53.get("R72", {}), "real", "d_uneven", need_frame="L")
    O += B.obs_from(d53.get("R73", {}), "d_uneven", "r44", need_frame="L")
    O += B.obs_from(d53.get("R75", {}), "real", "d_spec", need_frame="L")
    arms = sorted({a for o in O for a in o[:2]})
    idx = {a: i for i, a in enumerate(arms)}
    print(f"观测数 {len(O)}，臂 {arms}")

    def nll(theta):
        t = np.concatenate([[0.0], theta])
        s = 0.0
        for L, R, y in O:
            dlt = t[idx[L]] - t[idx[R]]
            s -= math.log(1 / (1 + math.exp(-dlt))) if y else math.log(1 / (1 + math.exp(dlt)))
        return s

    res = minimize(nll, np.zeros(len(arms) - 1), method="BFGS")
    t = np.concatenate([[0.0], res.x])
    order = sorted(arms, key=lambda a: -t[idx[a]])
    top = t[idx[order[0]]]
    print("\n=== BT 排序（L 问句，最强为 0）===")
    for a in order:
        print(f"  {a:<10} {t[idx[a]] - top:+.2f}")
    rng = np.random.default_rng(1)
    first = {a: 0 for a in arms}
    for _ in range(400):
        smp = [O[i] for i in rng.integers(0, len(O), len(O))]
        def nll2(th):
            tt = np.concatenate([[0.0], th]); s = 0.0
            for L, R, y in smp:
                dlt = tt[idx[L]] - tt[idx[R]]
                s -= math.log(1 / (1 + math.exp(-dlt))) if y else math.log(1 / (1 + math.exp(dlt)))
            return s
        r = minimize(nll2, np.zeros(len(arms) - 1), method="BFGS")
        tt = np.concatenate([[0.0], r.x])
        first[sorted(arms, key=lambda a: -tt[idx[a]])[0]] += 1
    print("\n  bootstrap 第一名频率：", {a: round(c / 400, 2) for a, c in first.items() if c})
    OUT.write_text(json.dumps({"arms": arms, "strength": {a: float(t[idx[a]] - top) for a in arms},
                               "n_obs": len(O)}, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"\n→ {OUT.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
