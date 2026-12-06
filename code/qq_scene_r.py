"""P98 按场景分层的 r 检验（预注册 `plans/375`；修 `plans/372/374` 的场景合池违规）。

带标签缓存机器窗口特征 → 每个场景单独算 r 与 bootstrap CI → 对照人类带 [0.885,1.199]（上界 CI 1.236）。
判据：T1 ≥4/5 场景带外；T2 ≤2/5；灰带 3/5。
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
import band_twoside as B  # noqa: E402
from qq_human_band import windows  # noqa: E402
LEAN6 = ["p64L_200", "p72L_200", "lean6_b2_200", "lean6_b3_200", "p91_sc3_200"]

OUT = ROOT / "results" / "qq_scene_r.json"
CACHE = ROOT / "results" / "qq_M_win_feats2.json"
WIN = ROOT / "results" / "qq_human_win_feats.json"
SYM = ROOT / "results" / "qq_knn_sym.json"
POOL = ROOT / "results" / "pool_n19"
AX = ["O3c", "O3", "S1", "C2", "C", "Bc", "ci"]
SC = re.compile(r"^(s\d)")
BOOT = 1000


def build_cache() -> list[dict]:
    rows = []
    for t in LEAN6:
        for f in sorted((POOL / t).glob("*.md")):
            m = SC.match(f.name)
            if not m:
                continue
            for seg in windows(f.read_text(encoding="utf-8-sig")):
                ft = B.feat(seg)
                rows.append({"tag": t, "scene": m.group(1), "file": f.name,
                             "x": [ft[k] for k in AX]})
    CACHE.write_text(json.dumps(rows, ensure_ascii=False), encoding="utf-8")
    print("已缓存 %d 个带标签机器窗口" % len(rows))
    return rows


def dmat(X: np.ndarray, Y: np.ndarray) -> np.ndarray:
    return np.sqrt(((X[:, None, :] - Y[None, :, :]) ** 2).sum(-1))


def main() -> int:
    rows = json.loads(CACHE.read_text(encoding="utf-8")) if CACHE.exists() else build_cache()
    print("机器窗口 %d（场景：%s）"
          % (len(rows), {s: sum(1 for r in rows if r["scene"] == s) for s in sorted({r["scene"] for r in rows})}))

    d = json.loads(WIN.read_text(encoding="utf-8"))
    H = np.vstack([np.array(v, float) for v in d.values()])
    mu, sd = H.mean(0), H.std(0, ddof=1)
    Z = (H - mu) / sd
    sym = json.loads(SYM.read_text(encoding="utf-8"))
    den_all = sym["den_all"]
    hi_ci = sym["hi_ci"]
    lo, hi = sym["lo"], sym["hi"]
    print("人类带 [%.3f, %.3f]，上界 CI %.3f，den_all %.3f" % (lo, hi, hi_ci, den_all))

    rng = np.random.default_rng(98)
    out = {}
    print("\n%-4s %5s %8s %8s %-18s %s" % ("场景", "窗口", "d_M中位", "r", "95%CI", "vs 人类上界CI"))
    for s in sorted({r["scene"] for r in rows}):
        X = np.array([r["x"] for r in rows if r["scene"] == s], float)
        Xz = (X - mu) / sd
        dM = dmat(Xz, Z).min(1)
        r = float(np.median(dM) / den_all)
        bs = [float(np.median(rng.choice(dM, len(dM), replace=True)) / den_all) for _ in range(BOOT)]
        ci = (float(np.percentile(bs, 2.5)), float(np.percentile(bs, 97.5)))
        out[s] = {"n": len(X), "dM_med": float(np.median(dM)), "r": r, "ci": ci}
        print("%-4s %5d %8.3f %8.3f [%.3f, %.3f]  %s"
              % (s, len(X), np.median(dM), r, ci[0], ci[1],
                 "带外" if ci[0] > hi_ci else ("带内" if ci[1] <= hi else "跨边界")))

    n_out = sum(1 for v in out.values() if v["ci"][0] > hi_ci)
    rs = [v["r"] for v in out.values()]
    print("\n带外场景 %d/%d；r 极差 %.3f（%.3f–%.3f）" % (n_out, len(out), max(rs) - min(rs), min(rs), max(rs)))
    if n_out >= 4:
        verdict = "T1 ✅ 机器带外不是合池假象（≥4/5 场景下界 CI 超过人类上界 CI）⇒ plans/374 主表述成立"
    elif n_out <= 2:
        verdict = "T2 ❗带外由个别场景驱动 ⇒ 必须改写为场景依赖，plans/374 降为部分成立"
    else:
        verdict = "灰带（3/5）⇒ 报数不下结论"
    print("判据：%s" % verdict)
    print("注：'4/5' 门槛是拍定的，已在预注册 §三 声明。")

    OUT.write_text(json.dumps({"scenes": out, "band": {"lo": lo, "hi": hi, "hi_ci": hi_ci},
                               "den_all": den_all, "n_out": n_out, "verdict": verdict},
                              ensure_ascii=False, indent=1), encoding="utf-8")
    print("已写 %s" % OUT.name)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
