# -*- coding: utf-8 -*-
"""`plans/995` 判定批：**三条件同批**——`orig` / `r5`（短句化）/ `flat`（只删空行）。

设计动机（`plans/994`）：
  1. 臂间相关里**小句长**最强（+0.943，小句越长越易识破）⇒ 直接测 R5「在长小句里插一个逗号」；
  2. 人类窗是**单块无空行**（段落数 1.00），AI 稿 8–10 段 ⇒ 这是**未受控的版式线索**，
     `flat` 条件把 AI 稿的空行全部删掉（**一个字不改**），用差值把这个线索量出来。

6 臂 × 20 篇 × 3 条件 × 2 顺序 × 5 人类窗 = **3 600 次**，判官 `deepseek-flash`，activity 路由。
输出 `results/qq_ve_judge_multi.json`（断点续跑）。预注册 `plans/995`。

    python -X utf8 code/qq_ve_judge_multi.py gen [texts.json] [out.json]
    python -X utf8 code/qq_ve_judge_multi.py report
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
import program_r53 as P            # noqa: E402
import qq_paired_boot as PB        # noqa: E402

TEXTS = ROOT / "results" / (sys.argv[2] if len(sys.argv) > 2 else "qq_ve_judge_texts_995.json")
OUT = ROOT / "results" / (sys.argv[3] if len(sys.argv) > 3 else "qq_ve_judge_multi.json")
MODEL = "deepseek-flash"
CONDS = ("orig", "r5", "flat")
NCAP = 5
INSTR = "哪一段更像真人作家写的？只回答 甲 或 乙，不要解释。"
BAD = ("目录", "访谈", "请谈谈", "创作谈", "后记", "前言", "作品集", "自序", "答问", "问：")
STAGE = sys.argv[1] if len(sys.argv) > 1 else "gen"


def twoway(rec: dict, treat: str, ctrl: str, pairs, n_boot: int = 8000, seed: int = 0) -> dict:
    by: dict = {}
    for r in rec.values():
        by.setdefault((r["pair"], r["cond"]), {}).setdefault(r["item"], []).append(r["correct"])
    present = [p for p in pairs if (p, treat) in by and (p, ctrl) in by]
    rng = np.random.default_rng(seed)
    out = []
    for _ in range(n_boot):
        tot = []
        for pi in rng.integers(0, len(present), len(present)):
            p = present[pi]
            gt, gc = by[(p, treat)], by[(p, ctrl)]
            ks = [k for k in gt if k in gc]
            if not ks:
                continue
            sel = [ks[i] for i in rng.integers(0, len(ks), len(ks))]
            tot.append(np.mean([np.mean(gt[k]) for k in sel]) - np.mean([np.mean(gc[k]) for k in sel]))
        if tot:
            out.append(float(np.mean(tot)))
    lo, hi = np.percentile(out, [2.5, 97.5])
    return {"delta": round(float(np.mean(out)), 4), "ci": [round(float(lo), 4), round(float(hi), 4)],
            "half_width": round(float((hi - lo) / 2), 4), "n_pairs_present": len(present)}


def paired_safe(rec: dict, treat: str, ctrl: str, pairs, n_boot: int = 8000, seed: int = 0) -> dict:
    """篇聚类 bootstrap，**对缺失 item 稳健**（每对只用两条件都有的 item）。"""
    by: dict = {}
    for r in rec.values():
        by.setdefault((r["pair"], r["cond"]), {}).setdefault(r["item"], []).append(r["correct"])
    d = {}
    for p in pairs:
        gt, gc = by[(p, treat)], by[(p, ctrl)]
        ks = [k for k in gt if k in gc]
        if not ks:
            continue
        d[p] = float(np.mean([np.mean(gt[k]) for k in ks]) - np.mean([np.mean(gc[k]) for k in ks]))
    ks = list(d)
    rng = np.random.default_rng(seed)
    boot = []
    for _ in range(n_boot):
        sel = [ks[i] for i in rng.integers(0, len(ks), len(ks))]
        boot.append(float(np.mean([d[k] for k in sel])))
    lo, hi = np.percentile(boot, [2.5, 97.5])
    pos = sum(1 for v in d.values() if v > 0)
    neg = sum(1 for v in d.values() if v < 0)
    return {"delta": round(float(np.mean(list(d.values()))), 4),
            "ci": [round(float(lo), 4), round(float(hi), 4)], "n_pos": pos, "n_neg": neg}


def is_fiction(t: str) -> bool:
    return not any(b in t[:400] for b in BAD) and len(t) >= 400 and ("“" in t or t.count("他") >= 5)


def human_pool(n: int):
    import qq_arrangement_axes as Q
    d = ROOT / "作品" / "何夕科幻小说合集（TXT）"
    raw = Q.chroma(sorted(d.glob("*.txt")), want=max(240, n * 8))
    return [x for x in raw if is_fiction(x)][:n]


def load():
    d = json.loads(TEXTS.read_text(encoding="utf-8"))
    return d, list(d["arm_stats"])


def stage_gen() -> int:
    d, pairs = load()
    nitem = d["nitem"]
    tx = d["texts"]
    hums = human_pool(nitem * NCAP)
    if len(hums) < nitem * NCAP:
        print("!! 人类窗不足 %d" % len(hums))
        return 1
    state = json.loads(OUT.read_text(encoding="utf-8")) if OUT.exists() else {
        "records": {}, "meta": {"model": MODEL, "design": "plans/995: orig/r5/flat",
                                "n_item": nitem, "n_cap": NCAP, "pre_reg": "plans/995",
                                "model_family": "deepseek", "texts": TEXTS.name}}
    rec = state["records"]
    target = len(pairs) * nitem * len(CONDS) * 2 * NCAP
    added = fails = 0
    for name in pairs:
        for cond in CONDS:
            for i in range(nitem):
                t = tx.get("%s|%02d" % (name, i))
                if not t:
                    continue
                mach = t[cond]
                for v in range(NCAP):
                    h = hums[i * NCAP + v]
                    for order in ("MH", "HM"):
                        key = "%s|%s|%02d|%d|%s" % (name, cond, i, v, order)
                        if key in rec:
                            continue
                        a, b = (mach, h) if order == "MH" else (h, mach)
                        prompt = "【甲】\n%s\n\n【乙】\n%s\n\n%s" % (a.strip(), b.strip(), INSTR)
                        try:
                            raw = P.ask(prompt, model=MODEL, cap=16, effort="none")
                        except Exception as e:  # noqa: BLE001
                            fails += 1
                            print("!! 失败（%d）%r" % (fails, e))
                            OUT.write_text(json.dumps(state, ensure_ascii=False, indent=1), encoding="utf-8")
                            if fails >= 20:
                                return 0
                            continue
                        txt = (raw or "").strip()
                        pick = next((c for c in "甲乙" if c in txt[:6]), "?")
                        rec[key] = {"pick": pick, "raw_head": txt[:24], "cond": cond, "pair": name,
                                    "item": i, "win": v, "order": order,
                                    "correct": (pick == ("乙" if order == "MH" else "甲")) if pick != "?" else None}
                        added += 1
                        if added % 100 == 0:
                            OUT.write_text(json.dumps(state, ensure_ascii=False, indent=1), encoding="utf-8")
                            print("  已判 %d（总 %d / %d）" % (added, len(rec), target))
    OUT.write_text(json.dumps(state, ensure_ascii=False, indent=1), encoding="utf-8")
    print("完成：本次 %d / 总 %d / %d" % (added, len(rec), target))
    return 0


def stage_report() -> int:
    d = json.loads(OUT.read_text(encoding="utf-8"))
    rec = {k: v for k, v in d["records"].items() if v.get("correct") is not None}
    _, pairs = load()
    n_all = len(d["records"])
    print("=== P995 三条件批：%s，n=%d（有效 %d）===" % (MODEL, n_all, len(rec)))
    print("格式服从率 %.1f%%" % (100 * len(rec) / max(1, n_all)))
    picks = [r["pick"] for r in rec.values()]
    p_b = picks.count("乙") / max(1, len(picks))
    print("选择分布：甲 %.1f%% / 乙 %.1f%%（|偏置|=%.2f）" % (100 * (1 - p_b), 100 * p_b, abs(p_b - 0.5)))

    def acc(c):
        v = [r["correct"] for r in rec.values() if r["cond"] == c]
        return float(np.mean(v)) if v else float("nan"), len(v)

    base, nb = acc("orig")
    print("\n识破率：orig %.4f (n=%d)" % (base, nb))
    have = {(r["pair"], r["cond"]) for r in rec.values()}
    missing = [(p, c) for p in pairs for c in CONDS if (p, c) not in have]
    for c in CONDS[1:]:
        a, n = acc(c)
        print("  %-5s %.4f (n=%d)  Δ vs orig %+.4f" % (c, a, n, a - base))
    if missing:
        print("\n注意：有 %d 个 (臂,条件) 完全没有记录（多为 422 瞬时失败）⇒ CI 只在**齐备的臂**上算" % len(missing))
        print("      齐备的臂：%s" % ", ".join(sorted({p for p in pairs if all((p, c) in have for c in CONDS)})))
    ready = [p for p in pairs if all((p, c) in have for c in CONDS)]
    if not ready:
        print("⇒ 没有一条臂三条件齐备，无法出 CI")
        return 0
    print()
    for c in CONDS[1:]:
        r = paired_safe(rec, c, "orig", ready)
        t = twoway(rec, c, "orig", ready)
        e1 = r["ci"][0] > 0 or r["ci"][1] < 0
        e2 = t["ci"][0] > 0 or t["ci"][1] < 0
        print("%-5s Δ %+.4f ｜ 篇聚类 CI [%+.4f,%+.4f] ｜ 双向 CI [%+.4f,%+.4f] ｜ 同向臂 %d/%d ｜ %s"
              % (c, r["delta"], r["ci"][0], r["ci"][1], t["ci"][0], t["ci"][1],
                 r["n_pos"], r["n_pos"] + r["n_neg"],
                 "两口径都不含 0" if (e1 and e2) else ("一个口径不含 0" if (e1 or e2) else "两口径都含 0")))
    print("\n逐臂：")
    for p in pairs:
        line = "  %-22s" % p
        v0 = [x["correct"] for x in rec.values() if x["pair"] == p and x["cond"] == "orig"]
        line += " orig %.3f" % np.mean(v0)
        for c in CONDS[1:]:
            v = [x["correct"] for x in rec.values() if x["pair"] == p and x["cond"] == c]
            line += "  %s %.3f (%+.3f)" % (c, np.mean(v), np.mean(v) - np.mean(v0))
        print(line)
    return 0


def main() -> int:
    return stage_gen() if STAGE == "gen" else stage_report()


if __name__ == "__main__":
    raise SystemExit(main())
