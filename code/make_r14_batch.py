# -*- coding: utf-8 -*-
"""R14 · 消融：E 臂（冠军，28/32）拆成两层，各删一层，看哪层是有效成分。

读 `results/prompts_r7/s*e.txt`（44 行，十几个【】块），按块名删：

  M1 = E − 版面统计块   （删【数字】【段落】【分段与篇幅】【对白】）
       检验：段数/段均长/每段句数/引号占比这类"版面"约束是不是废话（或者有害）。
  M2 = E − 句法纹理块   （删【分句交界处怎么开头】【句子长短要拉开】【定语】【长短句配比】）
       检验：分句起头分布/顶针禁止/长短句配比/双的字定语是不是 E 的真本事。

预注册判据（`plans/19`）：
  · M1 对 E ≥ 50% → 版面块无贡献，删掉不吃亏（若 > 65% 则有害）
  · M2 对 E ≤ 50% 且明显低 → 句法纹理块是真本事，方向定在纹理上
  · 另附正反双版本，位置效应精确抵消。

用法：python code/make_r14_batch.py → results/prompts_r14/{s1..s4}{m1,m2}.txt
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "results" / "prompts_r7"
OUT = ROOT / "results" / "prompts_r14"

LAYOUT = ["数字", "段落", "分段与篇幅", "对白"]
TEXTURE = ["分句交界处怎么开头", "句子长短要拉开", "定语", "长短句配比"]

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass


def blocks(text: str) -> tuple[str, list[tuple[str, str]]]:
    """返回（题头, [(块名, 块文本)]）。块以行首【名】开始，到下个【】或文末为止。"""
    lines = text.splitlines()
    head, cur, out = [], None, []
    for ln in lines:
        m = re.match(r"^【([^】]+)】", ln.strip())
        if m:
            if cur:
                out.append(cur)
            cur = [m.group(1), ln]
        elif cur:
            cur[1] += "\n" + ln
        else:
            head.append(ln)
    if cur:
        out.append(cur)
    return "\n".join(head).strip(), [(n, b.strip()) for n, b in out]


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    made = []
    for sid in ("s1", "s2", "s3", "s4"):
        head, bl = blocks((SRC / f"{sid}e.txt").read_text(encoding="utf-8"))
        names = [n for n, _ in bl]
        for tag, drop in (("m1", LAYOUT), ("m2", TEXTURE)):
            keep = [(n, b) for n, b in bl if n not in drop]
            missing = [d for d in drop if d not in names]
            if missing:
                raise SystemExit(f"!! {sid}{tag} 没找到要删的块：{missing}（实有 {names}）")
            body = "写一段约 1200 字的中文科幻小说片段。一次成稿，不要先写草稿再改。\n\n"
            scen = [ln for ln in head.splitlines() if ln.startswith("场景：")]
            body += (scen[0] if scen else "") + "\n\n"
            body += "\n".join(b for _, b in keep)
            (OUT / f"{sid}{tag}.txt").write_text(body, encoding="utf-8")
            made.append((f"{sid}{tag}", len(keep), len(bl) - len(keep)))
    for n, k, d in made:
        print(f"  {n}: 保留 {k} 块，删掉 {d} 块")
    print(f"\n{len(made)} 份 → {OUT}（每份 {len(made[0]) and ''}约 1200 字目标）")
    print("生成量：4 场景 × 2 变体 × 1 重复 = 8 份")
    return 0


if __name__ == "__main__":
    sys.exit(main())
