"""qq_d —— 批次"离人类距离"一键诊断（P9/P10 的交付物）。

用法：
    python -X utf8 code/qq_d.py --tag seam2_1
    python -X utf8 code/qq_d.py --tag v_seam2 --scene 2 --n 200
    python -X utf8 code/qq_d.py --list            # 所有批次的 |d| 排名
    python -X utf8 code/qq_d.py --tag x --json    # 机器可读

输出：|d|（七轴标准化偏移向量的 L2）、逐轴偏移、以及**校准表邻近**的已测 AUC。

重要界限（`plans/260 §5.4`、`plans/261 §5.4`）：
  - |d| 与 AUC 单调但**不严格**（有反例：更远但分布更抱团 ⇒ AUC 更低）
  - 因此 |d| 只用于**排序与粗筛**，不能反推 AUC 数值
  - 定稿仍以 `qq_scene_transfer.half_auc_same` 的 200 次半拆 AUC 为准
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))

import band_twoside as B  # noqa: E402

HUMAN = ROOT / "results" / "qq_human_vs_gen2.json"
POOL = ROOT / "results" / "pool_n19"
CAL = [ROOT / "results" / "qq_l2_wide.json", ROOT / "results" / "qq_distance_vs_auc.json",
       ROOT / "results" / "qq_two_hypotheses.json"]
AX = ["O3c", "O3", "S1", "C2", "C", "Bc", "ci"]
REF_LINE = 0.823          # 人类作者间参照线
GRADE = [(0.0, 0.823, "不可检测"), (0.823, 0.87, "可检测"), (0.87, 9.9, "明显可检测")]


def load_human():
    d = json.loads(HUMAN.read_text(encoding="utf-8"))
    H = np.array([r["x"] for r in d["human"]], float)
    return H, H.mean(0), H.std(0, ddof=1)


def batch_feats(tag: str, scene: int | None, n: int | None):
    d = POOL / tag
    if not d.exists():
        raise SystemExit("批次不存在：%s" % d)
    fs = sorted(d.glob("*.md"))
    if scene is not None:
        fs = [p for p in fs if p.name.startswith("s%dc" % scene)]
    if n:
        fs = fs[:n]
    if not fs:
        raise SystemExit("该批次没有匹配的 .md")
    rows = []
    for p in fs:
        f = B.feat(p.read_text(encoding="utf-8-sig"))
        rows.append([float(f[k]) for k in AX])
    return np.array(rows, float), len(fs)


def calibration():
    pts = []
    for p in CAL:
        if not p.exists():
            continue
        d = json.loads(p.read_text(encoding="utf-8"))
        rows = d.get("rows", [])
        if isinstance(rows, dict):
            rows = [dict(v, tag=k) for k, v in rows.items()]
        for r in rows:
            if "l2" in r and "auc" in r:
                pts.append((float(r["l2"]), float(r["auc"]), r.get("tag") or r.get("arm")))
    seen, uniq = set(), []
    for x, y, t in pts:
        if (x, y) in seen:
            continue
        seen.add((x, y))
        uniq.append((x, y, t))
    uniq.sort()
    return uniq


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--tag")
    ap.add_argument("--scene", type=int)
    ap.add_argument("--n", type=int, default=400)
    ap.add_argument("--list", action="store_true")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()

    H, mu, sd = load_human()
    sd[sd == 0] = 1.0
    pts = calibration()

    if a.list:
        out = []
        for d in sorted(POOL.iterdir()):
            if not d.is_dir():
                continue
            fs = list(d.glob("*.md"))
            if len(fs) < 40:
                continue
            try:
                M, n = batch_feats(d.name, None, a.n)
            except SystemExit:
                continue
            out.append({"tag": d.name, "n": n,
                        "l2": round(float(np.linalg.norm((M.mean(0) - mu) / sd)), 3)})
        out.sort(key=lambda r: r["l2"])
        print("%-24s %5s %7s" % ("批次", "n", "|d|"))
        for r in out:
            print("%-24s %5d %7.3f" % (r["tag"], r["n"], r["l2"]))
        print("\n共 %d 批；|d| 越小越接近人类。" % len(out))
        return 0

    if not a.tag:
        ap.print_help()
        return 2

    M, n = batch_feats(a.tag, a.scene, a.n)
    dv = (M.mean(0) - mu) / sd
    l2 = float(np.linalg.norm(dv))
    res = {"tag": a.tag, "scene": a.scene, "n": n, "l2": round(l2, 3),
           "shifts": {k: round(float(v), 3) for k, v in zip(AX, dv)}}

    if a.json:
        print(json.dumps(res, ensure_ascii=False, indent=1))
        return 0

    print("批次 %s%s   份数 %d" % (a.tag, "" if a.scene is None else "（场景 %d）" % a.scene, n))
    print("|d| = %.3f    （人类作者间参照线对应的 |d| 约 1.0–1.3，见校准表）" % l2)
    print("\n逐轴偏移（相对人类的标准化均值差）：")
    for k, v in zip(AX, dv):
        bar = "█" * min(int(abs(v) * 20), 40)
        print("  %-4s %+6.2f  %s%s" % (k, v, "+" if v > 0 else "-", bar))

    near = [(abs(x - l2), x, y, t) for x, y, t in pts]
    near.sort()
    print("\n校准表邻近已测点（|d| 相邻 ≤0.15）：")
    shown = 0
    for dist, x, y, t in near:
        if dist > 0.15:
            break
        g = next((name for lo, hi, name in GRADE if lo <= y < hi), "?")
        print("  |d|=%.3f  AUC=%.3f  %-6s  %s" % (x, y, g, t))
        shown += 1
    if not shown:
        x, y, t = min(near, key=lambda r: r[1])[1:]
        print("  （无邻近点；最近的 |d|=%.3f 对应 AUC=%.3f，仅供参考）" % (x, y))

    est = 0.151 * l2 + 0.631
    print("\n参考估计（18 批线性拟合 AUC≈0.151·|d|+0.631，残差 SD 0.026）：")
    print("  AUC ≈ %.3f  ±0.05  【仅参考，定稿仍跑 AUC】" % est)
    print("\n注意：|d| 只能用于排序/粗筛；定稿请跑 200 次半拆 AUC。")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
