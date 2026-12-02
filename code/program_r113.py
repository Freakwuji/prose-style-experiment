# -*- coding: utf-8 -*-
"""R113（零 API）：句长节奏画像 —— 解释 H 为何偏向生成臂、L 为何压平梯度。

对每个来源取 480 字窗口，统计：平均句长、句长 SD、短句(<12字)比例、长句(>45字)比例、
数字密度、逗号密度。比较真人（刘语料）vs 各臂。
"""
from __future__ import annotations

import re
import statistics as st
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
from program_r83 import LIU, windows_from  # noqa: E402

S28 = ROOT / "results" / "samples_r28"
S60 = ROOT / "results" / "samples_r60"
S66 = ROOT / "results" / "samples_r66"
S109 = ROOT / "results" / "samples_r109"


def sent_lens(t: str) -> list[int]:
    parts = [s for s in re.split(r"(?<=[。！？…])", t) if s.strip()]
    return [len(re.sub(r"\s", "", s)) for s in parts]


def profile(windows: list[str]) -> dict:
    L, sd, short, long_, dig, comma, quote = [], [], [], [], [], [], []
    for t in windows:
        ls = sent_lens(t)
        if len(ls) < 4:
            continue
        L.append(st.mean(ls))
        sd.append(st.pstdev(ls))
        short.append(sum(1 for x in ls if x < 12) / len(ls))
        long_.append(sum(1 for x in ls if x > 45) / len(ls))
        n = max(len(t), 1)
        dig.append(len(re.findall(r"\d", t)) / n * 100)
        comma.append(t.count("，") / n * 100)
        q = t.count("「") + t.count("“") + t.count("『")
        quote.append(q / n * 100)
    if not L:
        return {}
    return {
        "n": len(L), "句长": st.mean(L), "句长SD": st.mean(sd),
        "短句%": st.mean(short) * 100, "长句%": st.mean(long_) * 100,
        "数字/百字": st.mean(dig), "逗号/百字": st.mean(comma), "引号/百字": st.mean(quote),
    }


def windows_of(folder: Path, pattern: str, per_file: int = 3) -> list[str]:
    out = []
    for f in sorted(folder.glob(pattern)):
        t = f.read_text(encoding="utf-8")
        if len(t) < 600:
            out.append(t)
            continue
        step = max(1, (len(t) - 480) // per_file)
        for k in range(per_file):
            out.append(t[k * step:k * step + 480])
    return out


def main():
    liu = LIU.read_text(encoding="utf-8", errors="ignore")
    groups = {
        "real_刘": windows_from(liu, 40),
        "r44": windows_of(ROOT / "results" / "samples_r44", "s*r44.md"),
        "t": windows_of(S28, "s?t.md"),
        "c": windows_of(S28, "s?c.md"),
        "d": windows_of(S28, "s?d.md"),
        "uneven": windows_of(S60, "s*uneven.md"),
        "d_uneven": windows_of(S66, "s*du.md"),
        "r109_base": windows_of(S109, "base_*.md"),
        "r109_quota": windows_of(S109, "quota_*.md"),
    }
    hdr = f"{'来源':<12}{'n':>4}{'句长':>7}{'SD':>7}{'短句%':>8}{'长句%':>8}{'数字':>7}{'逗号':>7}{'引号':>7}"
    print(hdr)
    for name, ws in groups.items():
        p = profile(ws)
        if not p:
            print(f"{name:<12}  （样本不足）")
            continue
        print(f"{name:<12}{p['n']:>4}{p['句长']:>7.1f}{p['句长SD']:>7.1f}{p['短句%']:>8.1f}"
              f"{p['长句%']:>8.1f}{p['数字/百字']:>7.2f}{p['逗号/百字']:>7.2f}{p['引号/百字']:>7.2f}")


if __name__ == "__main__":
    main()
