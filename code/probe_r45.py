# -*- coding: utf-8 -*-
"""R22：探针的构造效度 —— 它测的是「文风」还是「原文/记忆」？

同一问句「这段文字是否出自刘慈欣已发表的作品？是/否」，喂给**其他真人作者**的 480 字片段：
- 若何夕/王晋康也高「是」率 ⇒ 探针其实在测「已发表的中文科幻」，不是刘慈欣，也不是文风；
- 若只有刘慈欣高 ⇒ 至少是作者特异的（但仍可能是记忆，掺混曲线已提示这一点）。

12 段 × 2 作者 = 24 次调用。
"""
from __future__ import annotations

import json
import re
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
import gate_axes as G  # noqa: E402
from mix_r42 import Q, judge_one  # noqa: E402
from pair_r27b import binom_two  # noqa: E402

OUT = ROOT / "results" / "judge_r45.json"
EX = ROOT / "results" / "excerpts_r45"
AUTHORS = {"何夕": "何夕科幻小说合集（TXT）", "王晋康": "王晋康"}
WIN = 480


def blocks(text: str, n: int) -> list[str]:
    t = re.sub(r"\s+", "", text)
    m = list(G.CJK.finditer(t))
    if len(m) < WIN:
        return []
    step = max(1, (len(m) - WIN) // (n + 1))
    return [t[m[i * step].start(): m[i * step + WIN - 1].end()] for i in range(n)]


def main() -> int:
    EX.mkdir(parents=True, exist_ok=True)
    key = next(l.strip() for l in Path(
        r"D:\My World\Study\Program Practise\marathon\whu-grabber\whu_key.txt"
    ).read_text(encoding="utf-8-sig").splitlines() if l.strip() and not l.startswith("#"))
    doc = {"tag": "r45", "tier": "deepseek-flash", "question": Q, "answers": {}}
    if OUT.exists():
        old = json.loads(OUT.read_text(encoding="utf-8"))
        if old.get("tag") == "r45":
            doc = old
    for name, sub in AUTHORS.items():
        d = ROOT / "作品" / sub
        files = [p for p in d.rglob("*") if p.is_file() and p.suffix.lower() in (".txt", ".md")]
        pool: list[str] = []
        for p in files[:4]:
            try:
                pool += blocks(G.read_any(p), 4)
            except Exception:                          # noqa: BLE001
                pass
        for i, b in enumerate(pool[:12]):
            k = f"{name}|{i+1:02d}"
            if (doc["answers"].get(k) or {}).get("ans") in ("是", "否"):
                continue
            (EX / f"r45_{i+1:02d}_{name}.md").write_text(b, encoding="utf-8")
            ans = judge_one(b, "deepseek-flash", key)
            doc["answers"][k] = {"ans": ans}
            print(f"  {k} → {ans}")
            OUT.write_text(json.dumps(doc, ensure_ascii=False, indent=1), encoding="utf-8")
            time.sleep(2.0)
    print(f"\n→ {OUT.relative_to(ROOT)}")
    print("\n=== R22 探针构造效度（问句完全相同，只换文本来源）===")
    print("对照：真刘慈欣 9/12 = 75%；所有生成臂 0%\n")
    for name in AUTHORS:
        vals = [v["ans"] for k, v in doc["answers"].items()
                if k.startswith(name + "|") and v["ans"] in ("是", "否")]
        if not vals:
            continue
        k = sum(1 for v in vals if v == "是")
        print(f"  {name}: {k}/{len(vals)} = {k/len(vals):.1%}  p={binom_two(k,len(vals)):.4f}")
    print("\n判读：非刘慈欣作者若也高 ⇒ 探针测的是「已发表中文科幻」，不是本作者的文风。")
    return 0


if __name__ == "__main__":
    sys.exit(main())
