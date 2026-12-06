"""P95 跨体裁先验（预注册见 `plans/369`）。

非科幻人类源（`作品/` 内，GBK）：完美世界 / 道诡异仙 / 龙族。
切窗与 `qq_human_band.windows` 相同（765 汉字、整句对齐），每篇最多 400 窗口。
机器侧 `lean6` 四批，同一规则切窗。

判据（先写死）：
  G1 机器均值 ≤ 本地作者对最低值 +0.02 ⇒ 跨体裁稳健
  G2 机器均值 >  本地作者对最低值 +0.05 ⇒ 体裁特异（引用必须加"仅限科幻"）
  灰带 ⇒ 报数不下结论
"""
from __future__ import annotations

import json
import sys
from itertools import combinations
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
import band_twoside as B  # noqa: E402
from qq_human_band import windows  # noqa: E402
from qq_author_auc import half_auc  # noqa: E402

OUT = ROOT / "results" / "qq_genre_prior.json"
POOL = ROOT / "results" / "pool_n19"
AX = ["O3c", "O3", "S1", "C2", "C", "Bc", "ci"]
FILES = {"完美世界": "完美世界.txt", "道诡异仙": "道诡异仙.txt", "龙族": "龙族[1-3部全].txt"}
LEAN6 = ["p64L_200", "p72L_200", "lean6_b2_200", "lean6_b3_200"]
CAP = 400
SALVAGE = {}


def read2(p: Path) -> str:
    """严格多编码 → 最后 utf-8 replace（并记录挽救率，`道诡异仙.txt` 有坏字节）。"""
    raw = p.read_bytes()
    for enc in ("utf-8-sig", "gb18030", "utf-16"):
        try:
            return raw.decode(enc)
        except UnicodeDecodeError:
            continue
    t = raw.decode("utf-8", errors="replace")
    SALVAGE[p.name] = t.count("\ufffd")
    return t


def feats(segs) -> np.ndarray:
    rows = []
    for s in segs:
        ft = B.feat(s)
        rows.append([ft[k] for k in AX])
    return np.array(rows, float)


def machine_windows(tag: str) -> np.ndarray:
    rows = []
    for f in sorted((POOL / tag).glob("*.md")):
        for seg in windows(f.read_text(encoding="utf-8-sig")):
            ft = B.feat(seg)
            rows.append([ft[k] for k in AX])
            if len(rows) >= 400:
                return np.array(rows, float)
    return np.array(rows, float)


def main() -> int:
    byg = {}
    for g, fn in FILES.items():
        p = ROOT / "作品" / fn
        if not p.exists():
            print("缺文件：%s" % fn)
            continue
        segs = windows(read2(p))[:CAP]
        if not segs:
            print("%-6s 0 窗口（跳过）" % g)
            continue
        byg[g] = feats(segs)
        print("%-6s %4d 窗口  替换符 %d" % (g, len(byg[g]), SALVAGE.get(fn, 0)))
    if len(byg) < 2:
        print("非科幻窗口不足，退出")
        return 1

    H = np.vstack(list(byg.values()))
    print("\n非科幻人类合计 %d 窗口" % len(H))

    print("\n=== 本地带：三部作品两两 AUC ===")
    pairs = {}
    for a, b in combinations(byg, 2):
        v = float(half_auc(byg[a], byg[b], 120, seed=71))
        pairs["%s/%s" % (a, b)] = v
        print("  %-12s %.4f" % ("%s/%s" % (a, b), v))
    lo = min(pairs.values())

    print("\n=== 机器 vs 非科幻人类（同规则切窗）===")
    got = {}
    for t in LEAN6:
        M = machine_windows(t)
        a = float(half_auc(H, M, 240, seed=777))
        got[t] = a
        print("  %-16s %4d 窗口  AUC %.4f" % (t, len(M), a))
    m = float(np.mean(list(got.values())))
    print("\n机器均值 %.4f ｜ 本地带最低 %.4f ｜ 差 %+.4f" % (m, lo, m - lo))

    if m <= lo + 0.02:
        verdict = "G1 ✅ 跨体裁稳健：结论可推广，不必加『仅限科幻』"
    elif m > lo + 0.05:
        verdict = "G2 ❗体裁特异：本线结论仅适用科幻/纯文学，所有引用面必须加限定"
    else:
        verdict = "灰带：报数不下结论"
    print("判据：%s" % verdict)

    OUT.write_text(json.dumps({"windows": {g: len(v) for g, v in byg.items()},
                               "pair_auc": pairs, "machine_auc": got,
                               "machine_mean": m, "local_min": lo,
                               "verdict": verdict}, ensure_ascii=False, indent=1),
                   encoding="utf-8")
    print("已写 %s" % OUT.name)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
