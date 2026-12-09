# -*- coding: utf-8 -*-
"""C1 判定批：**文本层等长插删**（把 C 往上抬）——判官 deepseek-flash。

规模：**84 篇 × 2 条件 × 2 顺序 × 5 人类窗 = 1 680 次判定**。
（预注册写的是 120 篇 / 2 400 次；实际 36 篇在 `simoff` 基座里没有可插回的计数标记 ⇒
无法做插入方向，按纪律**不硬凑**，规模如实降为 84 篇。每族 9–16 篇，篇为聚类单元，
不平衡不影响配对比较；族层一致性判据照旧。）

题面与主批逐字相同（`plans/453`），对手段仍是真人片段。两臂由 `code/qq_c1_insert.py` 生成：
从同一个 `simoff` 出发做同一批虚词删除，处理臂再把 k 个触发词插回 ⇒ 两臂逐字等长（实测 ≤2 字）。

读法：若 C 是机器信号，C 更高的那一臂更易被识破 ⇒ acc(treat) < acc(ctrl)，Δ = acc(treat) − acc(ctrl) **< 0**
（与 P167 的 Δ = acc(c_hi) − acc(c_lo) 同向）。

判据锁在 `plans/930`（启动前）。本文件只执行。

用法：
    python -X utf8 code/qq_c1_judge.py gen      # 判定（断点续跑）
    python -X utf8 code/qq_c1_judge.py report   # 出报告与判定
输出：results/qq_c1_judge.json
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
import program_r53 as P  # noqa: E402
# CI 不在本文件里算：一律读 `results/ci_canonical.json`（由 code/qq_recompute_all.py 生成，
# n_boot=8000 / seed=0）。本文件只算 acc、族层符号与判据，避免同一批出现两套 CI。

NCAP = 5
INSTR = "哪一段更像真人作家写的？只回答 甲 或 乙，不要解释。"
MODEL = "deepseek-flash"
CONDS = ("treat", "ctrl")          # Δ = acc(treat) − acc(ctrl)，预期 < 0
TAG = "c1"
SRC = ROOT / "results" / "qq_c1_texts.json"
OUT = ROOT / "results" / "qq_c1_judge.json"
BAD = ("目录", "访谈", "请谈谈", "创作谈", "后记", "前言", "作品集", "自序", "答问", "问：")


def is_fiction(t: str) -> bool:
    return not any(b in t[:400] for b in BAD) and len(t) >= 400 and ("“" in t or t.count("他") >= 5)


def human_pool(n: int):
    """与 P161/P167 逐字相同的取窗函数（同一批窗）。"""
    import qq_arrangement_axes as Q
    d = ROOT / "作品" / "何夕科幻小说合集（TXT）"
    # ⚠️ 偏离（写在代码里而不是只写在日志里）：候选量 want=max(240, n*8) 随 n 变。
    # 本批 n = 可用篇数 × 5 = 420（主批 100）⇒ 取到的是**另一个人类窗切片**。
    # 实测：本批绝对 acc 同时受窗切片与族构成影响（两者在本批共线，分不开），
    #       所以绝对 acc 不可与主批互读；Δ 是同窗两臂配对，不受影响。详见 plans/930 §七。
    # 未来批次若要复用主批窗：显式传 n=100，并按 (族序 × NITEM + 篇序) × 5 + 窗序 取。
    raw = Q.chroma(sorted(d.glob("*.txt")), want=max(240, n * 8))
    return [x for x in raw if is_fiction(x)][:n]


def stage_gen() -> int:
    tx = json.loads(SRC.read_text(encoding="utf-8"))["texts"]
    keys = sorted(tx)
    n_items = len(keys)
    need = n_items * NCAP
    hums = human_pool(need)
    if len(hums) < need:
        print("!! 人类窗不足：%d < %d" % (len(hums), need))
        return 1
    state = json.loads(OUT.read_text(encoding="utf-8")) if OUT.exists() else {
        "records": {}, "meta": {"model": MODEL, "tag": TAG, "n_item": n_items,
                                "design": "C1 文本层等长插删：6 族 × 可用篇 × 2 条件 × 2 顺序 × 5 窗",
                                "pre_reg": "plans/930", "instr": INSTR}}
    rec = state["records"]
    target = n_items * 2 * 2 * NCAP
    added = 0
    for i, key in enumerate(keys):
        pair, item_s = key.split("|")
        item = int(item_s)
        for cond in CONDS:
            mach = tx[key][cond]
            for v in range(NCAP):
                h = hums[i * NCAP + v]
                for order in ("MH", "HM"):
                    rk = "%s|%s|%02d|%d|%s" % (pair, cond, item, v, order)
                    if rk in rec:
                        continue
                    a, b = (mach, h) if order == "MH" else (h, mach)
                    prompt = "【甲】\n%s\n\n【乙】\n%s\n\n%s" % (a.strip(), b.strip(), INSTR)
                    try:
                        raw = P.ask(prompt, model=MODEL, cap=16, effort="none")
                    except Exception as e:  # noqa: BLE001
                        print("!! 调用失败 %r" % (e,))
                        OUT.write_text(json.dumps(state, ensure_ascii=False, indent=1), encoding="utf-8")
                        return 1
                    txt = (raw or "").strip()
                    pick = next((c for c in "甲乙" if c in txt[:6]), "?")
                    rec[rk] = {"pick": pick, "raw_head": txt[:24], "cond": cond, "pair": pair,
                               "item": item, "win": v, "order": order,
                               "correct": (pick == ("乙" if order == "MH" else "甲")) if pick != "?" else None}
                    added += 1
                    if added % 50 == 0:
                        OUT.write_text(json.dumps(state, ensure_ascii=False, indent=1), encoding="utf-8")
                        print("  已判 %d（总 %d / 目标 %d）" % (added, len(rec), target))
    OUT.write_text(json.dumps(state, ensure_ascii=False, indent=1), encoding="utf-8")
    print("完成：本次 %d，总 %d / %d" % (added, len(rec), target))
    return 0


def stage_report() -> int:
    d = json.loads(OUT.read_text(encoding="utf-8"))
    rec = {k: v for k, v in d["records"].items() if v.get("correct") is not None}
    n_all = len(d["records"])
    print("=== C1（文本层等长插删）：%s，n=%d（有效 %d）===" % (MODEL, n_all, len(rec)))
    if not rec:
        print("!! 无有效判定")
        return 1
    print("答案格式服从率 %.1f%%" % (100 * len(rec) / max(1, n_all)))
    picks = [r["pick"] for r in rec.values()]
    p_b = picks.count("乙") / len(picks)
    print("  选择分布：甲 %.1f%% / 乙 %.1f%%" % (100 * (1 - p_b), 100 * p_b))
    for o in ("MH", "HM"):
        v = [r["pick"] for r in rec.values() if r["order"] == o]
        if v:
            print("    %s：乙 %.1f%%（n=%d）" % (o, 100 * v.count("乙") / len(v), len(v)))

    def acc(cond):
        v = [r["correct"] for r in rec.values() if r["cond"] == cond]
        return float(np.mean(v)), len(v)

    a_t, n_t = acc("treat")
    a_c, n_c = acc("ctrl")
    delta = a_t - a_c
    print("  acc(treat) %.4f（n=%d）｜acc(ctrl) %.4f（n=%d）｜Δ %+.4f" % (a_t, n_t, a_c, n_c, delta))

    # 篇聚类（单元 = pair×item）与双向聚类
    by = {}
    for r in rec.values():
        by.setdefault((r["pair"], r["cond"]), {}).setdefault(r["item"], []).append(r["correct"])
    units = []
    for key in {(r["pair"], r["item"]) for r in rec.values()}:
        pair, item = key
        t = by[(pair, "treat")].get(item, [])
        c = by[(pair, "ctrl")].get(item, [])
        if t and c:
            units.append((pair, item, float(np.mean(t)), float(np.mean(c))))
    print("  篇单元 %d（每单元 %d 次/条件）" % (len(units), NCAP * 2))
    # CI 只从权威表读（`results/ci_canonical.json`，n_boot=8000/seed=0）——本脚本不自算第二套 CI
    cj = ROOT / "results" / "ci_canonical.json"
    if not cj.exists():
        print("!! 先跑 code/qq_recompute_all.py 生成 ci_canonical.json（CI 只有一处定义）")
        return 1
    canon = json.loads(cj.read_text(encoding="utf-8")).get("C1")
    if not canon:
        print("!! ci_canonical.json 里没有 C1；先把它加进 qq_recompute_all.py 的后加实验循环")
        return 1
    if abs(round(delta, 4) - canon["delta"]) > 1e-9:
        print("!! 本文件 Δ %.4f 与 canonical %.4f 不一致 ⇒ 数据或条件字段有问题，停"
              % (delta, canon["delta"]))
        return 1
    ci_p = canon["ci_item"]
    tw_ci, tw_hw = canon["ci_twoway"], round((canon["ci_twoway"][1] - canon["ci_twoway"][0]) / 2, 4)
    res = {"acc_treat": round(a_t, 4), "acc_ctrl": round(a_c, 4), "delta": round(delta, 4),
           "n_rec": len(rec), "n_units": len(units),
           "ci_item": [round(x, 4) for x in ci_p],
           "ci_twoway": [round(x, 4) for x in tw_ci], "hw_twoway": tw_hw}
    # 族层同号
    fam = {}
    for pair, item, t, c in units:
        fam.setdefault(pair, []).append(t - c)
    fam_d = {k: round(float(np.mean(v)), 4) for k, v in sorted(fam.items())}
    n_pos = sum(1 for v in fam_d.values() if v < 0)      # 预期为负
    res["family_delta"] = fam_d
    res["n_family_neg"] = n_pos
    print("  族层 Δ：%s ⇒ 预期为负者 %d/%d" % (fam_d, n_pos, len(fam_d)))
    if ci_p:
        print("  篇聚类 95%%CI [%+.4f, %+.4f]" % tuple(ci_p))
    print("  双向聚类 95%%CI [%+.4f, %+.4f]（半宽 %.4f）" % (tw_ci[0], tw_ci[1], tw_hw))
    # 灵敏度（plans/930 §七）：绝对 acc 由人类窗切片决定，本批窗池与主批不同
    acc_mean = (a_t + a_c) / 2
    res["acc_mean"] = round(acc_mean, 4)
    res["sensitivity_warning"] = bool(abs(acc_mean - 0.5) >= 0.10 or acc_mean < 0.5)
    print("  acc_mean %.4f（主批同判官同族在 0.57–0.75）⇒ %s"
          % (acc_mean, "⚠️ 绝对 acc 偏离主批区间：本批人类窗切片与主批不同，配对灵敏度存疑"
             if res["sensitivity_warning"] else "与主批同量级"))
    # 判据（plans/930 FROZEN 块）
    ci_ok = (ci_p[1] < 0) and (tw_ci[1] < 0)
    if delta <= -0.05 and ci_ok and n_pos >= 5:
        verdict = "H1：插入套话标记使识破率下降（与主效应同向），两口径 CI 都不含 0 且 ≥5/6 族同号"
    elif -0.05 < delta <= -0.02:
        verdict = "H2：弱剂量—反应（方向对，幅度未到 −0.05）"
    elif abs(delta) < 0.02 or not ci_ok:
        verdict = ("H3：该剂量下未检出（Δ %+.4f，两口径 CI 都含 0，族同号 %d/6）。"
                   "⚠️ 按 plans/930 §七：本批人类窗切片与主批不同、绝对 acc 塌到 %.4f，"
                   "只能读作「在这套人类窗与这个灵敏度下未检出」，"
                   "**不得**读作「插入方向无效应」，也不得与 P167 的 H3 合并成「C 两个方向都无作用」"
                   % (delta, n_pos, acc_mean))
    else:
        verdict = "H4：方向相反（Δ ≥ +0.02），需重设计"
    res["verdict"] = verdict
    d["result"] = res
    OUT.write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding="utf-8")
    print("  ⇒ %s" % verdict)
    return 0


if __name__ == "__main__":
    stage = sys.argv[1] if len(sys.argv) > 1 else "gen"
    raise SystemExit(stage_report() if stage == "report" else stage_gen())
