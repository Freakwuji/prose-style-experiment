# -*- coding: utf-8 -*-
"""483b 校准批器械：C1 的绝对准确率为什么塌——人类窗池、还是判官本身。

预注册：`plans/483b-预注册-C1校准批-人类窗池与判官灵敏度-360calls-2026-12-10.md`（判据已冻结）

三臂（每臂 6 族 × 10 对 × 2 顺序 = 120 次，合计 **360 次**）：
  A 窗池臂    人类窗·主批池(0–99)  vs  人类窗·C1 池     —— 本应无信息 ⇒ 0.5；偏离即「窗池像人度不等」
  B 恒等臂    同一段人类窗 vs 它自己                    —— 测位置/恒等偏置（**没有"正确"**，只用选甲率）
  C 机稿复现臂 P161 simoff 机稿 vs 人类窗·主批池         —— 复现主批同族 acc ⇒ 判官现在还可不可用

用法：
    python -X utf8 code/qq_c1_calib.py build     # 装配三臂文本（零调用）
    python -X utf8 code/qq_c1_calib.py gen       # 判定（断点续跑；跑前必须 keyguard 退出 0）
    python -X utf8 code/qq_c1_calib.py report    # K1/K2/K3 + 决策映射
输出：results/qq_c1_calib_texts.json、results/qq_c1_calib.json

⚠️ 三条纪律（都是前面批次踩过的）：
  1. 每条记录必须落 `raw_head`（第 18 道闸）；
  2. CI 只在 report 里按**唯一口径**算（n_boot=8000 / seed=0，篇聚类与双向），不许另起一套常数；
  3. A/B 两臂**没有"正确"可言**：把它们算成 acc 会造出一个假 Δ。这里只存 `pick`，`correct` 一律 None。
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

from qq_c1_judge import human_pool  # noqa: E402  与 C1/主批**同一个**取窗函数，保证池可复现

MODEL = "deepseek-flash"
INSTR = "哪一段更像真人作家写的？只回答 甲 或 乙，不要解释。"   # 与 C1 逐字相同（换措辞=换数据）
PAIRS_PER_FAMILY = 10
FAMS = list("ABCDEF")
ARMS = ("A", "B", "C")
N_BOOT, SEED = 8000, 0
SRC = ROOT / "results" / "qq_c1_calib_texts.json"
OUT = ROOT / "results" / "qq_c1_calib.json"
P161 = ROOT / "results" / "qq_p161_simoff_texts.json"
K1_HI, K1_LO, K2_HI, K2_LO, K3_BAND = 0.55, 0.45, 0.10, 0.05, 0.10


def spread(k: int, n: int, lo: int, hi: int) -> int:
    """把 k∈[0,n) 均匀铺到 [lo,hi)：让 C1 池的 100–419 全段都被抽到，而不是只抽开头。"""
    return lo + round(k * (hi - lo - 1) / max(1, n - 1))


def stage_build() -> int:
    main = human_pool(100)                 # 主批用的那一池（want=800 分支）
    c1 = human_pool(420)                   # C1 用的那一池（want=3360 分支）——**另一段切片**
    mach = json.loads(P161.read_text(encoding="utf-8"))["texts"]
    if len(main) < FAMS.__len__() * PAIRS_PER_FAMILY:
        print("!! 主批池不足：%d" % len(main))
        return 1
    pairs = []
    for fi, f in enumerate(FAMS):
        for i in range(PAIRS_PER_FAMILY):
            k = fi * PAIRS_PER_FAMILY + i
            ci = spread(k, 60, 100, 420)
            mkey = "%s|%02d" % (f, i)
            if mkey not in mach:
                print("!! 缺机稿 %s" % mkey)
                return 1
            pairs.append({"arm": "A", "fam": f, "idx": i, "tag": "窗池臂",
                          "left": main[k], "right": c1[ci],
                          "note": "主批池窗 %d vs C1 池窗 %d" % (k, ci)})
            pairs.append({"arm": "B", "fam": f, "idx": i, "tag": "恒等臂",
                          "left": c1[ci], "right": c1[ci],
                          "note": "同一段（C1 池窗 %d）自己对自己" % ci})
            pairs.append({"arm": "C", "fam": f, "idx": i, "tag": "机稿复现臂",
                          "left": mach[mkey]["new"], "right": main[k], "human_is_right": True,
                          "note": "simoff 机稿 %s vs 主批池窗 %d" % (mkey, k)})
    SRC.write_text(json.dumps({"instr": INSTR, "model": MODEL, "n_pairs": len(pairs),
                               "pool_main": len(main), "pool_c1": len(c1), "pairs": pairs},
                              ensure_ascii=False), encoding="utf-8")
    print("✔ 装配 %d 对（每臂 %d 对）；主批池 %d 窗、C1 池 %d 窗 ⇒ 目标判定 %d 次"
          % (len(pairs), len(pairs) // 3, len(main), len(c1), len(pairs) * 2))
    return 0


def stage_gen() -> int:
    import program_r53 as P
    d = json.loads(SRC.read_text(encoding="utf-8"))
    state = json.loads(OUT.read_text(encoding="utf-8")) if OUT.exists() else {
        "meta": {"model": MODEL, "pre_reg": "plans/483b", "instr": INSTR,
                 "design": "三臂 × 6 族 × 10 对 × 2 顺序 = 360"}, "records": {}}
    rec = state["records"]
    target = len(d["pairs"]) * 2
    added = 0
    for p in d["pairs"]:
        for order in ("MH", "HM"):
            rk = "%s|%s|%02d|%s" % (p["arm"], p["fam"], p["idx"], order)
            if rk in rec:
                continue
            a, b = (p["left"], p["right"]) if order == "MH" else (p["right"], p["left"])
            prompt = "【甲】\n%s\n\n【乙】\n%s\n\n%s" % (a.strip(), b.strip(), INSTR)
            try:
                raw = P.ask(prompt, model=MODEL, cap=16, effort="none")
            except Exception as e:  # noqa: BLE001
                OUT.write_text(json.dumps(state, ensure_ascii=False, indent=1), encoding="utf-8")
                print("!! 调用失败（已存盘，可续跑）：%r" % (e,))
                return 1
            txt = (raw or "").strip()
            pick = next((c for c in "甲乙" if c in txt[:6]), "?")
            rec[rk] = {"arm": p["arm"], "fam": p["fam"], "idx": p["idx"], "order": order,
                       "pick": pick, "raw_head": txt[:24], "note": p["note"],
                       # 只有 C 臂存在"正确"（选真人那段）；A/B 臂没有 ⇒ correct 一律 None。
                       # 没解析出甲/乙（pick=="?"）也记 None，**不算错**——与 C1 同一约定，
                       # 否则「判官没答」会被偷偷计成「判官选错」，K1 就假红了。
                       "correct": ((pick == ("乙" if order == "MH" else "甲"))
                                   if (p["arm"] == "C" and pick != "?") else None)}
            added += 1
            if added % 40 == 0:
                OUT.write_text(json.dumps(state, ensure_ascii=False, indent=1), encoding="utf-8")
                print("  已判 %d（总 %d / 目标 %d）" % (added, len(rec), target))
    OUT.write_text(json.dumps(state, ensure_ascii=False, indent=1), encoding="utf-8")
    print("完成：本次 %d，总 %d / %d" % (added, len(rec), target))
    return 0


def _ci(vals, units, two_way=False):
    """唯一口径的聚类 bootstrap：vals 逐判定，units 是篇/对键；two_way=True 再按判定层重采一次。"""
    rng = np.random.default_rng(SEED)
    v = np.asarray(vals, float)
    u = np.asarray(units)
    keys = np.unique(u)
    idx_by = {k: np.flatnonzero(u == k) for k in keys}
    out = []
    for _ in range(N_BOOT):
        pick = np.concatenate([idx_by[k] for k in rng.choice(keys, len(keys), replace=True)])
        if two_way:
            pick = rng.choice(pick, len(pick), replace=True)
        out.append(v[pick].mean())
    return [round(float(np.percentile(out, 2.5)), 4), round(float(np.percentile(out, 97.5)), 4)]


def stage_report() -> int:
    rec = json.loads(OUT.read_text(encoding="utf-8"))["records"]
    if len(rec) < 360:
        print("!! 只有 %d 条，未跑满 360 ⇒ 不出判据（预注册第六节：不许半批定案）" % len(rec))
        return 1
    res, lines = {}, []

    def sel(arm):
        rs = [r for r in rec.values() if r["arm"] == arm]
        return rs

    # K1｜C 臂 acc（正确 = 选真人）。没解析出甲/乙的记录 correct=None，**从分母里剔除**并如实报数
    rs_all = sel("C")
    rs = [r for r in rs_all if r["correct"] is not None]
    y = [1.0 if r["correct"] else 0.0 for r in rs]
    acc = float(np.mean(y))
    units = [r["fam"] + "|" + "%02d" % r["idx"] for r in rs]
    k1 = {"acc": round(acc, 4), "n": len(rs), "n_unparsed": len(rs_all) - len(rs),
          "ci_pair": _ci(y, units),
          "ci_twoway": _ci([1.0 if r["correct"] else 0.0 for r in rs], units, True),
          "by_family": {f: round(float(np.mean([1.0 if r["correct"] else 0.0
                             for r in rs if r["fam"] == f])), 3) for f in FAMS}}
    k1["verdict"] = ("判官可用" if acc >= K1_HI else
                     "判官层不可用" if acc < K1_LO else "灵敏度不足（中间带，两问都不定案）")
    res["K1"] = k1
    # K2｜A 臂选甲率偏离 0.5 的程度（两臂都是人类，无正确项）
    rs = sel("A")
    p_main = float(np.mean([1.0 if (r["pick"] == "甲") == (r["order"] == "MH") else 0.0
                            for r in rs]))      # 「选了主批池那一窗」的比例
    k2 = {"p_choose_main_pool": round(p_main, 4), "dev": round(abs(p_main - 0.5), 4), "n": len(rs),
          "ci_pair": _ci([1.0 if (r["pick"] == "甲") == (r["order"] == "MH") else 0.0 for r in rs],
                         [r["fam"] + "|" + "%02d" % r["idx"] for r in rs])}
    k2["verdict"] = ("窗池像人度不等" if k2["dev"] >= K2_HI else
                     "窗池差被否证" if k2["dev"] <= K2_LO else "中间带，不定案")
    res["K2"] = k2
    # K3｜B 臂位置/恒等偏置（只用选甲率）
    rs = sel("B")
    y_mh = float(np.mean([1.0 if r["pick"] == "甲" else 0.0 for r in rs if r["order"] == "MH"]))
    y_hm = float(np.mean([1.0 if r["pick"] == "甲" else 0.0 for r in rs if r["order"] == "HM"]))
    y_all = float(np.mean([1.0 if r["pick"] == "甲" else 0.0 for r in rs]))
    k3 = {"pick_jia_mh": round(y_mh, 4), "pick_jia_hm": round(y_hm, 4), "pick_jia_all": round(y_all, 4),
          "gap": round(abs(y_mh - y_hm), 4), "dev": round(abs(y_all - 0.5), 4), "n": len(rs)}
    k3["verdict"] = ("无位置作答" if k3["gap"] <= K3_BAND and k3["dev"] <= K3_BAND
                     else "按位置/恒等偏置作答 ⇒ 本批作废重做，并复查 C1 的指令")
    res["K3"] = k3
    res["decision"] = "见 plans/483b 第五节决策表（K1/K2/K3 三条独立，照表执行，不再讨论）"
    res["note"] = ("A/B 两臂是**仪器读数**，不是关于文本的知识；correct 在两臂里一律 None，"
                   "把它们算成 acc 会造出一个假 Δ。")
    state = json.loads(OUT.read_text(encoding="utf-8"))
    state["result"] = res
    OUT.write_text(json.dumps(state, ensure_ascii=False, indent=1), encoding="utf-8")
    print("K1 判官可用？ acc(C) %+.4f %s ⇒ %s" % (k1["acc"], k1["ci_pair"], k1["verdict"]))
    print("   族层：%s（主批同族 0.57–0.75）" % k1["by_family"])
    print("K2 窗池像人度？ 选主批窗比例 %.4f（偏离 %.4f）⇒ %s"
          % (k2["p_choose_main_pool"], k2["dev"], k2["verdict"]))
    print("K3 位置偏置？ 选甲 MH %.3f / HM %.3f ⇒ gap %.3f、dev %.3f ⇒ %s"
          % (y_mh, y_hm, k3["gap"], k3["dev"], k3["verdict"]))
    print("已写 %s 的 result 段" % OUT.name)
    return 0


if __name__ == "__main__":
    stage = (sys.argv[1] if len(sys.argv) > 1 else "build").lower()
    raise SystemExit({"build": stage_build, "gen": stage_gen, "report": stage_report}[stage]())
