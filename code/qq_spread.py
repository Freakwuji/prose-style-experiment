"""为什么"同特征同语料"能算出 0.974 与 0.822 两个答案？

假设：我的窗口只取**每个文件开头**（前 120 个 765 字窗 ≈ 开头 9 万字），
而语料块是**整篇分散**取的。若"开头采样"会系统性放大作者可分性，那 0.974 是取样假象。

做法：同一批文件，**在整篇上等距取样** 20 个 765 字窗口，重算三对 AUC。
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

OUT = ROOT / "results" / "qq_human_spread.json"
SRC = ROOT / "作品"
AX = ["O3c", "O3", "S1", "C2", "C", "Bc", "ci"]
CJK = re.compile(r"[\u4e00-\u9fff]")
W = 765
PER_FILE = 20


def read(p: Path) -> str:
    for enc in ("utf-8", "utf-8-sig", "gb18030", "utf-16"):
        try:
            return p.read_text(encoding=enc)
        except Exception:  # noqa: BLE001
            continue
    return ""


def windows(t: str) -> list[str]:
    idx = [m.start() for m in CJK.finditer(t)]
    n = len(idx) // W
    if n < 1:
        return []
    picks = np.unique(np.linspace(0, max(n - 1, 0), min(PER_FILE, n)).astype(int))
    out = []
    for st in picks:
        i = int(st) * W
        if i + W > len(idx):
            continue
        cut = idx[i + W - 1] + 1
        head = t[:cut]
        k = head.rfind("。")
        seg = head[: k + 1] if k >= int(cut * 0.8) else head
        if len(CJK.findall(seg)) >= int(W * 0.85):
            out.append(seg)
    return out


def main() -> int:
    data: dict[str, list] = {"何夕": [], "王晋康": [], "韩松": []}
    for p in sorted(SRC.rglob("*.txt")):
        for a in data:
            if a not in str(p):
                continue
            for seg in windows(read(p)):
                ft = B.feat(seg)
                data[a].append([float(ft[x]) for x in AX])
    for a, v in data.items():
        print("%-4s %4d 窗口（整篇等距）" % (a, len(v)))
    print("\n=== 整篇等距取样 vs 开��取样 ===")
    print("%-9s %10s %12s" % ("作者对", "整篇等距", "开头120窗"))
    head = {"何夕/王晋康": 0.9256, "何夕/韩松": 0.9963, "王晋康/韩松": 0.9961}
    res, cells = {}, []
    for a, b in combinations(data, 2):
        A = np.array(data[a], float)
        Bm = np.array(data[b], float)
        r = float(half_auc(A, Bm, 30, seed=71))
        k = "%s/%s" % (a, b)
        cells.append(r)
        res[k] = r
        print("%-9s %10.4f %12.4f" % (k, r, head[k]))
    print("%-9s %10.4f %12.4f" % ("均值", float(np.mean(cells)), 0.9727))
    print("\n台账锚点（语料自带分块）：0.794 / 0.831 / 0.841，均值 0.822")
    OUT.write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
    print("已写 %s" % OUT.name)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
