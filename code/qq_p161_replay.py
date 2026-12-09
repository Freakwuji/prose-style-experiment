# -*- coding: utf-8 -*-
"""八批判官的**时间可复现性**探针：把 P161 存档判定原样重问一遍（60 次）。

为什么需要它（483b 撞出来的问题）：483b 的 C 臂用与 P161 **逐字相同**的提示词、同一个模型重问
「机稿 vs 人类窗」，acc 只有 0.300（主批同族存档是 0.57–0.75）。两个解释至今没分开：
  (a) **判官层随时间漂了**（路由/模型版本变了）⇒ 八批的绝对 acc 与 Δ 都要加时间稳定性限定；
  (b) **483b 的 C 臂装配与主批不同**（人类窗不是同一批：`human_pool` 的 `want` 随 n 变，
      P161 是 want=max(600,600)，C1/483b 是 want=max(240,n*8) ⇒ 抽到**不同的 100 扇窗**）
      ⇒ 那是器械差异，K1 的读数作废。
本探针把 P161 的**记录键**当作输入，用它自己的 `human_pool`、自己的文本文件、自己的下标公式、
自己的提示词公式重问 ⇒ 差异只可能来自判官本身。

预注册：`plans/483b-…md` 文末「补记 ACK(3)」的 R1/R2（跑前写死，跑完不许改）。

用法：
    python -X utf8 code/qq_p161_replay.py gen       # 60 次重问（断点续跑）
    python -X utf8 code/qq_p161_replay.py report    # R1 复现率 / R2 acc 位移
输出：results/qq_p161_replay.json
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
STAGE = (sys.argv[1] if len(sys.argv) > 1 else "gen").lower()   # 先存走本轮要跑的阶段
sys.argv = [sys.argv[0], "deepseek-flash"]        # 再改写 argv，让被导入模块的 MODEL 取到同一个模型

import qq_p161_simoff as M  # noqa: E402  复用主批自己的取窗/文本/常数，杜绝"装配不同"

COND = "simoff"                 # 主批里 C≈0 那一臂（与 483b 的 C 臂同料）
PER_FAMILY = 10                 # 6 族 × 10 = 60 次
OUT = ROOT / "results" / "qq_p161_replay.json"
R1_HI, R1_LO, R2_BAND = 0.75, 0.50, 0.10


def sample_keys(rec: dict) -> list[str]:
    """每族取 10 条已存记录：按 key 排序后等距取，**不看结果**（避免挑样本）。"""
    out = []
    for name, _tag in M.PAIRS:
        ks = sorted(k for k in rec if k.startswith(name + "|" + COND + "|"))
        if not ks:
            raise SystemExit("存档里没有 %s 的 %s 记录" % (name, COND))
        step = len(ks) / float(PER_FAMILY)
        out += [ks[min(len(ks) - 1, int(round(j * step)))] for j in range(PER_FAMILY)]
    return out


def rebuild(key: str, hums: list[str]) -> str:
    """用主批自己的下标公式与提示词公式重建 prompt（逐字同 stage_judge）。"""
    name, cond, i_s, v_s, order = key.split("|")
    i, v = int(i_s), int(v_s)
    src = json.loads(M.SRC.read_text(encoding="utf-8"))["texts"]
    gen = json.loads(M.GEN_OUT.read_text(encoding="utf-8"))["texts"]
    mach = (src if cond == "simback" else gen).get("%s|%02d" % (name, i), {}).get("new")
    if not mach:
        raise SystemExit("重建失败：主批文本里没有 %s|%02d" % (name, i))
    h = hums[i * M.NCAP + v]
    a, b = (mach, h) if order == "MH" else (h, mach)
    return "【甲】\n%s\n\n【乙】\n%s\n\n%s" % (a.strip(), b.strip(), M.INSTR)


def stage_gen() -> int:
    import program_r53 as P
    old = json.loads(M.JDG_OUT.read_text(encoding="utf-8"))["records"]
    hums = M.human_pool(M.NITEM * M.NCAP)          # 主批那一池（want=600 分支）
    keys = sample_keys(old)
    state = json.loads(OUT.read_text(encoding="utf-8")) if OUT.exists() else {
        "meta": {"model": M.MODEL, "cond": COND, "per_family": PER_FAMILY,
                 "pre_reg": "plans/483b 补记 ACK(3)", "instr": M.INSTR}, "records": {}}
    rec = state["records"]
    for key in keys:
        if key in rec:
            continue
        try:
            raw = P.ask(rebuild(key, hums), model=M.MODEL, cap=16, effort="none")
        except Exception as e:  # noqa: BLE001
            OUT.write_text(json.dumps(state, ensure_ascii=False, indent=1), encoding="utf-8")
            print("!! 调用失败（已存盘，可续跑）：%r" % (e,))
            return 1
        txt = (raw or "").strip()
        pick = next((c for c in "甲乙" if c in txt[:6]), "?")
        o = old[key]
        rec[key] = {"stored_pick": o["pick"], "new_pick": pick, "raw_head": txt[:24],
                    "agree": pick == o["pick"],
                    "stored_correct": o["correct"],
                    "order": key.split("|")[4], "fam": key.split("|")[0]}
    OUT.write_text(json.dumps(state, ensure_ascii=False, indent=1), encoding="utf-8")
    print("完成：总 %d / %d" % (len(rec), len(keys)))
    return 0


def stage_report() -> int:
    d = json.loads(OUT.read_text(encoding="utf-8"))
    rec = d["records"]
    n = len(rec)
    if n < 60:
        print("!! 只有 %d 条，未跑满 60 ⇒ 不出判据" % n)
        return 1
    r1 = sum(1.0 for v in rec.values() if v["agree"]) / n
    acc_old = sum(1.0 for v in rec.values() if v["stored_correct"]) / n
    acc_new = 0.0
    for k, v in rec.items():
        human_is = "乙" if v["order"] == "MH" else "甲"
        acc_new += 1.0 if v["new_pick"] == human_is else 0.0
    acc_new /= n
    verdict = ("判官可复现（则 483b 的 C 臂差距归因于装配不同，K1 作废）" if r1 >= R1_HI else
               "判官层不可复现（八批的绝对 acc 与 Δ 都要加时间稳定性限定，写进 §7）" if r1 < R1_LO else
               "部分复现（中间带，如实写，不定案）")
    d["result"] = {"n": n, "reproduce_rate": round(r1, 4),
                   "acc_stored": round(acc_old, 4), "acc_replay": round(acc_new, 4),
                   "acc_shift": round(acc_new - acc_old, 4),
                   "by_family": {f: round(sum(1.0 for k, v in rec.items() if v["fam"] == f and v["agree"])
                                         / max(1, sum(1 for v in rec.values() if v["fam"] == f)), 3)
                                 for f in sorted({v["fam"] for v in rec.values()})},
                   "verdict": verdict,
                   "rule": "R1 ≥%.2f 可复现 / <%.2f 不可复现；R2 |Δacc| ≤%.2f" % (R1_HI, R1_LO, R2_BAND)}
    OUT.write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding="utf-8")
    print("R1 与 12-08 存档同选：%.3f（n=%d）族层 %s" % (r1, n, d["result"]["by_family"]))
    print("R2 acc 存档 %.3f → 重问 %.3f（位移 %+.3f，带宽 ±%.2f）" % (acc_old, acc_new, acc_new - acc_old, R2_BAND))
    print("⇒ %s" % verdict)
    return 0


if __name__ == "__main__":
    raise SystemExit({"gen": stage_gen, "report": stage_report}[STAGE]())
