# -*- coding: utf-8 -*-
"""`plans/996` **判官的噪声底**：它在「人 vs 人」上能不能分出东西？

整条线用的题面是「哪一段更像真人作家写的」，而两个选项里一个是 AI、一个是真人。
但**从没有人测过这个判官在"两边都是真人"时能分到什么程度**。如果它在两位真人作者之间也只能瞎猜，
那它给 AI 的 0.48 就毫无信息量；反过来，如果它能轻松把两位真人作者分开（比如 0.85），
却分不开 AI 与真人（0.48），那就是一个**正面的可引用结论**：AI 稿在"人类度"上已与真人不可分。

三个条件（全部真人稿，来自 `results/pool_n19/a_human_pub_3a`，按 `plans/986` 的分段：

- `X` 跨作者：王晋康（`s1c001–100`）vs 何夕（`s1c101–200`），问「哪一段更像**何夕**的作品？」⇒ 正确答案是固定的
- `S` 同作者：何夕 vs 何夕（不同篇），同一问法 ⇒ 正确答案人为指定，**期望准确率 0.5（下限对照）**
- `K` 跨作者反向：同一对候选，问「哪一段更像**王晋康**的作品？」⇒ 与 `X` 相反

每次调用都是一次 2AFC。准确率 = 判官选中"被指定的那一位"的比例。

    python -X utf8 code/qq_judge_floor.py gen     # 生成并执行（断点续跑）
    python -X utf8 code/qq_judge_floor.py report
输出 `results/qq_judge_floor.json`。**约 600 次调用**（3 条件 × 100 对 × 2 顺序）。
"""
from __future__ import annotations

import glob
import json
import os
import random
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
import program_r53 as P        # noqa: E402

POOL = ROOT / "results" / "pool_n19" / "a_human_pub_3a"
OUT = ROOT / "results" / "qq_judge_floor.json"
MODEL = "deepseek-flash"
NPAIR = 100
CONDS = ("X_hex", "S_hex", "K_wang")     # 何夕为目标 / 同作者对照 / 王晋康为目标
STAGE = sys.argv[1] if len(sys.argv) > 1 else "gen"
SEED = 20261211


def load(tag, lo, hi):
    out = []
    for i in range(lo, hi + 1):
        for p in sorted(glob.glob(str(POOL / ("s1c%03d.md" % i)))):
            t = open(p, encoding="utf-8-sig").read().strip()
            if len(t) >= 500:
                out.append(t)
    return out


def instr(lang: str) -> str:
    return "哪一段更像%s的作品？只回答 甲 或 乙，不要解释。" % lang


def build():
    wang = load("wang", 1, 100)
    hex_ = load("hex", 101, 200)
    rnd = random.Random(SEED)
    pairs = []
    for i in range(NPAIR):
        a = hex_[i % len(hex_)]
        b = wang[i % len(wang)]
        pairs.append({"X_hex": (a, b, "甲"), "K_wang": (a, b, "乙")})
        c = hex_[(i + 37) % len(hex_)]
        pairs.append({"S_hex": (a, c, "甲")})
    return pairs


def stage_gen() -> int:
    pairs = build()
    state = json.loads(OUT.read_text(encoding="utf-8")) if OUT.exists() else {
        "records": {}, "meta": {"model": MODEL, "design": "plans/996 噪声底", "npair": NPAIR,
                                "pre_reg": "plans/996"}}
    rec = state["records"]
    total = len(pairs) * 2 * len(CONDS)
    added = fails = 0
    for pi, pr in enumerate(pairs):
        for cond in CONDS:
            if cond not in pr:
                continue
            tgt_txt, oth_txt, tgt_slot = pr[cond]
            lang = "何夕" if cond != "K_wang" else "王晋康"
            for order in ("T1", "T2"):     # T1 = 目标在甲；T2 = 目标在乙
                key = "%03d|%s|%s" % (pi, cond, order)
                if key in rec:
                    continue
                if order == "T1":
                    a, b, want = tgt_txt, oth_txt, "甲"
                else:
                    a, b, want = oth_txt, tgt_txt, "乙"
                prompt = "【甲】\n%s\n\n【乙】\n%s\n\n%s" % (a.strip(), b.strip(), instr(lang))
                try:
                    raw = P.ask(prompt, model=MODEL, cap=16, effort="none")
                except Exception as e:  # noqa: BLE001
                    fails += 1
                    print("!! 失败（%d）%r" % (fails, e))
                    if fails >= 20:
                        OUT.write_text(json.dumps(state, ensure_ascii=False, indent=1), encoding="utf-8")
                        return 0
                    continue
                txt = (raw or "").strip()
                pick = next((c for c in "甲乙" if c in txt[:6]), "?")
                rec[key] = {"pick": pick, "raw_head": txt[:24], "want": want, "cond": cond, "pair": pi, "order": order,
                            "correct": (pick == want) if pick != "?" else None}
                added += 1
                if added % 50 == 0:
                    OUT.write_text(json.dumps(state, ensure_ascii=False, indent=1), encoding="utf-8")
                    print("  已判 %d（总 %d / %d）" % (added, len(rec), total))
    OUT.write_text(json.dumps(state, ensure_ascii=False, indent=1), encoding="utf-8")
    print("完成：本次 %d / 总 %d（目标 %d）" % (added, len(rec), total))
    return 0


def stage_report() -> int:
    d = json.loads(OUT.read_text(encoding="utf-8"))
    rec = {k: v for k, v in d["records"].items() if v.get("correct") is not None}
    print("=== 判官噪声底（plans/996）：%s，有效 %d 次 ===" % (MODEL, len(rec)))
    if not rec:
        return 1
    picks = [r["pick"] for r in rec.values()]
    print("位置分布：甲 %.1f%% / 乙 %.1f%%" % (100 * picks.count("甲") / len(picks), 100 * picks.count("乙") / len(picks)))
    print()
    for cond, name in (("X_hex", "跨作者（问：更像何夕）"), ("K_wang", "跨作者（问：更像王晋康）"),
                       ("S_hex", "同作者对照（何夕 vs 何夕）")):
        v = [r["correct"] for r in rec.values() if r["cond"] == cond]
        if not v:
            continue
        a = float(np.mean(v))
        n = len(v)
        se = (0.25 / n) ** 0.5
        # 篇聚类 bootstrap
        by = {}
        for r in rec.values():
            if r["cond"] == cond:
                by.setdefault(r["pair"], []).append(r["correct"])
        rng = np.random.default_rng(0)
        ks = list(by)
        boot = []
        for _ in range(8000):
            sel = [ks[i] for i in rng.integers(0, len(ks), len(ks))]
            boot.append(np.mean([np.mean(by[k]) for k in sel]))
        lo, hi = np.percentile(boot, [2.5, 97.5])
        print("%-26s acc %.4f（n=%d，篇聚类 CI [%.4f,%.4f]）" % (name, a, n, lo, hi))
    print("\n读法：`S_hex` 是**下限对照**（同作者、不同篇，本质无信号）⇒ 应 ≈0.50；")
    print("      若 `X_hex`／`K_wang` 明显 > 0.5 ⇒ 判官**确实能读作者的文风**，那么它对 AI 的 0.48 才有意义。")
    return 0


def main() -> int:
    return stage_gen() if STAGE == "gen" else stage_report()


if __name__ == "__main__":
    raise SystemExit(main())
