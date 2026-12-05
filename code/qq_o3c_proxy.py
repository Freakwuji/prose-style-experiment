"""P41 追加：O3c 是不是"平均句长"的代理？（探索性，纯本地）"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))

import band_twoside as B  # noqa: E402

POOL = ROOT / "results" / "pool_n19"
TAG = "s1_lean6_200"
OUT = ROOT / "results" / "qq_o3c_proxy.json"
SENT = re.compile(r"[^。！？\n]+")


def numkey(p: Path) -> int:
    m = re.search(r"c(\d+)\.md$", p.name)
    return int(m.group(1)) if m else 0


def main() -> int:
    fs = sorted((POOL / TAG).glob("*.md"), key=numkey)
    rows = []
    for p in fs:
        t = p.read_text(encoding="utf-8-sig")
        f = B.feat(t)
        sents = [s for s in SENT.findall(t) if s.strip()]
        L = np.array([len(s) for s in sents], float)
        rows.append({"o3c": float(f["O3c"]), "sentlen": float(L.mean()) if len(L) else 0.0,
                     "nsent": float(len(sents)),
                     "cjk": float(sum(1 for ch in t if "\u4e00" <= ch <= "\u9fff"))})
    o3 = np.array([r["o3c"] for r in rows])
    sl = np.array([r["sentlen"] for r in rows])
    ns = np.array([r["nsent"] for r in rows])
    cj = np.array([r["cjk"] for r in rows])

    def rho(x, y):
        rx = np.argsort(np.argsort(x)).astype(float)
        ry = np.argsort(np.argsort(y)).astype(float)
        return float((rx - rx.mean()) @ (ry - ry.mean()) /
                     (np.linalg.norm(rx - rx.mean()) * np.linalg.norm(ry - ry.mean()) + 1e-12))

    print("n=%d" % len(rows))
    print("O3c 与 平均句长      Spearman rho = %+.3f" % rho(o3, sl))
    print("O3c 与 句数          Spearman rho = %+.3f" % rho(o3, ns))
    print("O3c 与 总字数        Spearman rho = %+.3f" % rho(o3, cj))
    print("平均句长与 句数       Spearman rho = %+.3f" % rho(sl, ns))
    print("O3c: 均值 %.2f  SD %.2f  min %.1f  max %.1f" % (o3.mean(), o3.std(ddof=1), o3.min(), o3.max()))
    print("句长: 均值 %.2f  SD %.2f  min %.1f  max %.1f" % (sl.mean(), sl.std(ddof=1), sl.min(), sl.max()))
    # 二元回归：O3c ~ 句长 + 句数
    X = np.column_stack([np.ones(len(o3)), sl, ns])
    beta, *_ = np.linalg.lstsq(X, o3, rcond=None)
    pred = X @ beta
    ss = 1 - ((o3 - pred) ** 2).sum() / ((o3 - o3.mean()) ** 2).sum()
    print("O3c ~ 句长 + 句数  R2 = %.3f   (句长系数 %+.3f / 句数系数 %+.3f)" % (ss, beta[1], beta[2]))
    OUT.write_text(json.dumps({"n": len(rows), "rho_sentlen": rho(o3, sl), "rho_nsent": rho(o3, ns),
                               "rho_cjk": rho(o3, cj), "R2_reg": float(ss),
                               "o3c_mean": float(o3.mean()), "sentlen_mean": float(sl.mean())},
                              ensure_ascii=False, indent=1), encoding="utf-8")
    print("已写 %s" % OUT.name)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
