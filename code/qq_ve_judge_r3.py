# -*- coding: utf-8 -*-
"""`plans/990` M1b 判定批：**同文对照**——原稿 vs 补主语改写稿，各与人类窗 2AFC（2 400 次）。

设计（与 `code/qq_p480b_judge.py` 逐字同构，只换条件名与材料）：
  6 臂 × 20 篇 × 2 条件（`orig` / `ve`）× 2 顺序 × 5 人类窗 = 2 400 次
  条件差异只有改写本身：`Bc` 5.15 → 3.32（Δ −1.83）
  `correct` = 判官选对了人类那段（= 识破机器）；`Δ = acc(ve) − acc(orig) < 0` ⇒ 改写让人更难识破

预注册：`plans/990`（判据逐字，先于执行）。本文件只执行。

用法：
    python -X utf8 code/qq_ve_judge.py gen      # 判定（断点续跑）
    python -X utf8 code/qq_ve_judge.py report   # 报告与判定
输出：results/qq_ve_judge.json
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


TEXTS = ROOT / "results" / (sys.argv[2] if len(sys.argv) > 2 else "qq_ve_judge_texts.json")
OUT = ROOT / "results" / (sys.argv[3] if len(sys.argv) > 3 else "qq_ve_judge.json")
MODEL = "deepseek-flash"
CONDS = ("orig", "r3")
NCAP = 5
INSTR = "哪一段更像真人作家写的？只回答 甲 或 乙，不要解释。"
BAD = ("目录", "访谈", "请谈谈", "创作谈", "后记", "前言", "作品集", "自序", "答问", "问：")
STAGE = sys.argv[1] if len(sys.argv) > 1 else "gen"


def twoway(rec: dict, treat: str, ctrl: str, pairs, n_boot: int = 8000, seed: int = 0) -> dict:
    """双向聚类（臂 × 篇）bootstrap——自带实现，不依赖 `qq_recompute_all.PAIRS`。"""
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


def is_fiction(t: str) -> bool:
    return not any(b in t[:400] for b in BAD) and len(t) >= 400 and ("“" in t or t.count("他") >= 5)


def human_pool(n: int):
    """与 P161 / 480b 逐字相同的取窗函数。"""
    import qq_arrangement_axes as Q
    d = ROOT / "作品" / "何夕科幻小说合集（TXT）"
    raw = Q.chroma(sorted(d.glob("*.txt")), want=max(240, n * 8))
    return [x for x in raw if is_fiction(x)][:n]


def load_texts():
    d = json.loads(TEXTS.read_text(encoding="utf-8"))
    pairs = [k for k in d["arm_stats"]]
    return d, pairs


def stage_gen() -> int:
    d, pairs = load_texts()
    nitem = d["nitem"]
    tx = d["texts"]
    need = nitem * NCAP
    hums = human_pool(need)
    if len(hums) < need:
        print("!! 人类窗不足：%d < %d" % (len(hums), need))
        return 1
    state = json.loads(OUT.read_text(encoding="utf-8")) if OUT.exists() else {
        "records": {}, "meta": {"model": MODEL, "design": "plans/990: r3 vs orig, nitem=%d" % nitem,
                                "n_item": nitem, "n_cap": NCAP, "pre_reg": "plans/988",
                                "model_family": "deepseek", "texts": TEXTS.name}}
    rec = state["records"]
    target = len(pairs) * nitem * len(CONDS) * 2 * NCAP
    added, fails = 0, 0
    for name in pairs:
        for cond in CONDS:
            for i in range(nitem):
                key0 = "%s|%02d" % (name, i)
                t = tx.get(key0)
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
                            print("!! 调用失败（%d）%r" % (fails, e))
                            OUT.write_text(json.dumps(state, ensure_ascii=False, indent=1), encoding="utf-8")
                            if fails >= 20:
                                print("!! 失败累计 20 次，停手")
                                return 0
                            continue
                        txt = (raw or "").strip()
                        pick = next((c for c in "甲乙" if c in txt[:6]), "?")
                        rec[key] = {"pick": pick, "raw_head": txt[:24], "cond": cond,
                                    "pair": name, "item": i, "win": v, "order": order,
                                    "correct": (pick == ("乙" if order == "MH" else "甲")) if pick != "?" else None}
                        added += 1
                        if added % 100 == 0:
                            OUT.write_text(json.dumps(state, ensure_ascii=False, indent=1), encoding="utf-8")
                            print("  已判 %d（总 %d / %d）" % (added, len(rec), target))
    OUT.write_text(json.dumps(state, ensure_ascii=False, indent=1), encoding="utf-8")
    print("完成：本次 %d，总 %d / %d" % (added, len(rec), target))
    return 0


def stage_report() -> int:
    d = json.loads(OUT.read_text(encoding="utf-8"))
    rec = {k: v for k, v in d["records"].items() if v.get("correct") is not None}
    _, pairs = load_texts()
    n_all = len(d["records"])
    print("=== M1（988）：%s，n=%d（有效 %d）===" % (MODEL, n_all, len(rec)))
    if not rec:
        print("!! 无有效判定")
        return 1
    print("答案格式服从率 %.1f%%（预注册门槛 ≥80%%）" % (100 * len(rec) / max(1, n_all)))

    picks = [r["pick"] for r in rec.values()]
    p_b = picks.count("乙") / max(1, len(picks))
    print("选择分布：甲 %.1f%% / 乙 %.1f%%（理想 50/50）" % (100 * (1 - p_b), 100 * p_b))
    for o in ("MH", "HM"):
        v = [r["pick"] for r in rec.values() if r["order"] == o]
        if v:
            print("  %s：乙 %.1f%%（n=%d）" % (o, 100 * v.count("乙") / len(v), len(v)))
    bias = abs(p_b - 0.5)
    print("位置偏置 |P(乙)−0.5| = %.2f ⇒ %s" % (bias, "可接受" if bias <= 0.15 else ("中等，需与偏置同读" if bias <= 0.25 else "严重，Δ 不可解释")))

    def acc(cond):
        v = [r["correct"] for r in rec.values() if r["cond"] == cond]
        return float(np.mean(v)) if v else float("nan"), len(v)

    a_o, n_o = acc("orig")
    a_v, n_v = acc("r3")
    have = {(r["pair"], r["cond"]) for r in rec.values()}
    missing = [(p, c) for p in pairs for c in CONDS if (p, c) not in have]
    print("\n识破率：orig %.4f (n=%d) ｜ ve %.4f (n=%d) ｜ Δ = %+.4f" % (a_o, n_o, a_v, n_v, a_v - a_o))
    if missing:
        print("未跑完：缺 %d 个 (臂,条件) 组合 ⇒ 只报当前读数，不跑 CI" % len(missing))
        print("缺：%s" % missing[:6])
        return 0

    r = PB.paired_ci(rec, "r3", "orig", pairs=pairs, n_boot=8000, seed=0)
    t = twoway(rec, "r3", "orig", pairs)
    print("Δ = %+.4f ｜ 篇聚类 CI [%+.4f,%+.4f]（半宽 %.4f）｜ 双向 CI [%+.4f,%+.4f]（半宽 %.4f）"
          % (r["delta"], r["ci"][0], r["ci"][1], r["half_width"], t["ci"][0], t["ci"][1], t["half_width"]))
    print("同向臂 %d/%d" % (r["n_pos"], r["n_pos"] + r["n_neg"]))

    print("\n逐臂：")
    for p in pairs:
        w = [x["correct"] for x in rec.values() if x["pair"] == p and x["cond"] == "orig"]
        v = [x["correct"] for x in rec.values() if x["pair"] == p and x["cond"] == "ve"]
        if w and v:
            print("  %-24s orig %.3f  ve %.3f  Δ %+.3f" % (p, np.mean(w), np.mean(v), np.mean(v) - np.mean(w)))
    print("\n顺序：")
    for o in ("MH", "HM"):
        v = [x["correct"] for x in rec.values() if x["order"] == o and x["cond"] == "ve"]
        w = [x["correct"] for x in rec.values() if x["order"] == o and x["cond"] == "orig"]
        if v and w:
            print("  %s  Δ %+.4f" % (o, np.mean(v) - np.mean(w)))

    excl1 = (r["ci"][0] > 0 or r["ci"][1] < 0)
    excl2 = (t["ci"][0] > 0 or t["ci"][1] < 0)
    dl = r["delta"]
    if dl < 0 and excl1 and excl2:
        v = "**成立**：仪器侧改善被判官认账（改写后更难识破）"
    elif dl < 0 and (excl1 or excl2):
        v = "**边缘**：方向一致但只有一个口径不含 0 ⇒ 只能写「待加 n」，不得写成结论句"
    elif dl > 0 and (excl1 or excl2):
        v = "**反向**：改写在判官侧有害（更好识破）⇒ 须进 `docs/结论引用口径.md` 禁令段"
    else:
        v = "**零效应**：判官看不见 `Bc`（两口径都含 0）⇒ 有价值的负面结论"
    print("\n判定（plans/988 §四）：%s" % v)
    return 0


def main() -> int:
    return stage_gen() if STAGE == "gen" else stage_report()


if __name__ == "__main__":
    raise SystemExit(main())
