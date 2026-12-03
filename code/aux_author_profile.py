# -*- coding: utf-8 -*-
"""辅助侧 R190：把 18 项特征移到**作者层面**，检验「作者级风格标记」假说（零判者调用）。

H 帧已建立的排序（§39）：**王晋康 < 刘慈欣 < R101**（刘胜王 12/12；R101 胜刘 16/16）。
本轮用作者级均值（每位 100 个 800 字窗口，远稳于「2 篇/组」）找有没有维度呈这个单调序：
  候选维度须满足 f(王) < f(刘) < f(R101)（或全反向）。
若无维度满足 ⇒ H 帧的轴不在已测特征空间内（与 L 帧的结论一致，但这次是作者层面）。
"""
from __future__ import annotations

import json
import re
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
from aux_proxy_screen import feats  # noqa: E402
from aux_r160 import CJK  # noqa: E402

CAP, WIN = 100, 800
SRC = {
    "王": ROOT / "作品" / "_H带外部" / "王晋康",
    "刘": ROOT / "作品" / "刘慈欣小说全合集-50篇短中长.txt",
    "何": ROOT / "作品" / "何夕科幻小说合集（TXT）",
    "韩": ROOT / "作品" / "韩松",
}
TEXTS = {
    "R101": [ROOT / "results/samples_r97/s1n12.md", ROOT / "results/samples_r97/s2n12.md"],
    "r145": [ROOT / "results/samples_r145/qwen38flash_1.md", ROOT / "results/samples_r145/qwen38flash_2.md"],
}


def read_any(p: Path) -> str:
    for enc in ("utf-8", "gbk", "gb18030"):
        try:
            t = p.read_text(encoding=enc)
            if len(CJK.findall(t)) > 100:
                return t
        except Exception:
            continue
    return p.read_text(encoding="utf-8", errors="ignore")


def windows(a: str) -> list[str]:
    files = sorted(SRC[a].rglob("*.txt")) if SRC[a].is_dir() else [SRC[a]]
    out = []
    for f in files:
        s = "".join(p for p in re.split(r"\n+", read_any(f)) if p.strip())
        for i in range(0, len(s) - WIN, WIN // 2):
            seg = s[i:i + WIN]
            if len(CJK.findall(seg)) >= 700:
                out.append(seg)
                if len(out) >= CAP:
                    return out
    return out


def main() -> None:
    hz = "".join(CJK.findall((ROOT / "作品" / "刘慈欣小说全合集-50篇短中长.txt").read_text(encoding="utf-8", errors="replace")))
    bg = Counter(hz[i:i + 2] for i in range(len(hz) - 1))
    total, V = sum(bg.values()), len(bg)

    prof = {}
    for a in SRC:
        ws = windows(a)
        rows = [feats(w, bg, total, V) for w in ws]
        prof[a] = {k: sum(r[k] for r in rows) / len(rows) for k in rows[0]}
        print(f"{a}: {len(rows)} 窗口")
    for g, files in TEXTS.items():
        rows = [feats(p.read_text(encoding="utf-8"), bg, total, V) for p in files]
        prof[g] = {k: sum(r[k] for r in rows) / len(rows) for k in rows[0]}
        print(f"{g}: {len(rows)} 篇")

    order = ["王", "刘", "R101"]
    print(f"\n{'特征':16s} " + " ".join(f"{g:>8s}" for g in order + ["何", "韩", "r145"]) + "   单调 王<刘<R101？")
    hits = []
    for k in prof["王"]:
        v = [prof[g][k] for g in order]
        mono_up = v[0] < v[1] < v[2]
        mono_dn = v[0] > v[1] > v[2]
        tag = "✅升" if mono_up else ("✅降" if mono_dn else "")
        if tag:
            hits.append((k, tag, v))
        print(f"{k:16s} " + " ".join(f"{prof[g][k]:8.3f}" for g in order + ["何", "韩", "r145"]) + f"   {tag}")
    print(f"\n满足「王<刘<R101」的维度：{[(k, t) for k, t, _ in hits] or '无'}")
    (ROOT / "results" / "aux_author_profile.json").write_text(
        json.dumps(prof, ensure_ascii=False, indent=1), encoding="utf-8")
    print("→ results/aux_author_profile.json")


if __name__ == "__main__":
    main()
