# -*- coding: utf-8 -*-
"""`plans/625`：**输出合法性门**的独立审计（0 calls）——扫全池 `a_*` 臂，统计崩坏稿。

崩坏的四类（本线从未系统量化过，`A189` 只抓到 3 例）：
  V1 极端长度：<450 或 >1300 汉字（长度窗是 600–900，向两边各留 25% 余量）
  V2 极端咬合：`O3c` > 90（带的上界是 78.26）或 `O3c` == 0
  V3 句级重复：唯一句占比 < 0.5（退化重复的直接指标）
  V4 段落塌缩：句数 < 5（截断/拼接）

用法：
  python -X utf8 code/qa_validity.py [--tag a_xxx] [--top 15]
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import band_twoside as BS          # noqa: E402
import cohesion as CO              # noqa: E402
import gen_pool_n19 as G           # noqa: E402

BASE = ROOT / "results" / "pool_n19"


def opt(name: str, default: str) -> str:
    if name in sys.argv:
        return sys.argv[sys.argv.index(name) + 1]
    for a in sys.argv:
        if a.startswith(name + "="):
            return a.split("=", 1)[1]
    return default


def numkey(p: Path) -> tuple[str, int]:
    head = p.stem.rstrip("0123456789")
    return head, int(p.stem[len(head):] or 0)


def flags(text: str) -> list[str]:
    out = []
    n = G.CJK(text)
    if n < 450 or n > 1300:
        out.append("V1长度")
    try:
        o = BS.feat(text)["O3c"]
    except Exception:
        o = -1.0
    if o <= 0 or o > 90:
        out.append("V2咬合")
    ss = [s.strip() for s in CO.split_sents(text) if s.strip()]
    if ss:
        if len(set(ss)) / len(ss) < 0.5:
            out.append("V3重复")
        if len(ss) < 5:
            out.append("V4句数")
    return out


def main() -> int:
    only = opt("--tag", "")
    top = int(opt("--top", "15"))
    dirs = [BASE / only] if only else sorted([d for d in BASE.iterdir() if d.is_dir() and d.name.startswith("a_")])
    tot = flagged = 0
    per_arm, hits = {}, []
    for d in dirs:
        files = sorted(d.glob("s*c*.md"), key=numkey)
        if not files:
            continue
        arm_bad = 0
        for f in files:
            try:
                t = f.read_text(encoding="utf-8-sig").strip()
            except Exception:
                continue
            tot += 1
            fl = flags(t)
            if fl:
                flagged += 1
                arm_bad += 1
                hits.append((d.name, f.stem, G.CJK(t), round(BS.feat(t)["O3c"], 1), ",".join(fl)))
        per_arm[d.name] = (len(files), arm_bad)
    print("扫描 %d 个臂、%d 篇；崩坏 %d 篇（%.2f%%）" % (len(per_arm), tot, flagged, 100 * flagged / max(tot, 1)))
    bad_arms = sorted(per_arm.items(), key=lambda kv: -kv[1][1])
    print("\n-- 崩坏最多的臂")
    for name, (n, bad) in bad_arms[:top]:
        if bad:
            print("   %-22s %3d/%3d（%.0f%%）" % (name, bad, n, 100 * bad / n))
    print("\n-- 崩坏篇样例（前 %d）" % min(top, len(hits)))
    for h in hits[:top]:
        print("   %-20s %-9s 字%5d O3c%7.1f  %s" % h)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
