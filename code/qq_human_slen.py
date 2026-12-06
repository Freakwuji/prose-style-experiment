"""人类句长**分布**（不只是均值）：若人类是"长叙述 + 短对话"的双峰，那"统一拉长"必然失败。"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "results" / "qq_human_slen.json"
CJK = re.compile(r"[\u4e00-\u9fff]")
SENT = re.compile(r"[。！？]+")
SRC = ROOT / "作品"


def read(p: Path) -> str:
    for enc in ("utf-8", "utf-8-sig", "gb18030", "utf-16"):
        try:
            return p.read_text(encoding=enc)
        except Exception:  # noqa: BLE001
            continue
    return ""


def main() -> int:
    files = [p for p in SRC.rglob("*.txt") if re.search(r"何夕|王晋康|韩松", str(p))]
    lens = []
    for p in files:
        t = read(p)
        m = list(CJK.finditer(t))
        if len(m) < 765:
            continue
        head = t[: m[764].end()]
        k = head.rfind("。")
        if k > int(len(head) * 0.8):
            head = head[: k + 1]
        for s in SENT.split(head):
            n = len(CJK.findall(s))
            if n >= 2:
                lens.append(n)
    a = np.array(lens, float)
    print("人类句长（n=%d 句）：均值 %.1f 中位 %.0f p10 %.0f p25 %.0f p75 %.0f p90 %.0f 最大 %d"
          % (len(a), a.mean(), np.median(a), np.percentile(a, 10), np.percentile(a, 25),
             np.percentile(a, 75), np.percentile(a, 90), a.max()))
    short = (a <= 8).mean() * 100
    long_ = (a >= 40).mean() * 100
    mid = ((a > 8) & (a < 40)).mean() * 100
    print("结构：≤8字 %.1f%% ／ 9–39字 %.1f%% ／ ≥40字 %.1f%%" % (short, mid, long_))
    print("\n机器 lean6（p64L）：均值 21.5，句数 39 —— 全部挤在 9–39 区间")
    print("机器 p88_slen（统一拉长）：均值 29.0，句数 29.7，对话 4.1%（人类 8.1%）")
    OUT.write_text(json.dumps({
        "n": int(len(a)), "mean": float(a.mean()), "median": float(np.median(a)),
        "p10": float(np.percentile(a, 10)), "p25": float(np.percentile(a, 25)),
        "p75": float(np.percentile(a, 75)), "p90": float(np.percentile(a, 90)),
        "share_le8": float(short), "share_mid": float(mid), "share_ge40": float(long_),
    }, ensure_ascii=False, indent=1), encoding="utf-8")
    print("已写 %s" % OUT.name)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
