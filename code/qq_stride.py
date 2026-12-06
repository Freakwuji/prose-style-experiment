"""仪器检验：人类作者可分性 **随窗口间隔** 怎么变。

发现（`results/qq_human_band.json`）：同作品**相邻** 765 字窗口 ⇒ 作者两两 AUC **0.929–0.997**（均值 0.974）。
台账口径是 **0.822（带 0.762–0.876）**——那是"每部作品取一个窗口"的取样。

假设：差距来自**相邻窗口近似重复**（同一段落挨着），不是作者可分性本身变强。
做法：把窗口间隔（stride）当参数，看 AUC 随间隔增大如何下降。
特征缓存到 `results/qq_human_win_feats.json`，只算一次。
"""
from __future__ import annotations

import json
import re
import sys
from itertools import combinations
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
import band_twoside as B  # noqa: E402
from qq_author_auc import half_auc  # noqa: E402

OUT = ROOT / "results" / "qq_human_stride.json"
CACHE = ROOT / "results" / "qq_human_win_feats.json"
SRC = ROOT / "作品"
AX = ["O3c", "O3", "S1", "C2", "C", "Bc", "ci"]
CJK = re.compile(r"[\u4e00-\u9fff]")
W = 765
PER_FILE = 120


def read(p: Path) -> str:
    for enc in ("utf-8", "utf-8-sig", "gb18030", "utf-16"):
        try:
            return p.read_text(encoding=enc)
        except Exception:  # noqa: BLE001
            continue
    return ""


def build() -> dict:
    data: dict[str, list] = {"何夕": [], "王晋康": [], "韩松": []}
    for p in sorted(SRC.rglob("*.txt")):
        for a in data:
            if a not in str(p):
                continue
            t = read(p)
            idx = [m.start() for m in CJK.finditer(t)]
            i = 0
            got = 0
            while i + W <= len(idx) and got < PER_FILE:
                cut = idx[i + W - 1] + 1
                head = t[:cut]
                k = head.rfind("。")
                seg = head[: k + 1] if k >= int(cut * 0.8) else head
                if len(CJK.findall(seg)) >= int(W * 0.85):
                    ft = B.feat(seg)
                    data[a].append([float(ft[x]) for x in AX])
                    got += 1
                i += W
    return data


def main() -> int:
    if CACHE.exists():
        data = json.loads(CACHE.read_text(encoding="utf-8"))
        print("用缓存 %s" % CACHE.name)
    else:
        print("计算特征（首次较慢）…")
        data = build()
        CACHE.write_text(json.dumps(data), encoding="utf-8")
    for a, v in data.items():
        print("  %-4s %4d 窗口" % (a, len(v)))

    print("\n=== 作者两两 AUC vs 窗口间隔 ===")
    print("%6s %10s %10s %10s %8s" % ("间隔", "何夕/王晋康", "何夕/韩松", "王晋康/韩松", "均值"))
    rows = {}
    for s in (1, 2, 4, 8, 16, 32):
        sub = {a: np.array(v[::s], float) for a, v in data.items()}
        if min(len(v) for v in sub.values()) < 12:
            continue
        cells = []
        for a, b in combinations(data, 2):
            cells.append(float(half_auc(sub[a], sub[b], 30, seed=73)))
        rows[s] = cells
        print("%6d %10.4f %10.4f %10.4f %8.4f"
              % (s * W, cells[0], cells[1], cells[2], float(np.mean(cells))))
    print("\n台账锚点：点估计 0.822，95% 带 0.762–0.876（每部作品一个窗口的取样）")
    OUT.write_text(json.dumps({str(k * W): v for k, v in rows.items()},
                              ensure_ascii=False, indent=1), encoding="utf-8")
    print("已写 %s" % OUT.name)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
