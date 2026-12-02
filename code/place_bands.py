# -*- coding: utf-8 -*-
"""R35：把我的样本放进 L 带 / H 带的 13 轴分布里，看它落在哪条带的哪一段。

不是重算人类的带（那由对方会话的 `h_band.py` 算好、存进 `results/h_band_windows.json`），
而是**只读那份带**，用同一个 `gate_axes.axes` 量我的样本，逐轴报三次比较：
    vs L 带 IQR（P25–P75） / vs H 带 IQR / 或两条带都在外面。

为什么值得做：Δ 是一个把 60 维合成一维的数字，判完只知道「远」；
13 轴能给「远在哪一条上」，而这是能拿去改写作的唯一信息。

用法：
    python code/place_bands.py                 # 全部臂
    python code/place_bands.py samples_r26     # 只看一个臂
只读，不写盘。
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8")

from gate_axes import axes  # noqa: E402
from gate_calibration import CJK  # noqa: E402

BANDS = ROOT / "results" / "h_band_windows.json"
SHOW = ["comma_per_sent", "para_mean", "n_para", "sent_cv", "quote_pct",
        "short4_pct", "three_short", "para_end_ratio", "para_end_cv",
        "para_end_pron%", "para_end_short10%"]


def load_samples(dirs: list[str]) -> list[tuple[str, dict, int]]:
    out = []
    for d in dirs:
        for p in sorted((ROOT / "results" / d).glob("*.md")):
            t = p.read_text(encoding="utf-8-sig")
            a = axes(t)
            if a:
                out.append((f"{d}/{p.stem}", a, len(CJK.findall(t))))
    return out


def main() -> int:
    dirs = sys.argv[1:] or ["samples_r26", "samples_r31", "samples_r32",
                            "samples_r33", "samples_r34"]
    bands = json.loads(BANDS.read_text(encoding="utf-8"))["bands"]
    L, H = bands["L"], bands["H"]
    rows = load_samples(dirs)
    if not rows:
        print("没有可量的样本")
        return 1

    cs = [c for _, _, c in rows]
    print(f"样本 {len(rows)} 份，汉字 {min(cs)}–{max(cs)}（人类窗口 WIN=1000、MIN_CJK=0.82）；每条轴的判定：L=落 L 带 IQR  H=落 H 带 IQR  = 两条都在外\n")
    tally = {"L": 0, "H": 0, "=": 0, "LH": 0}
    for key in SHOW:
        if key not in L or key not in H:
            continue
        cells = []
        cnt = {"L": 0, "H": 0, "=": 0, "LH": 0}
        for _, a, _c in rows:
            v = a.get(key)
            if v is None:
                continue
            inL = L[key]["P25"] <= v <= L[key]["P75"]
            inH = H[key]["P25"] <= v <= H[key]["P75"]
            tag = "LH" if (inL and inH) else ("L" if inL else ("H" if inH else "="))
            cnt[tag] += 1
            cells.append(tag)
        for k in cnt:
            tally[k] += cnt[k]
        vals = [a.get(key) for _, a, _c in rows if a.get(key) is not None]
        vtxt = (f"  我={vals[0]:7.2f}" if len(vals) == 1 else
                f"  我=[{min(vals):.2f},{max(vals):.2f}]")
        print(f"{key:20s} L[{L[key]['P25']:8.2f},{L[key]['P75']:8.2f}]  "
              f"H[{H[key]['P25']:8.2f},{H[key]['P75']:8.2f}]  "
              f"→ L{cnt['L']:2d} LH{cnt['LH']:2d} H{cnt['H']:2d} 外{cnt['=']:2d}   "
              f"{vtxt}{''.join(cells)}")

    print(f"\n合计（轴×样本）：落 L {tally['L']}  落 H {tally['H']}  "
          f"两带重叠区 {tally['LH']}  两条带都在外 {tally['=']}")
    print("注：LH = 两带 IQR 重叠，无法区分，不计入任何一边。")
    return 0


if __name__ == "__main__":
    sys.exit(main())
