# -*- coding: utf-8 -*-
"""辅助侧 R153：同一批文本上 L 帧 vs H 帧的 A/A 同文对照。

假设：H 问句（「哪一段更像一位人类作家写的？」）带饱和 A 默认；L 问句（「哪一段更像刘慈欣已发表作品的文风？」）近无偏。
R144 在 L 帧测到 54.2%（n=24），R150 在 H 帧测到 100%（n=8）——但两者用的文本不同，不能直接比。
本轮用**完全相同的 4 段文本**，各帧各 3 次重复，共 12 次调用，直接对照。
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
import program_r53 as P  # noqa: E402

P.STORE = ROOT / "results" / "aux_r153.json"
TEXTS = {
    "real1": ROOT / "evals/blind/r6/src/s1.txt",
    "real2": ROOT / "evals/blind/r6/src/s2.txt",
    "r101a": ROOT / "results/samples_r97/s1n12.md",
    "r101b": ROOT / "results/samples_r97/s2n12.md",
}
REPS = 3


def main() -> None:
    doc = P.load()
    for name, p in TEXTS.items():
        t = p.read_text(encoding="utf-8")
        for f in ("L", "H"):
            for rep in range(REPS):
                k = f"{name}|{f}|r{rep}"
                if P.get(doc, "R153AA", k) is not None:
                    continue
                prompt = f"{P.FRAMES[f]}\n\n【A】\n{t}\n\n【B】\n{t}"
                P.put(doc, "R153AA", k, {"pick": P.letter(P.ask(prompt, cap=512, effort="none")),
                                         "frame": f, "text": name,
                                         "chars": len(t)})
    for f in ("L", "H"):
        picks = [v["pick"] for v in doc["data"].get("R153AA", {}).values()
                 if isinstance(v, dict) and v.get("frame") == f]
        a = picks.count("A")
        print(f"  {f} 帧同文：A={a}/{len(picks)} = {a / max(len(picks), 1):.0%}")
    print()
    for name in TEXTS:
        row = []
        for f in ("L", "H"):
            ps = [v["pick"] for v in doc["data"].get("R153AA", {}).values()
                  if isinstance(v, dict) and v.get("frame") == f and v.get("text") == name]
            row.append(f"{f}:A={ps.count('A')}/{len(ps)}")
        print(f"  {name:7s} " + "  ".join(row))


if __name__ == "__main__":
    main()
