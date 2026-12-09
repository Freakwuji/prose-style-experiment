"""P166：**glm**（智谱，另一模型族）第二判官试点（600 次）——换家族门控。

与 P165（qwen-flash）同题面、同规模、同判据（`plans/476`，表 5 第 15 条），只换模型族。
glm 是重推理模型：正文前先输出英文思考，cap=16/64/256 实测都没走到答案 ⇒ cap=2048，
并从**尾部**取最后一次出现的 甲/乙。其余（6 对 ×5 条目 ×2 条件 ×2 顺序 ×5 窗）逐字不变。

判据锁在 `plans/476`（启动前）。本文件只执行。

设计：与 P161 判官**逐字同构**，只把每对条目数从 20 减到 5：
    6 对 × 5 条目 × 2 条件 × 2 顺序 × 5 人类窗 = 600 次

对照臂 `simback`（P161 的输入，有比喻）→ 处理臂 `simoff`（P161 的产物，无比喻）。
人类窗取法与 P161 完全一致（同函数、同顺序），故同一批窗。

用法：
    python -X utf8 code/qq_p166_pilot_glm.py gen      # 判定（断点续跑）
    python -X utf8 code/qq_p166_pilot_glm.py report   # 出报告与判定
输出：
    results/qq_p166_pilot_glm.json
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
NITEM = 5          # 试点：每对只取 item 0–4
NCAP = 5           # 每篇 5 个人类窗（与 P161 一致）
INSTR = "哪一段更像真人作家写的？只回答 甲 或 乙，不要解释。"

SRC = ROOT / "results" / "qq_p161_simoff_texts.json"      # 含 simback(base→new) 与新文本
GEN = ROOT / "results" / "qq_p161_simoff_texts.json"
DS_ACC = 0.0350    # deepseek 在 P161 正式批上的 Δ（plans/473）

MODEL = "glm"
CAP = 2048          # glm 的思考段落会吃掉短 cap（实测 16/64/256 均停在思考里）
STAGE = sys.argv[1] if len(sys.argv) > 1 else "gen"
TAG = "glm"
OUT = ROOT / "results" / ("qq_p166_pilot_%s.json" % TAG)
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
        "records": {}, "meta": {"model": MODEL, "design": "P161 pilot: simoff vs simback, 5 items/pair",
                                "n_item": NITEM, "n_cap": NCAP, "pre_reg": "plans/476", "model_family": "zhipu/glm", "cap": CAP}}
    rec = state["records"]
    added = 0
    for name in PAIRS:
        for cond in ("simback", "simoff"):
            for i in range(NITEM):
                k = "%s|%02d" % (name, i)
                t = tx.get(k)
                if not t:
                    continue
                mach = t["base"] if cond == "simback" else t["new"]
                for v in range(NCAP):
                    h = hums[i * NCAP + v]
                    for order in ("MH", "HM"):
                        key = "%s|%s|%02d|%d|%s" % (name, cond, i, v, order)
                        if key in rec:
                            continue
                        a, b = (mach, h) if order == "MH" else (h, mach)
                        prompt = "【甲】\n%s\n\n【乙】\n%s\n\n%s" % (a.strip(), b.strip(), INSTR)
                        try:
                            raw = P.ask(prompt, model=MODEL, cap=CAP, effort="none")
                        except Exception as e:  # noqa: BLE001
                            print("!! 调用失败 %r" % (e,))
                            OUT.write_text(json.dumps(state, ensure_ascii=False, indent=1), encoding="utf-8")
                            return 0
                        txt = (raw or "").strip()
                        pick = next((c for c in reversed(txt[-300:]) if c in "甲乙"), "?")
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
    print("=== P166 试点：%s，n=%d（有效 %d）===" % (MODEL, n_all, len(rec)))
    if not rec:
        print("!! 无有效判定")
        return 1
    fmt = len(rec) / max(1, n_all)
    print("答案格式服从率 %.1f%%（尾部可解析出 甲/乙 的比例）" % (100 * fmt))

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

    a_o, n_o = acc("simoff")
    a_b, n_b = acc("simback")
    have = {(r["pair"], r["cond"]) for r in rec.values()}
    missing = [(p, c) for p in PAIRS for c in ("simback", "simoff") if (p, c) not in have]
    if missing:
        print("  未跑完：缺 %d 个 (对,条件) 组合，先只报当前读数，不跑 CI" % len(missing))
        print("  当前：simback %.4f (n=%d)  simoff %.4f (n=%d)  Δ %+.4f"
              % (a_b, n_b, a_o, n_o, a_o - a_b))
        print("  缺：%s" % missing[:6])
        return 0
    r = PB.paired_ci(rec, "simoff", "simback", pairs=PAIRS, n_boot=8000, seed=0)
    t = twoway(rec, "simoff", "simback")
    print("  simback %.4f (n=%d)  simoff %.4f (n=%d)" % (a_b, n_b, a_o, n_o))
    print("  Δ = %+.4f  |  篇聚类 CI [%+.4f,%+.4f] (半宽 %.4f)  |  双向 CI [%+.4f,%+.4f] (半宽 %.4f)"
          % (r["delta"], r["ci"][0], r["ci"][1], r["half_width"], t["ci"][0], t["ci"][1], t["half_width"]))
    print("  同向对 %d/%d" % (r["n_pos"], r["n_pos"] + r["n_neg"]))
    print("  与 deepseek 的 +%.4f 并排（条目数不同 5 vs 20，不可相减）" % DS_ACC)

    print("\n  逐对：")
    for p in PAIRS:
        v = [x["correct"] for x in rec.values() if x["pair"] == p and x["cond"] == "simoff"]
        w = [x["correct"] for x in rec.values() if x["pair"] == p and x["cond"] == "simback"]
        if v and w:
            print("    %s  simback %.3f  simoff %.3f  Δ %+.3f" % (p, np.mean(w), np.mean(v), np.mean(v) - np.mean(w)))

    print("\n  顺序：")
    for o in ("MH", "HM"):
        v = [x["correct"] for x in rec.values() if x["order"] == o and x["cond"] == "simoff"]
        w = [x["correct"] for x in rec.values() if x["order"] == o and x["cond"] == "simback"]
        if v and w:
            print("    %s  Δ %+.4f" % (o, np.mean(v) - np.mean(w)))

    d_ = r["delta"]
    excl = (r["ci"][0] > 0 or r["ci"][1] < 0)
    excl2 = (t["ci"][0] > 0 or t["ci"][1] < 0)

    # —— 天花板/地板闸（读数前写进 plans/476-补充二）——
    # 两臂准确率都逼近 1（或都逼近 0.5 以下）时，本设计**没有分辨区间**，
    # 此时 Δ 的符号与量级都不能读作「效应有/无」，只能读作「该判官在本任务上饱和」。
    _mh0 = [x["correct"] for x in rec.values() if x["order"] == "MH"]
    _hm0 = [x["correct"] for x in rec.values() if x["order"] == "HM"]
    _am = (float(np.mean(_mh0)) + float(np.mean(_hm0))) / 2
    ceil_arm = max(a_b, a_o)
    saturated = ceil_arm >= 0.95 or _am >= 0.90

    if saturated:
        verdict = ("不可判定（天花板）：两臂准确率 %.3f / %.3f ⇒ 该判官在本任务上饱和，"
                   "本设计没有分辨区间；Δ 与 CI 只能记为「读不出差异」，**不得**写成"
                   "「拆比喻的效应是该模型特有的」" % (a_b, a_o))
    elif d_ >= 0.05 and excl and excl2:
        verdict = "买 2400：第二判官成立，为最弱效应做跨模型背书"
    elif d_ > 0:
        verdict = "不买：方向一致但量级不足，只在局限里写「第二判官方向一致」"
    elif excl and excl2:
        verdict = "不买，且必须写进论文：拆比喻的弱效应是 deepseek-flash 特异的"
    else:
        verdict = "不可判定：区间含 0，既不能说方向一致也不能说模型特异"

    _mh = [x["correct"] for x in rec.values() if x["order"] == "MH"]
    _hm = [x["correct"] for x in rec.values() if x["order"] == "HM"]
    acc_mean = (float(np.mean(_mh)) + float(np.mean(_hm))) / 2
    acc_gap = float(np.mean(_mh)) - float(np.mean(_hm))
    positional = abs(acc_gap) >= 0.15 and abs(acc_mean - 0.5) <= 0.10
    print("  判官体检：acc_mean %.4f  acc_gap %+.4f ⇒ %s"
          % (acc_mean, acc_gap, "positional（该判官不进入任何比较）" if positional else "not_positional"))
    out = {"meta": d["meta"], "n_all": n_all, "n_valid": len(rec), "format_rate": round(fmt, 4),
           "acc": {"simback": round(a_b, 4), "simoff": round(a_o, 4)},
           "delta": r["delta"], "ci_item": r["ci"], "ci_twoway": t["ci"],
           "hw_item": r["half_width"], "hw_twoway": t["half_width"],
           "n_pos": r["n_pos"], "n_neg": r["n_neg"], "per_pair": r["per_pair"],
           "acc_mean": round(acc_mean, 4), "acc_gap": round(acc_gap, 4),
           "ceiling_arm_max": round(ceil_arm, 4), "saturated": bool(saturated),
           "health_verdict": "positional" if positional else "not_positional",
           "deepseek_p161_delta": DS_ACC, "verdict": verdict}
    p2 = ROOT / "results" / ("qq_p166_pilot_%s_summary.json" % TAG)
    p2.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print("\n⇒ 判定：%s" % verdict)
    print("已写 %s" % p2)
    return 0


if __name__ == "__main__":
    raise SystemExit(stage_gen() if STAGE == "gen" else stage_report())
