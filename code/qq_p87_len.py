"""P87 混淆检查：`p84b_only3` 长度 750 vs lean6 808。把 lean6 也截到 750，看 AUC 会不会同样降到 0.78。

若会 ⇒ only3 的"改善"是长度假象；
若不会 ⇒ 改善在文本内容上，不是长度。
"""
from __future__ import annotations

import json
import re
import sys
from collections import defaultdict
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
import band_twoside as B  # noqa: E402
from qq_author_auc import half_auc  # noqa: E402

POOL = ROOT / "results" / "pool_n19"
HUMAN = ROOT / "results" / "qq_human_vs_gen2.json"
OUT = ROOT / "results" / "qq_p87_len.json"
AX = ["O3c", "O3", "S1", "C2", "C", "Bc", "ci"]
CJK = re.compile(r"[\u4e00-\u9fff]")
LEAN6 = ["p64L_200", "p72L_200", "lean6_b2_200", "lean6_b3_200"]
NEW = "p84b_only3_200"
T = 750


def cap(text: str, n: int) -> str:
    idx = [m.start() for m in CJK.finditer(text)]
    if len(idx) <= n:
        return text
    cut = idx[n - 1] + 1
    head = text[:cut]
    k = head.rfind("。")
    return head[: k + 1] if k >= int(cut * 0.8) else head


def feats(tag: str, n: int | None) -> np.ndarray:
    rows = []
    for f in sorted((POOL / tag).glob("*.md")):
        t = f.read_text(encoding="utf-8-sig")
        if n:
            t = cap(t, n)
        ft = B.feat(t)
        rows.append([ft[a] for a in AX])
    return np.array(rows, float)


def main() -> int:
    d = json.loads(HUMAN.read_text(encoding="utf-8"))
    byw = defaultdict(list)
    for r in d["human"]:
        byw[r["w"]].append(r["x"])
    H = np.vstack([np.array(v, float) for v in byw.values()])
    mu, sd = H.mean(0), H.std(0, ddof=1)
    iC = AX.index("C")

    print("=== lean6 四批：全文 vs 截到 %d 字 ===" % T)
    full, cut = [], []
    for tag in LEAN6:
        a = feats(tag, None)
        b = feats(tag, T)
        za = (a.mean(0) - mu) / sd
        zb = (b.mean(0) - mu) / sd
        auc_a = half_auc(H, a, 30, seed=43)
        auc_b = half_auc(H, b, 30, seed=43)
        full.append(auc_a)
        cut.append(auc_b)
        print("  %-16s 全文 |d|=%.3f |C_z|=%.2f AUC=%.4f  →  截%d |d|=%.3f |C_z|=%.2f AUC=%.4f"
              % (tag, np.linalg.norm(za), abs(za[iC]), auc_a, T,
                 np.linalg.norm(zb), abs(zb[iC]), auc_b))
    print("  均值：全文 **%.4f**  →  截%d **%.4f**（变化 %+.4f）"
          % (np.mean(full), T, np.mean(cut), np.mean(cut) - np.mean(full)))

    Mn = feats(NEW, None)
    zn = (Mn.mean(0) - mu) / sd
    auc_n = half_auc(H, Mn, 30, seed=43)
    print("\n=== only3（已是 750 字口径）===")
    print("  |d|=%.3f |C_z|=%.2f AUC=%.4f" % (np.linalg.norm(zn), abs(zn[iC]), auc_n))
    print("\n=== 判读 ===")
    print("  长度假象若成立：lean6 截到 750 的均值应接近 only3 的 %.4f" % auc_n)
    print("  实际：lean6@750 = %.4f ；差 %+.4f"
          % (np.mean(cut), np.mean(cut) - auc_n))
    OUT.write_text(json.dumps({
        "lean6_full": full, "lean6_at750": cut, "only3": auc_n,
        "mean_full": float(np.mean(full)), "mean_at750": float(np.mean(cut)),
    }, ensure_ascii=False, indent=1), encoding="utf-8")
    print("\n已写 %s" % OUT.name)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
