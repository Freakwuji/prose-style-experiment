"""P151：判官结论的跨模型稳健性——同一批 item 换判官模型重判。

P147 的结论「`nosim` 使机器文本更易被 LLM 判官认出（+0.108）」是 `deepseek-flash` 单模型给出的。
本实验用 **同一批文本、同一批人类窗、同样的双顺序 2AFC**，只换判官模型（默认 `qwen-flash`），
看该效应是否模型专属。

预注册判据：
  R1：Δ（nosim − lean6）与 deepseek 同号且 |Δ| ≥ 0.03；
  R2：给出 95%CI。
若 R1 不过 ⇒ 结论降级为「模型专属，不可外推」。
只需 240 次判官调用（6 对 × 10 篇 × 2 条件 × 2 顺序）。
"""
from __future__ import annotations

import json
import re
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
MODEL = sys.argv[1] if len(sys.argv) > 1 else "qwen-flash"
LIMIT = int(sys.argv[2]) if len(sys.argv) > 2 else 10**9
TAG = re.sub(r"[^a-z0-9]+", "", MODEL.lower())
OUT = ROOT / "results" / ("qq_p151_xmodel_%s.json" % TAG)
NITEM = 10
INSTR = "哪一段更像真人作家写的？只回答 甲 或 乙，不要解释。"
BAD = ("目录", "访谈", "请谈谈", "创作谈", "后记", "前言", "作品集", "自序", "答问", "问：")


def read(p: Path) -> str:
    for enc in ("utf-8", "utf-8-sig", "gb18030", "utf-16"):
        try:
            return p.read_text(encoding=enc)
        except Exception:  # noqa: BLE001
            continue
    return ""


def is_fiction(t: str) -> bool:
    return not any(b in t[:400] for b in BAD) and len(t) >= 400 and ("“" in t or t.count("他") >= 5)


def human_pool(n: int):
    import qq_arrangement_axes as Q
    d = ROOT / "作品" / "何夕科幻小说合集（TXT）"
    raw = Q.chroma(sorted(d.glob("*.txt")), want=max(240, n * 8))
    return [x for x in raw if is_fiction(x)][:n]


def ask_pair(a: str, b: str) -> str:
    prompt = "【甲】\n%s\n\n【乙】\n%s\n\n%s" % (a.strip(), b.strip(), INSTR)
    raw = P.ask(prompt, model=MODEL, cap=16, effort="none")
    t = (raw or "").strip()
    for ch in "甲乙":
        if ch in t[:6]:
            return ch
    return "?"


def main() -> int:
    hums = human_pool(NITEM)
    state = json.loads(OUT.read_text(encoding="utf-8")) if OUT.exists() else {
        "records": {}, "meta": {"model": MODEL, "n_item": NITEM}}
    rec = state["records"]
    added = 0
    for name, lt, nt in PAIRS:
        for cond, tag in (("lean6", lt), ("nosim", nt)):
            fs = sorted((POOL / tag).glob("s1c*.md"))[:NITEM]
            for i, p in enumerate(fs):
                mach = read(p)
                if not mach:
                    continue
                for order in ("MH", "HM"):
                    k = "%s|%s|%02d|%s" % (name, cond, i, order)
                    if k in rec:
                        continue
                    if added >= LIMIT:
                        OUT.write_text(json.dumps(state, ensure_ascii=False, indent=1), encoding="utf-8")
                        print("达到上限，已存 %d（总 %d）" % (added, len(rec)))
                        return 0
                    a, b = (mach, hums[i]) if order == "MH" else (hums[i], mach)
                    try:
                        v = ask_pair(a, b)
                    except Exception as e:  # noqa: BLE001
                        print("!! 调用失败：%r" % (e,))
                        OUT.write_text(json.dumps(state, ensure_ascii=False, indent=1), encoding="utf-8")
                        return 0
                    if v == "?":
                        continue
                    human_side = "甲" if order == "HM" else "乙"
                    rec[k] = {"pick": v, "correct": int(v == human_side), "pair": name,
                              "cond": cond, "item": i, "order": order, "model": MODEL}
                    added += 1
                    if added % 20 == 0:
                        OUT.write_text(json.dumps(state, ensure_ascii=False, indent=1), encoding="utf-8")
                        print("  已落 %d 条" % added)
    OUT.write_text(json.dumps(state, ensure_ascii=False, indent=1), encoding="utf-8")
    print("本次新增 %d，总计 %d" % (added, len(rec)))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
