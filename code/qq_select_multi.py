"""P121b：多轴筛选（并入 `plans/419`）——按 2/3/4 轴马氏距离筛选窗口。

零 LLM 调用。判据：保留 ≥40 窗时能否进带 4.038。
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
OUT = ROOT / "results" / "qq_select_multi.json"
AX = ["O3c", "O3", "S1", "C2", "C", "Bc", "ci"]
BAND = 4.038
SRC = {
    "s1_lean6_200": ROOT / "results" / "qq_disp_screen_feats.json",
    "a_p23_s1_base": ROOT / "results" / "qq_pool_sweep_feats.json",
    "s1_zeroana_n120": ROOT / "results" / "qq_pool_sweep_feats.json",
    "s1_seam2_n140": ROOT / "results" / "qq_pool_sweep_feats.json",
}
ARMS = {
    "C": ["C"],
    "C+ci": ["C", "ci"],
    "S1+C+ci": ["S1", "C", "ci"],
    "S1+C2+C+Bc": ["S1", "C2", "C", "Bc"],
}


def disp(Z):
    D = np.sqrt(((Z[:, None, :] - Z[None, :, :]) ** 2).sum(-1))
    iu = np.triu_indices(len(Z), 1)
    return float(D[iu].mean())


def deff(Z):
    lam = np.clip(np.linalg.eigvalsh(np.cov(Z, rowvar=False))[::-1], 0, None)
    s = lam.sum()
    return float(s * s / float((lam ** 2).sum())) if s > 0 else float("nan")


def main() -> int:
    hum = json.loads(WIN.read_text(encoding="utf-8"))
    liu = json.loads(LIU.read_text(encoding="utf-8"))
    H = {a: np.array(v, float)[:120] for a, v in hum.items()}
    H["刘慈欣"] = np.array([liu[str(i)] for i in range(120)], float)
    Hall = np.vstack([H[a] for a in sorted(H)])
    mu, sd = Hall.mean(0), Hall.std(0, ddof=1)

    out = {}
    print("人类带上界 %.3f（保留 ≥40 窗才算可行）\n" % BAND)
    for tag, src in SRC.items():
        cache = json.loads(src.read_text(encoding="utf-8"))
        keys = sorted([k for k in cache if k.startswith(tag + "|")],
                      key=lambda s: s.split("|", 1)[1])
        Z0 = (np.array([cache[k] for k in keys], float) - mu) / sd
        if len(Z0) < 40:
            continue
        rec = {"windows": len(Z0), "S_all": round(disp(Z0), 3), "arms": {}}
        print("  %-18s 全量 %d 窗 S %.3f" % (tag, len(Z0), rec["S_all"]))
        for name, axes in ARMS.items():
            cols = [AX.index(a) for a in axes]
            sub = Z0[:, cols]
            # 马氏距离（子空间内）
            C = np.cov(sub, rowvar=False)
            C = np.atleast_2d(C)
            P = np.linalg.pinv(C)
            dm = np.einsum("ij,jk,ik->i", sub, P, sub)
            order = np.argsort(dm)
            steps = {}
            for m in (60, 50, 40):
                if len(Z0) < m:
                    continue
                Z = Z0[order[:m]]
                steps[m] = {"S": round(disp(Z), 3), "deff": round(deff(Z), 3),
                            "abs_d": round(float(np.linalg.norm(Z.mean(0))), 3)}
            rec["arms"][name] = steps
            best = min((v["S"], m) for m, v in steps.items()) if steps else None
            print("    %-10s %s" % (name, "  ".join(
                "%d窗 S%.3f D%.2f" % (m, steps[m]["S"], steps[m]["deff"]) for m in sorted(steps))))
            if best:
                rec.setdefault("best", {})[name] = {"S": best[0], "m": best[1]}
        out[tag] = rec

    print("\n=== 判定 ===")
    hits = []
    for tag, rec in out.items():
        for name, b in rec.get("best", {}).items():
            if b["S"] <= BAND and b["m"] >= 40:
                hits.append((tag, name, b["m"], b["S"]))
    if hits:
        print("  ✅ 有多轴筛选在保留 ≥40 窗时进带：")
        for h in hits:
            print("     %s｜%s｜%d 窗｜S=%.3f" % h)
    else:
        print("  ❗ 所有多轴筛选在保留 ≥40 窗时均未进带；各池最好值：")
        for tag, rec in out.items():
            b = min(rec.get("best", {}).values(), key=lambda x: x["S"], default=None)
            print("     %s：%s" % (tag, b))
    out["_hits"] = hits
    OUT.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print("已写 %s" % OUT.name)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
