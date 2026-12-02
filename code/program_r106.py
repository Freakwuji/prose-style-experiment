# -*- coding: utf-8 -*-
"""R106（低 API）：窗口起点格式对照（24 对，加功效）。
R107（中 API）：2×2 因子 —— 模型 {deepseek-flash, qwen-flash} × 规则 {旧提示词, UNEVEN 定性规则}。
  同场景、每格 6 篇、temperature=1；写入 manifest 记录模型/提示词哈希/日期。
  判定：4 组配对（各 6 对 × 双向 = 12 次），L 问句。
"""
from __future__ import annotations

import hashlib
import json
import random
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
import program_r53 as P  # noqa: E402
import program_r60 as G  # noqa: E402
from program_r66 import gen_model  # noqa: E402
from program_r83 import LIU  # noqa: E402
from program_r105 import Q_H, Q_L, cut_mid, cut_sentence  # noqa: E402

OUT107 = ROOT / "results" / "samples_r107"
MANIFEST = OUT107 / "manifest.json"


def r106(doc):
    raw = LIU.read_text(encoding="utf-8", errors="ignore")
    rng = random.Random(99)
    pairs = []
    while len(pairs) < 24:
        st = rng.randrange(4000, len(raw) - 3000)
        m = cut_mid(raw, st)
        s = cut_sentence(raw, st + 20)
        if not m or not s or len(m) < 400 or len(s) < 400:
            continue
        pairs.append((f"f{len(pairs)}", m, s))
    print(f"  配对 {len(pairs)}")
    P.run(doc, "R106H", pairs, {"H": Q_H}, "deepseek-flash", "半句 vs 句首（H）")
    P.run(doc, "R106L", pairs, {"L": Q_L}, "deepseek-flash", "半句 vs 句首（L）")


def r107(doc, n_per=6):
    OUT107.mkdir(parents=True, exist_ok=True)
    old = (ROOT / "results" / "prompts_r27" / "old_s1n4.txt").read_text(encoding="utf-8")
    une = G.SCENE + "\n\n" + G.UNEVEN + "\n\n要求约 1200 字，一次成稿。"
    man = json.loads(MANIFEST.read_text(encoding="utf-8")) if MANIFEST.exists() else {}
    cells = {
        "d_old": ("deepseek-flash", old),
        "d_une": ("deepseek-flash", une),
        "q_old": ("qwen-flash", old),
        "q_une": ("qwen-flash", une),
    }
    for name, (model, prompt) in cells.items():
        for i in range(1, n_per + 1):
            f = OUT107 / f"{name}_{i}.md"
            key = f"{name}_{i}"
            if f.exists() and len(f.read_text(encoding="utf-8")) >= 300:
                continue
            txt = ""
            for attempt in range(3):
                try:
                    txt = gen_model(prompt, model)
                    break
                except Exception as e:  # noqa: BLE001
                    print(f"  {key} 第{attempt+1}次异常 {type(e).__name__}")
                    time.sleep(15)
            if txt and len(txt) >= 300:
                f.write_text(txt, encoding="utf-8")
                man[key] = {
                    "model": model,
                    "prompt_sha256": hashlib.sha256(prompt.encode("utf-8")).hexdigest()[:16],
                    "chars": len(txt),
                    "date": time.strftime("%Y-%m-%d %H:%M"),
                }
                MANIFEST.write_text(json.dumps(man, ensure_ascii=False, indent=1), encoding="utf-8")
                print(f"  {key} {len(txt)} 字")
            else:
                print(f"  {key} 失败/过短")
    print(f"  manifest {len(man)} 条")


def r107judge(doc):
    cells = {}
    for name in ("d_old", "d_une", "q_old", "q_une"):
        cells[name] = [p.read_text(encoding="utf-8") for p in sorted(OUT107.glob(f"{name}_*.md"))]
    n = min(len(v) for v in cells.values())
    print(f"  每格 {n} 篇")
    comps = [
        ("R_d", cells["d_old"], cells["d_une"], "规则效应 @ deepseek"),
        ("R_q", cells["q_old"], cells["q_une"], "规则效应 @ qwen"),
        ("M_old", cells["d_old"], cells["q_old"], "模型效应 @ 旧提示词"),
        ("M_une", cells["d_une"], cells["q_une"], "模型效应 @ UNEVEN"),
    ]
    for tag, a, b, label in comps:
        pairs = [(f"{tag}{i}", a[i], b[i]) for i in range(n)]
        P.run(doc, f"R107{tag}", pairs, {"L": Q_L}, "deepseek-flash", label)


if __name__ == "__main__":
    doc = P.load()
    for r in (sys.argv[1:] or ["R106", "R107", "R107judge"]):
        {"R106": r106, "R107": lambda d: r107(d), "R107judge": r107judge}.get(r, lambda _: None)(doc)
