"""P158：用已验证的「准准确率对窗」设计，检验只抬 C 的效果（lean6 vs +sim 同批判定）。

为什么需要本批（`plans/458`）：P157 的 2AFC（同一篇 lean6 vs +sim 互判）被**位置偏差**毁掉——
两段都是机器文本、内容信号弱，判官 93% 选甲（NS 顺序 100%，SN 顺序 86%），
240 条判定由位置主导，无法作内容效应的估计。**该设计作废。**

改用 P153/P155 已验证的设计：把两个版本各自与**人类窗**做 2AFC，在**同一批**里同时判两臂
（避免跨批漂移，`plans/453`），比较绝对准确率。

  cond=lean6：pool 原文（重新判，**不复用旧记录**，因跨批绝对值不可比）
  cond=sim  ：P157 改写后的加比喻版本

判据说（预注册）：
  Z1 干预特异性（P157 已测）：C +1.92 SD，其余六轴 ≤0.07 SD ⇒ 干净。
  Z2 Δ = acc(sim) − acc(lean6) 应 **≤ −0.05**（加比喻 ⇒ 更像人 ⇒ 更难被认出），
     95%CI 不含 0，且 6/6 或 ≥5/6 同向。
  Z3 若 Δ 落在 [−0.05, 0]，只能说"方向对但效应小于阈值"。
  Z4 若 Δ ≥ 0，则"加比喻使更易被认出"——与 P153 的 nosim 结果相反，需重新审视机制叙述。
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
import qq_arrangement_axes as Q  # noqa: E402

POOL = ROOT / "results" / "pool_n19"
PAIRS = [("A", "p140_L6c"), ("B", "p140_L6a"), ("C", "p140_L6b"),
         ("D", "p141_L6d"), ("E", "p142_L6e"), ("F", "p142_L6f")]
NITEM, NCAP = 20, 5
MODEL = sys.argv[1] if len(sys.argv) > 1 else "deepseek-flash"
LIMIT = int(sys.argv[2]) if len(sys.argv) > 2 else 10**9
OUT = ROOT / "results" / "qq_p158_abs.json"
SIMT = ROOT / "results" / "qq_p157_addsim_texts.json"
INSTR = "哪一段更像真人作家写的？只回答 甲 或 乙，不要解释。"
BAD = ("目录", "访谈", "请谈谈", "创作谈", "后记", "前言", "作品集", "自序", "答问", "问：", "简介")


def read(p: Path) -> str:
    for enc in ("utf-8", "utf-8-sig", "gb18030", "utf-16"):
        try:
            return p.read_text(encoding=enc)
        except Exception:  # noqa: BLE001
            continue
    return ""


def human_pool(n: int):
    files = sorted((ROOT / "作品" / "何夕科幻小说合集（TXT）").rglob("*.txt"))
    raw = Q.chroma(files, want=max(600, n * 6))
    keep = [x for x in raw if not any(b in x[:400] for b in BAD) and len(x) >= 400]
    print("何夕：%d 文件 → %d 窗，干净 %d" % (len(files), len(raw), len(keep)))
    return keep[:n]


def main() -> int:
    need = NITEM * NCAP
    hums = human_pool(need)
    if len(hums) < need:
        print("!! 人类窗不足 %d < %d" % (len(hums), need))
        return 1
    sims = json.loads(SIMT.read_text(encoding="utf-8"))["texts"]
    state = json.loads(OUT.read_text(encoding="utf-8")) if OUT.exists() else {
        "records": {}, "meta": {"model": MODEL, "n_item": NITEM, "n_win": NCAP, "design": "lean6 vs +sim (absolute)"}}
    rec = state["records"]
    added = 0
    for name, tag in PAIRS:
        for cond in ("lean6", "sim"):
            for i, p in enumerate(sorted((POOL / tag).glob("s1c*.md"))[:NITEM]):
                if cond == "lean6":
                    mach = read(p)
                else:
                    key = "%s|%02d" % (name, i)
                    if key not in sims:
                        continue
                    mach = sims[key]["new"]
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
                        prompt = "【甲】\n%s\n\n【乙】\n%s\n\n%s" % (a.strip(), b.strip(), INSTR)
                        try:
                            raw = P.ask(prompt, model=MODEL, cap=16, effort="none")
                        except Exception as e:  # noqa: BLE001
                            print("!! 调用失败 %r" % (e,))
                            OUT.write_text(json.dumps(state, ensure_ascii=False, indent=1), encoding="utf-8")
                            return 0
                        t = (raw or "").strip()
                        pick = next((c for c in "甲乙" if c in t[:6]), "?")
                        if pick == "?":
                            continue
                        human_side = "甲" if order == "HM" else "乙"
                        rec[k] = {"pick": pick, "correct": int(pick == human_side), "pair": name,
                                  "cond": cond, "item": i, "win": v, "order": order, "model": MODEL}
                        added += 1
                        if added % 50 == 0:
                            OUT.write_text(json.dumps(state, ensure_ascii=False, indent=1), encoding="utf-8")
                            print("  已落 %d（总 %d）" % (added, len(rec)))
    OUT.write_text(json.dumps(state, ensure_ascii=False, indent=1), encoding="utf-8")
    print("本次新增 %d，总计 %d / %d" % (added, len(rec), 2 * 6 * NITEM * 2 * NCAP))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
