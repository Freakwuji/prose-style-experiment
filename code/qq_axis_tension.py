"""P125b：两套轴的张力——排列轴 S（13 轴）与纹理轴 S（N19 七轴）是否负相关。

两者都在 n=40 固定。纹理轴用缓存特征重算。零 LLM。
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))

ARR = ROOT / "results" / "qq_arrange_sweep.json"
BASE = ROOT / "results" / "qq_arrange_human_base.json"
WINF = ROOT / "results" / "qq_human_win_feats.json"
LIU = ROOT / "results" / "qq_liu_win_feats.json"
FEATS = [ROOT / "results" / "qq_pool_sweep_feats.json",
         ROOT / "results" / "qq_disp_screen_feats.json",
         ROOT / "results" / "qq_relax_feats.json",
         ROOT / "results" / "qq_axis_robustness_feats.json"]
AX = ["O3c", "O3", "S1", "C2", "C", "Bc", "ci"]
NFIX, DRAWS = 40, 5


def disp(Z):
    D = np.sqrt(((Z[:, None, :] - Z[None, :, :]) ** 2).sum(-1))
    iu = np.triu_indices(len(Z), 1)
    return float(D[iu].mean())


def main() -> int:
    hum = json.loads(WINF.read_text(encoding="utf-8"))
    liu = json.loads(LIU.read_text(encoding="utf-8"))
    H = {a: np.array(v, float)[:120] for a, v in hum.items()}
    H["刘慈欣"] = np.array([liu[str(i)] for i in range(120)], float)
    Hall = np.vstack([H[a] for a in sorted(H)])
    mu7, sd7 = Hall.mean(0), Hall.std(0, ddof=1)
    band7 = 4.038

    arr = json.loads(ARR.read_text(encoding="utf-8"))
    arr = {k: v for k, v in arr.items() if not k.startswith("_") and "S" in v}
    base = json.loads(BASE.read_text(encoding="utf-8"))
    band13 = base["band"]

    cache: dict[str, list] = {}
    for p in FEATS:
        if p.exists():
            d = json.loads(p.read_text(encoding="utf-8"))
            for k, v in d.items():
                if "|" in k and isinstance(v, list) and len(v) == 7:
                    cache.setdefault(k, v)

    rng = np.random.default_rng(20261207)
    rows = []
    for tag, rec in sorted(arr.items()):
        keys = sorted([k for k in cache if k.startswith(tag + "|")],
                      key=lambda s: s.split("|", 1)[1])
        if len(keys) < NFIX:
            continue
        Z = (np.array([cache[k] for k in keys], float) - mu7) / sd7
        s7 = float(np.mean([disp(Z[rng.choice(len(Z), NFIX, False)]) for _ in range(DRAWS)]))
        rows.append((tag, rec["S"], s7))
    print("两套轴都齐的池：%d" % len(rows))
    if len(rows) < 8:
        print("样本太少，放弃")
        return 0
    a = np.array([r[1] for r in rows]); b = np.array([r[2] for r in rows])
    pr = float(np.corrcoef(a, b)[0, 1])
    ra = np.argsort(np.argsort(a)); rb = np.argsort(np.argsort(b))
    sr = float(np.corrcoef(ra, rb)[0, 1])
    print("Pearson r(排列S, 纹理S) = %.3f｜Spearman = %.3f" % (pr, sr))
    print("自相关检查（排列S 池内极差均值 %.3f、纹理S 池内极差均值 %.3f）"
          % (np.mean([v["range"] for v in arr.values() if "range" in v]),
             np.nan))
    in13 = int((a <= band13).sum()); in7 = int((b <= band7).sum()); both = int(((a <= band13) & (b <= band7)).sum())
    print("13 轴在带内 %d/%d｜7 轴在带内 %d/%d｜两者同时在带内 %d"
          % (in13, len(a), in7, len(b), both))
    print("\n两轴都靠前的池（按 7 轴升序，取前 8）：")
    for tag, s13, s7 in sorted(rows, key=lambda r: r[2])[:8]:
        print("  %-22s 纹理S %.3f %s｜排列S %.3f %s"
              % (tag, s7, "✅" if s7 <= band7 else "  ", s13, "✅" if s13 <= band13 else ""))
    print("\n两轴都靠后的池（按 13 轴升序，取前 5）：")
    for tag, s13, s7 in sorted(rows, key=lambda r: r[1])[:5]:
        print("  %-22s 排列S %.3f ✅｜纹理S %.3f %s" % (tag, s13, s7, "✅" if s7 <= band7 else ""))

    out = ROOT / "results" / "qq_axis_tension.json"
    out.write_text(json.dumps({"pearson": round(pr, 3), "spearman": round(sr, 3),
                               "pools": len(a), "in13": in13, "in7": in7, "both": both,
                               "band13": band13, "band7": band7,
                               "rows": [{"tag": t, "S13": round(x, 3), "S7": round(y, 3)}
                                        for t, x, y in rows]},
                              ensure_ascii=False, indent=1), encoding="utf-8")
    print("\n已写 %s" % out.name)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
