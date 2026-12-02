# -*- coding: utf-8 -*-
"""R66：合并两个有效杠杆 —— deepseek-flash + 「不许整齐/结尾不总结」规则。

生成 4 份（模型=deepseek-flash，effort=none），再分别与 d、r44、t 做双侧 2AFC（L 问句）。
若 d_uneven 既能胜 d 又能胜 r44，则给出可落地的生成配方。
"""
from __future__ import annotations

import json
import re
import sys
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
import program_r53 as P  # noqa: E402
import program_r60 as G  # noqa: E402

OUT = ROOT / "results" / "samples_r66"
S28 = ROOT / "results" / "samples_r28"


def gen_model(prompt: str, model: str) -> str:
    payload = {"model": model, "temperature": 1, "max_tokens": 6000,
               "reasoning_effort": "none",
               "messages": [{"role": "user", "content": prompt}]}
    body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    for att in range(6):
        try:
            req = urllib.request.Request(P.API, data=body,
                                         headers={"Authorization": f"Bearer {P.KEY}",
                                                  "Content-Type": "application/json; charset=utf-8"})
            with urllib.request.urlopen(req, timeout=600) as r:
                ch = json.loads(r.read().decode("utf-8"))["choices"][0]["message"]
                return (ch.get("content") or "").strip()
        except Exception as e:                                 # noqa: BLE001
            print("   retry:", str(e)[:60])
            time.sleep(65.0 if "429" in str(e) else 5.0 * (att + 1))
    return ""


def r66(doc):
    OUT.mkdir(parents=True, exist_ok=True)
    prompt = f"{G.SCENE}\n\n{G.UNEVEN}\n\n要求约 1200 字，一次成稿。"
    for i in range(1, 5):
        f = OUT / f"s{i}du.md"
        if f.exists() and len(f.read_text(encoding="utf-8")) > 400:
            continue
        txt = gen_model(prompt, "deepseek-flash")
        n = len(re.findall(r"[\u4e00-\u9fa5]", txt))
        print(f"  d_uneven s{i}: {n} 汉字")
        if n >= 600:
            f.write_text(txt, encoding="utf-8")
        time.sleep(2)
    du = sorted(OUT.glob("s*du.md"))
    print(f"  d_uneven {len(du)} 份")
    if not du:
        return
    d = [S28 / f"s{i}d.md" for i in range(1, 7) if (S28 / f"s{i}d.md").exists()]
    P.run(doc, "R66d", P.build_pairs(du, d, n_per=2, limit=8),
          {"L": P.FRAMES["L"]}, "deepseek-flash", "d_uneven")
    P.run(doc, "R66r", P.build_pairs(du, P.r44_files(), n_per=2, limit=8),
          {"L": P.FRAMES["L"]}, "deepseek-flash", "d_uneven")
    P.run(doc, "R66t", P.build_pairs(du, P.tfiles(), n_per=2, limit=8),
          {"L": P.FRAMES["L"]}, "deepseek-flash", "d_uneven")


if __name__ == "__main__":
    r66(P.load())
