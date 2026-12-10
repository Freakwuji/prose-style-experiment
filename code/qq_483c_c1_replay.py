# -*- coding: utf-8 -*-
"""483c 器械：C1 **同装配**复问（t1，1 680 次）＋日内二次采样（t2，720 次）。

判据锁在 `plans/483c-预注册-C1同装配复问与日内二次采样-2400calls-2026-12-10.md`，本文件只执行。

装配同一性怎么保证：
  - 文本：直接读 C1 自己的存档 `results/qq_c1_texts.json`（`texts` 字段）
  - 取窗：直接调用 C1 自己的 `qq_c1_judge.human_pool(n_items*NCAP)`（`want=max(240,n*8)`、`hums[i*NCAP+v]`）
  - 题面：直接用 C1 自己的 `INSTR`、`CONDS`、`NCAP`、`MODEL`
  - 配对：`"%s|%s|%02d|%d|%s" % (pair, cond, item, v, order)` 与 C1 逐字相同 ⇒ 键能与存档对齐
所以提示词是**重算**出来的，不是抄存；若装配漂了，A3 的同选率会先塌（这正是这道闸的意义）。

用法：
    python -X utf8 code/qq_483c_c1_replay.py smoke    # 4 次，验证装配与解析
    python -X utf8 code/qq_483c_c1_replay.py gen1     # A 臂 1 680 次（断点续跑）
    python -X utf8 code/qq_483c_c1_replay.py gen2     # B 臂 720 次（A 臂跑完 ≥90 分钟后再跑）
    python -X utf8 code/qq_483c_c1_replay.py report   # 出 A1/A2/A3/B1 与决策
输出：results/qq_483c_replay.json
"""
from __future__ import annotations

import json
import os
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))

STAGE = (sys.argv[1] if len(sys.argv) > 1 else "report").lower()
sys.argv = [sys.argv[0], "noop"]          # 防 import 时触发 C1 自己的 dispatcher

import qq_c1_judge as C                    # noqa: E402

OUT = ROOT / "results" / "qq_483c_replay.json"
C1OUT = ROOT / "results" / "qq_c1_judge.json"
T2_SAMPLE = 720
T2_MIN_GAP = 90 * 60          # t2 与 t1 最后写盘的**最小**间隔（秒）：预注册承诺 ≥90 分钟
A1_TOL, A2_TOL, A3_HI, A3_LO, B1_HI, B1_LO = 0.05, 0.03, 0.75, 0.50, 0.85, 0.50


def build():
    """返回 [(rk, prompt), ...]，rk 与 C1 存档同构；顺序与 C1 的 keys×CONDS×NCAP×order 完全一致。"""
    tx = json.loads(C.SRC.read_text(encoding="utf-8"))["texts"]
    keys = sorted(tx)
    hums = C.human_pool(len(keys) * C.NCAP)
    if len(hums) < len(keys) * C.NCAP:
        raise SystemExit("人类窗不足：%d < %d" % (len(hums), len(keys) * C.NCAP))
    out = []
    for i, key in enumerate(keys):
        pair, item_s = key.split("|")
        item = int(item_s)
        for cond in C.CONDS:
            mach = tx[key][cond]
            for v in range(C.NCAP):
                h = hums[i * C.NCAP + v]
                for order in ("MH", "HM"):
                    rk = "%s|%s|%02d|%d|%s" % (pair, cond, item, v, order)
                    a, b = (mach, h) if order == "MH" else (h, mach)
                    out.append((rk, "【甲】\n%s\n\n【乙】\n%s\n\n%s" % (a.strip(), b.strip(), C.INSTR)))
    return out


def load():
    if OUT.exists():
        return json.loads(OUT.read_text(encoding="utf-8"))
    return {"records": {}, "meta": {"model": C.MODEL, "pre_reg": "plans/483c",
                                    "design": "C1 同装配复问 t1 1680 + 日内二次采样 t2 720",
                                    "instr": C.INSTR,
                                    "t1_started_at": time.strftime("%Y-%m-%dT%H:%M:%S"),
                                    "t2_started_at": None}}


def save(st):
    OUT.write_text(json.dumps(st, ensure_ascii=False, indent=1), encoding="utf-8")


def one(prompt):
    P = C.P
    raw = P.ask(prompt, model=C.MODEL, cap=16, effort="none")
    txt = (raw or "").strip()
    pick = next((c for c in "甲乙" if c in txt[:6]), "?")
    return pick, txt[:24]


def run(stage, limit=None):
    pairs = build()
    base = [rk for rk, _ in pairs]
    if stage in ("gen2", "t2"):                          # 等距抽 720/1680：每 7 取 3（BUG 修正：gen2 经 __main__ 映射成 stage="t2"，原判断只认 "gen2" ⇒ 抽样分支不可达，1 680 全跑）
        keep = {rk for j, rk in enumerate(base) if j % 7 in (0, 1, 2)}
        assert len(keep) == T2_SAMPLE, len(keep)
        pairs = [(rk, p) for rk, p in pairs if rk in keep]
    st = load()
    rec = st["records"]

    # ── t2 的两道硬闸（判据靠它们成立，**不许靠心跳自觉**）──
    if stage == "t2" and not any(k.startswith("t2|") for k in rec):
        # 一旦 t2 已经合法起跑过（有 t2 记录），续跑不再重复过闸：
        # 否则任何一次记账性写盘（如清理越界记录）都会把 mtime 顶新，让续跑被 90 分钟闸误挡。
        n_t1 = sum(1 for k in rec if k.startswith("t1|"))
        if n_t1 < len(base):
            print("!! t1 未跑满（%d/%d）⇒ 不起 t2" % (n_t1, len(base)))
            return 1
        # 完成时间取**结果文件的最后写盘时刻**：meta.t1_finished_at 可能被冒烟/断点盖成假值
        # （2026-12-10 实况：冒烟 4 次把 t1 盖成 13:34 已完成，若照它算间隔会提前 90 分钟起 t2）
        fin = os.path.getmtime(OUT)
        gap = time.time() - fin
        if gap < T2_MIN_GAP:
            print("… 距 t1 最后写盘 %.0f 分钟 < %d 分钟 ⇒ 本轮不起 t2（差 %.0f 分钟）"
                  % (gap / 60, T2_MIN_GAP // 60, (T2_MIN_GAP - gap) / 60))
            return 1
        print("✔ 间隔 %.0f 分钟 ≥ %d 分钟，起 t2" % (gap / 60, T2_MIN_GAP // 60))

    todo = [(rk, p) for rk, p in pairs if ("%s|%s" % (stage, rk)) not in rec]
    print("== %s：目标 %d 条，已完成 %d，本次待跑 %d" % (stage, len(pairs), len(pairs) - len(todo), len(todo)))
    if limit:
        todo = todo[:limit]
    for n, (rk, prompt) in enumerate(todo, 1):
        try:
            pick, head = one(prompt)
        except Exception as e:                            # noqa: BLE001
            print("!! 调用失败（%r）⇒ 存档后退出，重跑同命令即可续跑" % (e,))
            save(st)
            return 1
        _, cond, item, v, order = rk.split("|")
        rec["%s|%s" % (stage, rk)] = {
            "pick": pick, "raw_head": head, "cond": cond, "pair": rk.split("|")[0],
            "item": int(item), "win": int(v), "order": order,
            "correct": (pick == ("乙" if order == "MH" else "甲")) if pick != "?" else None}
        if n % 50 == 0 or n == len(todo):
            save(st)
            print("   %d/%d" % (n, len(todo)), flush=True)
    done = sum(1 for k in rec if k.startswith(stage + "|"))
    if done < len(pairs):
        save(st)
        print("… %s 未跑满（%d/%d）⇒ 不写 *_finished_at（冒烟与断点都不许盖章）"
              % (stage, done, len(pairs)))
        return 0
    st["meta"]["%s_finished_at" % stage] = time.strftime("%Y-%m-%dT%H:%M:%S")
    save(st)
    print("✔ %s 完成，累计记录 %d" % (stage, len(rec)))
    return 0


def acc_side(recs, cond):
    v = [r["correct"] for r in recs.values() if r["cond"] == cond and r["correct"] is not None]
    return (sum(v) / len(v) if v else float("nan")), len(v)


def grade_a1(x):
    return "过" if x <= A1_TOL else ("中间带" if x <= 0.15 else "不过")


def grade_a2(x):
    return "过" if x <= A2_TOL else ("中间带" if x <= 0.06 else "不过")


def grade_rate(x, hi, lo):
    return "过" if x >= hi else ("中间带" if x >= lo else "不过")


def decide(v):
    """决策表（plans/483c 第三节）的唯一实现；纯函数，可离线测。"""
    if v["A2"] == "不过" or v["B1"] == "不过":
        return "第 3/4 条：连 Δ 都不能跨时段外推 ⇒ 表 5 第 23 行与 §1/§6 降级"
    if v["A2"] == "过" and v["A1"] == "过" and v["A3"] == "过" and v["B1"] in ("过", "未跑"):
        return "第 1 条：位移是日际事件，日内 Δ 与 acc 都可读 ⇒ 表 5 不动，§6-13② 收紧"
    if v["B1"] == "中间带":
        return "第 5 条：小时级过程 ⇒ 按第 2 条处理并写明「同日不同小时亦不可比」"
    return "第 2 条：Δ 稳、绝对 acc 不稳（现状假设）⇒ 表 5 不动，§6-13① 升级为实测"


def report():
    st = load()
    rec = st["records"]
    stored = json.loads(C1OUT.read_text(encoding="utf-8"))["records"]
    t1 = {k[3:]: v for k, v in rec.items() if k.startswith("t1|")}
    t2 = {k[3:]: v for k, v in rec.items() if k.startswith("t2|")}
    need = len(stored)
    if len(t1) < need:
        print("!! t1 未跑满：%d/%d ⇒ 按预注册第五节**不出判据**" % (len(t1), need))
        return 1
    res = {"n_stored": need, "n_t1": len(t1), "n_t2": len(t2)}
    a_t1, n_t1 = acc_side(t1, "treat")
    c_t1, n_c1 = acc_side(t1, "ctrl")
    a_s, _ = acc_side(stored, "treat")
    c_s, _ = acc_side(stored, "ctrl")
    d_t1, d_s = a_t1 - c_t1, a_s - c_s
    res.update({"acc_treat_t1": a_t1, "acc_ctrl_t1": c_t1, "delta_t1": d_t1,
                "acc_treat_stored": a_s, "acc_ctrl_stored": c_s, "delta_stored": d_s,
                "n_treat_t1": n_t1, "n_ctrl_t1": n_c1})
    both_s = (a_s * n_t1 + c_s * n_c1) / (n_t1 + n_c1)
    both_t = (a_t1 * n_t1 + c_t1 * n_c1) / (n_t1 + n_c1)
    res["A1_abs_acc_shift"] = abs(both_t - both_s)
    res["A2_abs_delta_shift"] = abs(d_t1 - d_s)
    common = [k for k in t1 if k in stored and t1[k]["pick"] != "?" and stored[k]["pick"] != "?"]
    res["A3_agree"] = (sum(1 for k in common if t1[k]["pick"] == stored[k]["pick"]) / len(common)) if common else float("nan")
    res["A3_n"] = len(common)
    if t2:
        cm2 = [k for k in t2 if k in t1 and t2[k]["pick"] != "?" and t1[k]["pick"] != "?"]
        res["B1_agree"] = (sum(1 for k in cm2 if t2[k]["pick"] == t1[k]["pick"]) / len(cm2)) if cm2 else float("nan")
        res["B1_n"] = len(cm2)
    # 位置偏好（顺带读数，不作判据）：MH/HM 各自选甲的比例
    for tag, dd in (("t1", t1), ("stored", stored)):
        for o in ("MH", "HM"):
            v = [r["pick"] for r in dd.values() if r.get("order") == o and r["pick"] in "甲乙"]
            res["jia_%s_%s" % (tag, o)] = (v.count("甲") / len(v)) if v else float("nan")

    v = {"A1": grade_a1(res["A1_abs_acc_shift"]), "A2": grade_a2(res["A2_abs_delta_shift"]),
         "A3": grade_rate(res["A3_agree"], A3_HI, A3_LO)}
    v["B1"] = grade_rate(res["B1_agree"], B1_HI, B1_LO) if "B1_agree" in res else "未跑"
    v["decision"] = decide(v)
    res["verdict"] = v
    st["result"] = res
    save(st)
    print(json.dumps(res, ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    if STAGE == "smoke":
        sys.exit(run("t1", limit=4))
    if STAGE in ("gen1", "t1"):
        sys.exit(run("t1"))
    if STAGE in ("gen2", "t2"):
        sys.exit(run("t2"))
    sys.exit(report())
