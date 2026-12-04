# -*- coding: utf-8 -*-
"""R372：纯脚本重分段——只移动段落边界，一个字都不改。

用法：python -X utf8 code/repara.py --src rs5 --dst pg [--target 39] [--seed 20261205]
"""
from __future__ import annotations

import argparse
import random
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

CJK = re.compile(r"[\u3400-\u4dbf\u4e00-\u9fff]")
SENT = re.compile(r"[^。！？…\n]+[。！？…]*")


def n(s: str) -> int:
    return len(CJK.findall(s))


def reparas(text: str, target: int, rng: random.Random, short_p: float = 0.35) -> str:
    """在原段落内部重新切段：累积到 target 即断；短句可按概率单独成段。"""
    out: list[str] = []
    for para in text.split("\n"):
        para = para.strip()
        if not para:
            continue
        sents = [s for s in SENT.findall(para) if s.strip()]   # 不能用 n(s)>0：单独的「”」会被丢掉
        if not sents:
            continue
        buf: list[str] = []
        cur = 0
        for s in sents:
            # 收尾引号/标点不许孤行：直接黏到当前段
            if s[0] in "”」』，。、；：":
                buf.append(s)
                continue
            k = n(s)
            # 短句按概率单独成段（模拟"一句话的段落"）
            if buf and k <= 25 and rng.random() < short_p:
                out.append("".join(buf))
                buf, cur = [], 0
            buf.append(s)
            cur += k
            if cur >= target * (0.75 + 0.5 * rng.random()):
                out.append("".join(buf))
                buf, cur = [], 0
        if buf:
            out.append("".join(buf))
    # 后处理：任何以收尾引号开头的段，黏回上一段（防止断点正好落在引号前）
    merged: list[str] = []
    for x in out:
        if merged and x[0] in "”」』":
            merged[-1] += x
        else:
            merged.append(x)
    return "\n\n".join(merged) + "\n"


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--src", default="rs5")
    ap.add_argument("--dst", default="pg")
    ap.add_argument("--target", type=int, default=39)
    ap.add_argument("--seed", type=int, default=20261205)
    a = ap.parse_args()
    src = ROOT / "results" / "gen_v9" / a.src
    dst = ROOT / "results" / "gen_v9" / a.dst
    dst.mkdir(parents=True, exist_ok=True)
    if (src / "entities.json").exists():
        (dst / "entities.json").write_bytes((src / "entities.json").read_bytes())
    for f in sorted(src.glob("sc*.md")):
        rng = random.Random(a.seed)
        t = f.read_text(encoding="utf-8")
        out = reparas(t, a.target, rng)
        same = "".join(CJK.findall(t)) == "".join(CJK.findall(out))
        (dst / f.name).write_text(out, encoding="utf-8", newline="")
        print("%-5s 汉字 %d 段 %d -> %d  汉字守恒 %s" %
              (f.stem, n(t), len([p for p in t.split("\n") if p.strip()]),
               len([p for p in out.split("\n") if p.strip()]), "同" if same else "异"))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
