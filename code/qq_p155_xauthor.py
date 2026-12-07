"""P155：跨作者稳健性——把人类参照从「何夕」换成「王晋康」，主结论还成立吗？

背景：主结论「禁比喻使 LLM 判官识别机器文本准确率 +0.093（CI [+0.050,+0.137]）」的人类参照
**全部来自何夕一人**（`plans/453`/`454` 局限 1）。若结论只在何夕文本上成立，它的外部效度就是零。

设计：完全复用 P153 的五窗设计（6 对 × 20 篇 × 2 条件 × 2 顺序 × 5 窗 = 2400 次判官调用），
**唯一改动：人类窗来自王晋康**（同体裁、不同作者、不同时代风格）。

预注册判据：
  X1：Δ（nosim − lean6）与何夕版（+0.093）**同号且 ≥ +0.05**；
  X2：6/6 或 ≥5/6 同号；
  X3：CI 不含 0。
三项全过 ⇒ 结论可推广到"至少两位作者"；X1 不过 ⇒ 降级为"作者专属"。
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
import program_r53 as P  # noqa: E402

POOL = ROOT / "results" / "pool_n19"
PAIRS = [("A", "p140_L6c", "p128_C"), ("B", "p140_L6a", "p138_Cn"),
         ("C", "p140_L6b", "p139_Cn"), ("D", "p141_L6d", "p141_Nd"),
         ("E", "p142_L6e", "p142_Ne"), ("F", "p142_L6f", "p142_Nf")]
OUT = ROOT / "results" / "qq_p155_xauthor.json"
NITEM = 20
NCAP = 5
MODEL = sys.argv[1] if len(sys.argv) > 1 else "deepseek-flash"
LIMIT = int(sys.argv[2]) if len(sys.argv) > 2 else 10**9
AUTHOR = sys.argv[3] if len(sys.argv) > 3 else "王晋康"
INSTR = "哪一段更像真人作家写的？只回答 甲 或 乙，不要解释。"
BAD = ("目录", "访谈", "请谈谈", "创作谈", "后记", "前言", "作品集", "自序", "答问", "问：", "简介")


def read(p: Path) -> str:
    for enc in ("utf-8", "utf-8-sig", "gb18030", "utf-16"):
        try:
            return p.read_text(encoding=enc)
        except Exception:  # noqa: BLE001
            continue
    return ""


def is_fiction(t: str) -> bool:
    return not any(b in t[:400] for b in BAD) and len(t) >= 400 and ("“" in t or t.count("他") >= 5)


def human_pool(n: int, author: str):
    import qq_arrangement_axes as Q
    d = ROOT / "作品" / author
    files = sorted(d.rglob("*.txt"))
    print("作者「%s」：%d 个文件" % (author, len(files)))
    raw = Q.chroma(files, want=max(600, n * 6))
    keep = [x for x in raw if is_fiction(x)]
    print("  干净窗 %d / %d" % (len(keep), len(raw)))
    return keep[:n]


def ask_pair(a: str, b: str) -> str:
    prompt = "【甲】\n%s\n\n【乙】\n%s\n\n%s" % (a.strip(), b.strip(), INSTR)
    raw = P.ask(prompt, model=MODEL, cap=16, effort="none")
    t = (raw or "").strip()
    for ch in "甲乙":
        if ch in t[:6]:
            return ch
    return "?"


def main() -> int:
    need = NITEM * NCAP
    hums = human_pool(need, AUTHOR)
    if len(hums) < need:
        print("!! 人类窗不足：%d < %d" % (len(hums), need))
        return 1
    state = json.loads(OUT.read_text(encoding="utf-8")) if OUT.exists() else {
        "records": {}, "meta": {"model": MODEL, "n_item": NITEM, "n_win": NCAP, "author": AUTHOR}}
    rec = state["records"]
    added = 0
    for name, lt, nt in PAIRS:
        for cond, tag in (("lean6", lt), ("nosim", nt)):
            fs = sorted((POOL / tag).glob("s1c*.md"))[:NITEM]
            if len(fs) < NITEM:
                print("!! %s 不足 %d 篇" % (tag, NITEM))
                continue
            for i, p in enumerate(fs):
                mach = read(p)
                if not mach:
                    continue
                for v in range(NCAP):
                    h = hums[i * NCAP + v]
                    for order in ("MH", "HM"):
                        k = "%s|%s|%02d|%d|%s" % (name, cond, i, v, order)
                        if k in rec:
                            continue
                        if added >= LIMIT:
                            OUT.write_text(json.dumps(state, ensure_ascii=False, indent=1), encoding="utf-8")
                            print("达到上限，本次新增 %d（总 %d）" % (added, len(rec)))
                            return 0
                        a, b = (mach, h) if order == "MH" else (h, mach)
                        try:
                            val = ask_pair(a, b)
                        except Exception as e:  # noqa: BLE001
                            print("!! 调用失败：%r" % (e,))
                            OUT.write_text(json.dumps(state, ensure_ascii=False, indent=1), encoding="utf-8")
                            return 0
                        if val == "?":
                            continue
                        human_side = "甲" if order == "HM" else "乙"
                        rec[k] = {"pick": val, "correct": int(val == human_side), "pair": name,
                                  "cond": cond, "item": i, "win": v, "order": order,
                                  "model": MODEL, "author": AUTHOR}
                        added += 1
                        if added % 50 == 0:
                            OUT.write_text(json.dumps(state, ensure_ascii=False, indent=1), encoding="utf-8")
                            print("  已落 %d 条（总 %d）" % (added, len(rec)))
    OUT.write_text(json.dumps(state, ensure_ascii=False, indent=1), encoding="utf-8")
    print("本次新增 %d，总计 %d / %d" % (added, len(rec), 6 * NITEM * 2 * 2 * NCAP))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
