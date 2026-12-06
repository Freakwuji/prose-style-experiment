"""三仪器一致性矩阵：**AUC / |d| / r** 在同一个（同口径切窗、缓存特征）空间里同向还是矛盾。

数据全用缓存：`qq_human_win_feats.json`（人类 2032）+ `qq_M_win_feats.json`（机器 478）。
输出 `results/qq_instr_matrix.json`。
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
from qq_author_auc import half_auc  # noqa: E402

WIN = ROOT / "results" / "qq_human_win_feats.json"
MCACHE = ROOT / "results" / "qq_M_win_feats.json"
SYM = ROOT / "results" / "qq_knn_sym.json"
OUT = ROOT / "results" / "qq_instr_matrix.json"


def z(H: np.ndarray, X: np.ndarray) -> np.ndarray:
    return (X - H.mean(0)) / H.std(0, ddof=1)


def main() -> int:
    d = json.loads(WIN.read_text(encoding="utf-8"))
    names = list(d)
    Hs = {a: np.array(v, float) for a, v in d.items()}
    H = np.vstack(list(Hs.values()))
    M = np.array(json.loads(MCACHE.read_text(encoding="utf-8"))["x"], float)
    sym = json.loads(SYM.read_text(encoding="utf-8"))
    mu, sd = H.mean(0), H.std(0, ddof=1)

    print("=== 仪器 1：|d|（标准化平移量的 L2 范数）===")
    dd = {}
    for a, v in Hs.items():
        dd[a] = float(np.linalg.norm((v.mean(0) - mu) / sd))
        print("  %-4s |d|(该作者 vs 全体) %.3f" % (a, dd[a]))
    dd["机器"] = float(np.linalg.norm((M.mean(0) - mu) / sd))
    print("  机器 |d| %.3f" % dd["机器"])
    hi_d = max(v for k, v in dd.items() if k != "机器")
    print("  ⇒ 机器 %s 人类上界 %.3f" % ("高于" if dd["机器"] > hi_d else "不高于", hi_d))

    print("\n=== 仪器 2：AUC（机器 vs 单个作者 / 作者对作者）===")
    auc = {}
    for a, v in Hs.items():
        auc["机器 vs %s" % a] = float(half_auc(v, M, 240, seed=777))
    from itertools import combinations
    for a, b in combinations(names, 2):
        auc["%s vs %s" % (a, b)] = float(half_auc(Hs[a], Hs[b], 120, seed=71))
    for k, v in sorted(auc.items(), key=lambda kv: kv[1]):
        print("  %-16s %.4f" % (k, v))
    mach = [v for k, v in auc.items() if k.startswith("机器")]
    hum = [v for k, v in auc.items() if not k.startswith("机器")]
    print("  机器 max %.4f ｜ 人类对 min %.4f ⇒ 机器%s人类带内"
          % (max(mach), min(hum), "仍在" if max(mach) <= max(hum) else "超出"))

    print("\n=== 仪器 3：r（对称版，来自 qq_knn_sym）===")
    for a, v in sym["bands"].items():
        print("  %-4s r %.3f" % (a, v["r"]))
    print("  机器 r %.3f  CI %s ⇒ %s"
          % (sym["machine"]["r"], [round(x, 3) for x in sym["machine"]["ci"]], sym["verdict"]))

    print("\n=== 一致性判定 ===")
    same = (max(mach) <= max(hum)) and (dd["机器"] > hi_d) and (sym["machine"]["ci"][0] > sym["hi_ci"])
    print("AUC：机器%s人类带内 ｜ |d|：机器%s人类上界 ｜ r：机器%s人类带内"
          % ("在" if max(mach) <= max(hum) else "不在",
             "高于" if dd["机器"] > hi_d else "不高于",
             "在" if sym["machine"]["ci"][0] <= sym["hi_ci"] else "不在"))
    print("⇒ 三仪器 %s" % ("互相矛盾：排序上带内，距离/密度上带外" if not same else "一致"))

    OUT.write_text(json.dumps({"abs_d": dd, "auc": auc,
                               "r": {"bands": {a: v["r"] for a, v in sym["bands"].items()},
                                     "machine": sym["machine"]["r"],
                                     "machine_ci": sym["machine"]["ci"],
                                     "band_hi_ci": sym["hi_ci"]}},
                              ensure_ascii=False, indent=1), encoding="utf-8")
    print("已写 %s" % OUT.name)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
