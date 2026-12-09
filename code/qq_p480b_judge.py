"""P167：plans/480b 等强度对照臂的判定批（**2400 次**，判官 deepseek-flash）。

设计：6 族 × 20 篇 × 2 条件（`c_lo` vs `c_hi`）× 2 顺序 × 5 人类窗 = 2400 次，
题面与主批逐字相同（`plans/453`），对手段仍是真人片段；两档文本由
`code/qq_p480b_edit.py` 从同一基座（P161 `simback`）保留 k / k+1 个计数标记得到。

读法（plans/480b §三）：若 C 是机器信号，`c_lo` 更易被识破 ⇒ acc(c_lo) > acc(c_hi)，
Δ = acc(c_hi) − acc(c_lo) **< 0**。

⚠️ 前置：`code/qq_p480b_v1.py` 已跑（V1 七轴门控），读数见 `results/qq_p480b_v1.json`。

用法：
    python -X utf8 code/qq_p480b_judge.py gen      # 判定（断点续跑）
    python -X utf8 code/qq_p480b_judge.py report   # 出报告与判定
输出：results/qq_p167_p480b.json

判据锁在 `plans/476`（启动前）。本文件只执行。

设计：与 P161 判官**逐字同构**，只把每对条目数从 20 减到 5：
    6 对 × 5 条目 × 2 条件 × 2 顺序 × 5 人类窗 = 600 次

对照臂 `simback`（P161 的输入，有比喻）→ 处理臂 `simoff`（P161 的产物，无比喻）。
人类窗取法与 P161 完全一致（同函数、同顺序），故同一批窗。

用法：
    python -X utf8 code/qq_p480b_judge.py gen
    python -X utf8 code/qq_p480b_judge.py report
输出：
    results/qq_p167_p480b.json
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
import qq_paired_boot as PB  # noqa: E402
from qq_recompute_all import twoway  # noqa: E402

PAIRS = ["A", "B", "C", "D", "E", "F"]
NITEM = 20         # 全量：每族 20 篇
NCAP = 5           # 每篇 5 个人类窗（与 P161 一致）
INSTR = "哪一段更像真人作家写的？只回答 甲 或 乙，不要解释。"

SRC = ROOT / "results" / "qq_p161_simoff_texts.json"      # 含 simback(base→new) 与新文本
GEN = ROOT / "results" / "qq_p480b_texts.json"
DS_ACC = 0.0350    # deepseek 在 P161 正式批上的 Δ（plans/473）

MODEL = "deepseek-flash"
CONDS = ("c_lo", "c_hi")     # 处理臂 = c_hi（C 更高）；对照臂 = c_lo
STAGE = sys.argv[1] if len(sys.argv) > 1 else "gen"
TAG = "p480b"
OUT = ROOT / "results" / "qq_p167_p480b.json"
BAD = ("目录", "访谈", "请谈谈", "创作谈", "后记", "前言", "作品集", "自序", "答问", "问：")


def is_fiction(t: str) -> bool:
    return not any(b in t[:400] for b in BAD) and len(t) >= 400 and ("“" in t or t.count("他") >= 5)


def human_pool(n: int):
    """与 P161 逐字相同的取窗函数。"""
    import qq_arrangement_axes as Q
    d = ROOT / "作品" / "何夕科幻小说合集（TXT）"
    raw = Q.chroma(sorted(d.glob("*.txt")), want=max(240, n * 8))
    return [x for x in raw if is_fiction(x)][:n]


def stage_gen() -> int:
    need = NITEM * NCAP
    hums = human_pool(need)
    if len(hums) < need:
        print("!! 人类窗不足：%d < %d" % (len(hums), need))
        return 1
    tx = json.loads(GEN.read_text(encoding="utf-8"))["texts"]
    state = json.loads(OUT.read_text(encoding="utf-8")) if OUT.exists() else {
        "records": {}, "meta": {"model": MODEL, "design": "plans/480b: c_hi vs c_lo, 20 items/pair",
                                "n_item": NITEM, "n_cap": NCAP, "pre_reg": "plans/480b", "model_family": "deepseek"}}
    rec = state["records"]
    added = 0
    for name in PAIRS:
        for cond in CONDS:
            for i in range(NITEM):
                k = "%s|%02d" % (name, i)
                t = tx.get(k)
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
                            print("!! 调用失败 %r" % (e,))
                            OUT.write_text(json.dumps(state, ensure_ascii=False, indent=1), encoding="utf-8")
                            return 0
                        txt = (raw or "").strip()
                        pick = next((c for c in "甲乙" if c in txt[:6]), "?")
                        rec[key] = {"pick": pick, "raw_head": txt[:24], "cond": cond,
                                    "pair": name, "item": i, "win": v, "order": order,
                                    "correct": (pick == ("乙" if order == "MH" else "甲")) if pick != "?" else None}
                        added += 1
                        if added % 50 == 0:
                            OUT.write_text(json.dumps(state, ensure_ascii=False, indent=1), encoding="utf-8")
                            print("  已判 %d（总 %d，目标 %d）" % (added, len(rec), len(PAIRS) * NITEM * 2 * 2 * NCAP))
    OUT.write_text(json.dumps(state, ensure_ascii=False, indent=1), encoding="utf-8")
    print("完成：本次 %d，总 %d / %d" % (added, len(rec), len(PAIRS) * NITEM * 2 * 2 * NCAP))
    return 0


def stage_report() -> int:
    d = json.loads(OUT.read_text(encoding="utf-8"))
    rec = {k: v for k, v in d["records"].items() if v.get("correct") is not None}
    n_all = len(d["records"])
    print("=== P167 （480b 等强度臂）：%s，n=%d（有效 %d）===" % (MODEL, n_all, len(rec)))
    if not rec:
        print("!! 无有效判定")
        return 1
    fmt = len(rec) / max(1, n_all)
    print("答案格式服从率 %.1f%%（首次回答落在甲/乙的比例）" % (100 * fmt))

    # 位置偏置诊断（必须先看）：历史教训 plans/362——2AFC 判官曾出现 81% 的「乙」偏好，
    # 此时 Δ 反映的是位置偏好而非文本差异。
    picks = [r["pick"] for r in rec.values()]
    p_b = picks.count("乙") / max(1, len(picks))
    print("  选择分布：甲 %.1f%% / 乙 %.1f%%（理想 50/50）" % (100 * (1 - p_b), 100 * p_b))
    for o in ("MH", "HM"):
        v = [r["pick"] for r in rec.values() if r["order"] == o]
        if v:
            print("    %s：乙 %.1f%%（n=%d）" % (o, 100 * v.count("乙") / len(v), len(v)))
    bias = abs(p_b - 0.5)
    if bias > 0.25:
        print("  ⚠️ 严重位置偏置（|P(乙)−0.5| = %.2f > 0.25）⇒ Δ 不可解释为文本差异" % bias)
    elif bias > 0.15:
        print("  ⚠️ 中等位置偏置（%.2f）⇒ Δ 需与偏置一起读" % bias)
    else:
        print("  ✅ 位置偏置可接受（%.2f）" % bias)

    def acc(cond):
        v = [r["correct"] for r in rec.values() if r["cond"] == cond]
        return float(np.mean(v)), len(v)

    a_o, n_o = acc("c_hi")
    a_b, n_b = acc("c_lo")
    have = {(r["pair"], r["cond"]) for r in rec.values()}
    missing = [(p, c) for p in PAIRS for c in CONDS if (p, c) not in have]
    if missing:
        print("  未跑完：缺 %d 个 (对,条件) 组合，先只报当前读数，不跑 CI" % len(missing))
        print("  当前：simback %.4f (n=%d)  simoff %.4f (n=%d)  Δ %+.4f"
              % (a_b, n_b, a_o, n_o, a_o - a_b))
        print("  缺：%s" % missing[:6])
        return 0
    r = PB.paired_ci(rec, "c_hi", "c_lo", pairs=PAIRS, n_boot=8000, seed=0)
    t = twoway(rec, "c_hi", "c_lo")
    print("  c_lo %.4f (n=%d)  c_hi %.4f (n=%d)" % (a_b, n_b, a_o, n_o))
    print("  Δ = %+.4f  |  篇聚类 CI [%+.4f,%+.4f] (半宽 %.4f)  |  双向 CI [%+.4f,%+.4f] (半宽 %.4f)"
          % (r["delta"], r["ci"][0], r["ci"][1], r["half_width"], t["ci"][0], t["ci"][1], t["half_width"]))
    print("  同向对 %d/%d" % (r["n_pos"], r["n_pos"] + r["n_neg"]))
    print("  读法：Δ<0 ⇒ C 越低越易被识破（plans/480b §三）")

    print("\n  逐对：")
    for p in PAIRS:
        v = [x["correct"] for x in rec.values() if x["pair"] == p and x["cond"] == "c_hi"]
        w = [x["correct"] for x in rec.values() if x["pair"] == p and x["cond"] == "c_lo"]
        if v and w:
            print("    %s  c_lo %.3f  c_hi %.3f  Δ %+.3f" % (p, np.mean(w), np.mean(v), np.mean(v) - np.mean(w)))

    print("\n  顺序：")
    for o in ("MH", "HM"):
        v = [x["correct"] for x in rec.values() if x["order"] == o and x["cond"] == "c_hi"]
        w = [x["correct"] for x in rec.values() if x["order"] == o and x["cond"] == "c_lo"]
        if v and w:
            print("    %s  Δ %+.4f" % (o, np.mean(v) - np.mean(w)))

    d_ = r["delta"]
    excl = (r["ci"][0] > 0 or r["ci"][1] < 0)
    excl2 = (t["ci"][0] > 0 or t["ci"][1] < 0)
    fam = [np.mean([x["correct"] for x in rec.values() if x["pair"] == p and x["cond"] == "c_hi"])
           - np.mean([x["correct"] for x in rec.values() if x["pair"] == p and x["cond"] == "c_lo"])
           for p in PAIRS]
    n_same = sum(1 for x in fam if x < 0)
    hw = max(r["half_width"], t["half_width"])
    if hw > 0.05:
        verdict = "精度不足（半宽 %.4f > 0.05）⇒ H1/H2/H4 一律不判定，只报读数（plans/466 纪律）" % hw
    elif d_ <= -0.05 and excl and excl2 and n_same >= 5:
        verdict = "H1 剂量—反应成立：C 的独立贡献可写（C 越低越像机器）"
    elif -0.05 < d_ <= -0.02 and excl and excl2 and n_same >= 4:
        verdict = "H2 弱同向：只写『同向但小』，不写成独立贡献已确立"
    elif d_ >= 0.02 and excl and excl2:
        verdict = "H4 反号：与主效应冲突，先查操纵检验与漂移，查不出按失败登记"
    else:
        verdict = "H3 未检出：只能说『在 ΔC≈1.27/千字 等强度操纵下未检出』，不得说 C 无作用"
    print("  族同号（Δ<0）%d/%d" % (n_same, len(PAIRS)))

    out = {"meta": d["meta"], "n_all": n_all, "n_valid": len(rec), "format_rate": round(fmt, 4),
           "acc": {"simback": round(a_b, 4), "simoff": round(a_o, 4)},
           "delta": r["delta"], "ci_item": r["ci"], "ci_twoway": t["ci"],
           "hw_item": r["half_width"], "hw_twoway": t["half_width"],
           "n_pos": r["n_pos"], "n_neg": r["n_neg"], "per_pair": r["per_pair"],
           "cond_treat": "c_hi", "cond_ctrl": "c_lo", "n_families_same_sign": n_same,
           "v1_ref": "results/qq_p480b_v1.json", "verdict": verdict}
    p2 = ROOT / "results" / "qq_p167_p480b_summary.json"
    p2.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print("\n⇒ 判定：%s" % verdict)
    print("已写 %s" % p2)
    return 0


if __name__ == "__main__":
    raise SystemExit(stage_gen() if STAGE == "gen" else stage_report())
