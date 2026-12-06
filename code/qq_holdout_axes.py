"""P122：留出轴检验（承接 `plans/420 §三`）——筛选到底是不是测量假象。

做法：按轴子集 A 挑窗口（马氏距离最近），但**只在补集轴 B 上**算色散，
人类带也在同样的 B 轴、同样的 n 下重算。筛选与评估完全不相交 ⇒ 无循环。
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))

WIN = ROOT / "results" / "qq_human_win_feats.json"
LIU = ROOT / "results" / "qq_liu_win_feats.json"
OUT = ROOT / "results" / "qq_holdout_axes.json"
AX = ["O3c", "O3", "S1", "C2", "C", "Bc", "ci"]
SRC = {
    "s1_lean6_200": ROOT / "results" / "qq_disp_screen_feats.json",
    "s1_seam2_n140": ROOT / "results" / "qq_pool_sweep_feats.json",
    "a_p23_s1_base": ROOT / "results" / "qq_pool_sweep_feats.json",
    "s1_zeroana_n120": ROOT / "results" / "qq_pool_sweep_feats.json",
}
ARMS = {"C": ["C"], "C+ci": ["C", "ci"], "S1+C+ci": ["S1", "C", "ci"]}
M_SEL, DRAWS = 40, 10


def disp(Z):
    D = np.sqrt(((Z[:, None, :] - Z[None, :, :]) ** 2).sum(-1))
    iu = np.triu_indices(len(Z), 1)
    return float(D[iu].mean())


def main() -> int:
    hum = json.loads(WIN.read_text(encoding="utf-8"))
    liu = json.loads(LIU.read_text(encoding="utf-8"))
    H = {a: np.array(v, float)[:120] for a, v in hum.items()}
    H["刘慈欣"] = np.array([liu[str(i)] for i in range(120)], float)
    Hall = np.vstack([H[a] for a in sorted(H)])
    mu, sd = Hall.mean(0), Hall.std(0, ddof=1)
    HZ = {a: (H[a] - mu) / sd for a in sorted(H)}
    rng = np.random.default_rng(20261207)
    out = {}

    for arm, axes in ARMS.items():
        A = [AX.index(a) for a in axes]
        B = [i for i in range(7) if i not in A]
        # 人类带（只在 B 轴上、n=M_SEL）
        hb = []
        for a in HZ:
            Z = HZ[a][:, B]
            vals = [disp(Z[rng.choice(len(Z), M_SEL, False)]) for _ in range(DRAWS)]
            hb.append(float(np.mean(vals)))
        band = max(hb)
        print("=== 臂 %s：筛选轴 %s｜评估轴 %s ===" % (arm, axes, [AX[i] for i in B]))
        print("  人类带（B 轴, n=%d）上界 %.3f（%s）"
              % (M_SEL, band, {a: round(v, 2) for a, v in zip(HZ, hb)}))
        for tag, src in SRC.items():
            cache = json.loads(src.read_text(encoding="utf-8"))
            keys = sorted([k for k in cache if k.startswith(tag + "|")],
                          key=lambda s: s.split("|", 1)[1])
            if len(keys) < M_SEL:
                continue
            Z0 = (np.array([cache[k] for k in keys], float) - mu) / sd
            sub = Z0[:, A]
            Cm = np.atleast_2d(np.cov(sub, rowvar=False))
            dm = np.einsum("ij,jk,ik->i", sub, np.linalg.pinv(Cm), sub)
            order = np.argsort(dm)
            sel = Z0[order[:M_SEL]]
            s_held = disp(sel[:, B])
            s_all_held = disp(Z0[:, B])
            # 对照：随机抽 M_SEL 窗（5 次）
            ctrl = [disp(Z0[rng.choice(len(Z0), M_SEL, False)][:, B]) for _ in range(5)]
            rec = {"band_heldout": round(band, 3), "S_heldout_all": round(s_all_held, 3),
                   "S_heldout_sel": round(s_held, 3),
                   "S_heldout_ctrl": round(float(np.mean(ctrl)), 3),
                   "delta_vs_ctrl": round(s_held - float(np.mean(ctrl)), 3),
                   "inband": bool(s_held <= band)}
            out.setdefault(arm, {})[tag] = rec
            print("  %-18s 全量 %.3f｜随机对照 %.3f｜筛选后 **%.3f**（Δ%+.3f）%s"
                  % (tag, s_all_held, rec["S_heldout_ctrl"], s_held, rec["delta_vs_ctrl"],
                     " ✅带内" if rec["inband"] else ""))
        print()

    print("=== 判定（筛选轴与评估轴不相交，无循环）===")
    anyin = []
    for arm, rows in out.items():
        for tag, r in rows.items():
            if r["inband"]:
                anyin.append((arm, tag, r["S_heldout_sel"], r["band_heldout"]))
    if anyin:
        print("  K1 ✅ 留出轴上确实进带（说明筛选有真实效应）：")
        for x in anyin:
            print("     %s｜%s｜%.3f ≤ %.3f" % x)
    else:
        print("  K2 ❗ 留出轴上无一进带 ⇒ 筛选的降幅是测量假象（与 plans/420 一致）")
        for arm, rows in out.items():
            for tag, r in rows.items():
                print("     %s｜%-18s 筛选后 %.3f vs 带 %.3f（Δ%+.3f）"
                      % (arm, tag, r["S_heldout_sel"], r["band_heldout"], r["delta_vs_ctrl"]))
    out["_inband"] = anyin
    OUT.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print("已写 %s" % OUT.name)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
