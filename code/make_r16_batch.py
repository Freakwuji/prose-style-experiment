# -*- coding: utf-8 -*-
"""R16 · M3 = E − 负面清单。

负面清单 = 提示词里所有"别这么写"的禁令：
  【句式】不要写「不是……，是……」这种先否定再纠正的句式
  【这些不要写】不要「……的那X」；一个自然段里不要连续两句都以意象/判断收尾

（【分句交界】里的"上一分句末字不许出现在下一分句开头""虚词不要密集"也算禁令，
但 M2 已经把整块删掉仍然 ≈50%，所以这里只删上面两块，让 M3 与 M2 互为对照：
 M2 = 删纹理配额，M3 = 删禁令，两者都与 E 比。）

预测：M3 对 E 显著 < 50%。若 ≈50%，禁令假说也不成立。

用法：python code/make_r16_batch.py → results/prompts_r16/{s1..s4}m3.txt
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "results" / "prompts_r7"
OUT = ROOT / "results" / "prompts_r16"
DROP = ["句式", "这些不要写"]

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass


def split_blocks(text: str):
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
    return head, [(n, b.strip()) for n, b in out]


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    n = 0
    for sid in ("s1", "s2", "s3", "s4"):
        head, bl = split_blocks((SRC / f"{sid}e.txt").read_text(encoding="utf-8"))
        names = [x for x, _ in bl]
        miss = [d for d in DROP if d not in names]
        if miss:
            raise SystemExit(f"!! {sid} 缺块 {miss}（实有 {names}）")
        keep = [(x, b) for x, b in bl if x not in DROP]
        scen = [ln for ln in head if ln.startswith("场景：")][0]
        body = ("写一段约 1200 字的中文科幻小说片段。一次成稿，不要先写草稿再改。\n\n"
                + scen + "\n\n" + "\n".join(b for _, b in keep))
        (OUT / f"{sid}m3.txt").write_text(body, encoding="utf-8")
        n += 1
        print(f"  {sid}m3: 保留 {len(keep)} 块，删 {len(DROP)} 块（{'、'.join(DROP)}）")
    print(f"\n{n} 份 → {OUT}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
