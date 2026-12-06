"""P121：选择效应（预注册并入 `plans/419`）——用「筛选」能否达到约束上界。

零 LLM 调用。按比喻轴 C 的偏离度筛选窗口，看色散与有效维度。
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
OUT = ROOT / "results" / "qq_select_effect.json"
AX = ["O3c", "O3", "S1", "C2", "C", "Bc", "ci"]
BAND = 4.038
SRC = {
    "s1_lean6_200": ROOT / "results" / "qq_disp_screen_feats.json",
    "a_p23_s1_base": ROOT / "results" / "qq_pool_sweep_feats.json",
    "s1_zeroana_n120": ROOT / "results" / "qq_pool_sweep_feats.json",
    "s1_seam2_n140": ROOT / "results" / "qq_pool_sweep_feats.json",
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
    ci = AX.index("C")

    out = {}
    print("人类带上界 %.3f；按比喻轴 C 的偏离度筛选\n" % BAND)
    for tag, src in SRC.items():
        cache = json.loads(src.read_text(encoding="utf-8"))
        keys = sorted([k for k in cache if k.startswith(tag + "|")],
                      key=lambda s: s.split("|", 1)[1])
        Z0 = (np.array([cache[k] for k in keys], float) - mu) / sd
        if len(Z0) < 30:
            continue
        order = np.argsort(np.abs(Z0[:, ci]))
        rec = {"windows": len(Z0), "S_all": round(disp(Z0), 3), "deff_all": round(deff(Z0), 3),
               "steps": {}}
        print("  %-18s 全量 窗 %3d S %.3f D_eff %.3f" % (tag, len(Z0), rec["S_all"], rec["deff_all"]))
        for m in (80, 60, 50, 40, 30):
            if len(Z0) < m:
                continue
            Z = Z0[order[:m]]
            rec["steps"][m] = {"S": round(disp(Z), 3), "deff": round(deff(Z), 3),
                               "abs_d": round(float(np.linalg.norm(Z.mean(0))), 3)}
            mark = "✅带内" if rec["steps"][m]["S"] <= BAND else ""
            print("    留 %3d 窗 → S %.3f D_eff %.3f |d| %.2f %s"
                  % (m, rec["steps"][m]["S"], rec["steps"][m]["deff"],
                     rec["steps"][m]["abs_d"], mark))
        hit = [m for m, v in rec["steps"].items() if v["S"] <= BAND and m >= 40]
        rec["first_m_inband_ge40"] = max(hit) if hit else None
        out[tag] = rec

    print("\n=== 判定 ===")
    ok = [t for t, r in out.items() if r.get("first_m_inband_ge40")]
    if ok:
        print("  H1 ✅ 筛选可进带（保留≥40 窗）：%s" % ok)
        for t in ok:
            m = out[t]["first_m_inband_ge40"]
            print("     %s：保留 %d 窗进带 S=%.3f（全量 %.3f）"
                  % (t, m, out[t]["steps"][m]["S"], out[t]["S_all"]))
    else:
        print("  H2 ❗ 即使保留 40 窗，按 C 筛选也不能进带")
        for t, r in out.items():
            best = min((v["S"] for m, v in r["steps"].items() if m >= 40), default=None)
            print("     %s：保留≥40 窗时最低 S = %s" % (t, best))
    out["_verdict"] = ok or "H2"
    OUT.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print("已写 %s" % OUT.name)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
