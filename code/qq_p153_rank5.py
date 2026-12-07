"""P153：降低判官仪器的可判门槛——「五窗重判」。

P152 实测：判官 2AFC 在「每条件 20 次判定」下，单对差 SD = 0.027、可判门槛 ≈ 0.055。
降门槛的唯一有效办法是**增加独立判定单元**（SD ∝ 1/√n）。

但同一提示+温度 0 重复调用是**幂等**的（结果相同），所以不能用「重跑」加样本。
本设计改为：**每篇机器文本配 5 个不同的人类窗**（同一条件、同一机器文本，换对话伙伴），
每个配对双顺序判定 ⇒ 单元数 ×5，`SD` 降到约 0.027/√5 ≈ 0.012，门槛 ≈ 0.024。

规模：6 对 × 20 篇 × 2 条件 × 2 顺序 × 5 窗 = **2400 次判官调用**。
判据（预注册）：|Δ| ≥ 0.024 且 6/6 或 ≥5/6 同号，并给 CI。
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
BATCH = int(sys.argv[3]) if len(sys.argv) > 3 else 1
OUT = ROOT / "results" / ("qq_p153_rank5.json" if BATCH == 1 else "qq_p154_items20.json")
NITEM = 20
NCAP = 5
MODEL = sys.argv[1] if len(sys.argv) > 1 else "deepseek-flash"
LIMIT = int(sys.argv[2]) if len(sys.argv) > 2 else 10**9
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
    raw = Q.chroma(sorted(d.glob("*.txt")), want=max(600, n * 6))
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
    WIN0 = 0 if BATCH == 1 else NITEM * NCAP
    ITEM0 = 0 if BATCH == 1 else NITEM
    need = WIN0 + NITEM * NCAP
    hums = human_pool(need)
    print("人类窗 %d 个（需要 %d，用 [%d:%d]）" % (len(hums), need, WIN0, need))
    if len(hums) < need:
        print("!! 人类窗不足")
        return 1
    state = json.loads(OUT.read_text(encoding="utf-8")) if OUT.exists() else {
        "records": {}, "meta": {"model": MODEL, "n_item": NITEM, "n_win": NCAP}}
    rec = state["records"]
    added = 0
    for name, lt, nt in PAIRS:
        for cond, tag in (("lean6", lt), ("nosim", nt)):
            fs = sorted((POOL / tag).glob("s1c*.md"))[ITEM0:ITEM0 + NITEM]
            if len(fs) < NITEM:
                print("!! %s 不足 %d 篇" % (tag, NITEM))
                continue
            for i, p in enumerate(fs):
                mach = read(p)
                if not mach:
                    continue
                for v in range(NCAP):
                    h = hums[WIN0 + i * NCAP + v]
                    for order in ("MH", "HM"):
                        k = "%s|%s|%02d|%d|%s" % (name, cond, i + ITEM0, v, order)
                        if k in rec:
                            continue
                        if added >= LIMIT:
                            OUT.write_text(json.dumps(state, ensure_ascii=False, indent=1), encoding="utf-8")
                            print("达到上限，已存 %d（总 %d）" % (added, len(rec)))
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
                                  "cond": cond, "item": i + ITEM0, "win": v, "order": order, "model": MODEL}
                        added += 1
                        if added % 50 == 0:
                            OUT.write_text(json.dumps(state, ensure_ascii=False, indent=1), encoding="utf-8")
                            print("  已落 %d 条（总 %d）" % (added, len(rec)))
    OUT.write_text(json.dumps(state, ensure_ascii=False, indent=1), encoding="utf-8")
    print("本次新增 %d，总计 %d / %d" % (added, len(rec), 6 * NITEM * 2 * 2 * NCAP))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
