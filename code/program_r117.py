# -*- coding: utf-8 -*-
"""R117：few-shot 语感锚 —— 内容固定 brief + 两段真人原文作为"风格参考"。

对照：base（仅 brief，已有 6 篇）vs fs（brief + 2 段约 300 字的刘慈欣原文，注明"只学语感，勿抄内容"）。
每臂 6 篇、temperature=1、L 问句、2 次重复（6 对 × 双向 × 2 = 24 次）。
"""
from __future__ import annotations

import hashlib
import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
import program_r53 as P  # noqa: E402
import program_r109 as R  # noqa: E402
from program_r66 import gen_model  # noqa: E402
from program_r83 import LIU  # noqa: E402

Q_L = "下面两段中文小说片段，哪一段更像刘慈欣已发表作品的文风？只回答 A 或 B。"
OUT = ROOT / "results" / "samples_r117"
MAN = OUT / "manifest.json"
EXCERPT_OFFSETS = (120000, 480000)   # 取语料中两处作风格参考


def make_prompt() -> str:
    raw = LIU.read_text(encoding="utf-8", errors="ignore")
    refs = []
    for off in EXCERPT_OFFSETS:
        seg = raw[off:off + 300]
        refs.append(seg.strip())
    return (R.BRIEF + "\n\n【风格参考——只学语感与句子节奏，不要照抄其中的人物、事件或句子】\n"
            + "\n\n---\n\n".join(refs))


def gen_all(n_per=6):
    OUT.mkdir(parents=True, exist_ok=True)
    prompt = make_prompt()
    man = json.loads(MAN.read_text(encoding="utf-8")) if MAN.exists() else {}
    for i in range(1, n_per + 1):
        f = OUT / f"fs_{i}.md"
        if f.exists() and len(f.read_text(encoding="utf-8")) >= 400:
            continue
        txt = ""
        for attempt in range(3):
            try:
                txt = gen_model(prompt, "deepseek-flash")
                break
            except Exception as e:  # noqa: BLE001
                print(f"  fs_{i} 异常 {type(e).__name__}")
                time.sleep(15)
        if txt and len(txt) >= 400:
            f.write_text(txt, encoding="utf-8")
            man[f"fs_{i}"] = {"model": "deepseek-flash",
                              "prompt_sha256": hashlib.sha256(prompt.encode("utf-8")).hexdigest()[:16],
                              "chars": len(txt), "date": time.strftime("%Y-%m-%d %H:%M")}
            MAN.write_text(json.dumps(man, ensure_ascii=False, indent=1), encoding="utf-8")
            print(f"  fs_{i} {len(txt)} 字")
        else:
            print(f"  fs_{i} 失败")


def judge(doc, reps=2):
    base = [p.read_text(encoding="utf-8") for p in sorted(R.OUT.glob("base_*.md"))]
    fs = [p.read_text(encoding="utf-8") for p in sorted(OUT.glob("fs_*.md"))]
    n = min(len(base), len(fs))
    if not n:
        print("  样本不足")
        return
    left_wins = tot = 0
    for i in range(n):
        for order in ("AB", "BA"):
            a, b = (base[i], fs[i]) if order == "AB" else (fs[i], base[i])
            for rep in range(reps):
                k = f"baseVfs|{i}|{order}|{rep}"
                v = P.get(doc, "R117", k)
                if v is None:
                    v = P.letter(P.ask(f"{Q_L}\n\n【A】\n{a}\n\n【B】\n{b}"))
                    P.put(doc, "R117", k, {"pick": v})
                    P.time.sleep(0.8)
                pick = v["pick"] if isinstance(v, dict) else v
                if pick in ("A", "B"):
                    tot += 1
                    left_wins += (pick == "A") if order == "AB" else (pick == "B")
    print(f"  base vs fs: {left_wins}/{tot} = {left_wins/max(tot,1):.1%}")


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "gen"
    if cmd == "gen":
        gen_all()
    else:
        judge(P.load())
