# -*- coding: utf-8 -*-
"""第 16 道闸：聚合批次的**记录守恒**。

    python -X utf8 code/qq_agg_guard.py
    python -X utf8 code/qq_agg_guard.py --list

为什么需要这道闸（不是假想问题）：`qq_recompute_all` 合并 P153/P154/P155 时曾用
`merged.update(r)` 把三批塞进同一个 dict，而三批的记录键**完全同名**
（`A|lean6|00|0|MH`…）⇒ 后一批静默覆盖前一批，7200 条被算成 4800 条，
三批合并的双向 CI 因此偏窄（旧 `[+0.0563,+0.1308]`／半宽 0.0373，
正确 `[+0.0525,+0.1340]`／半宽 0.0407）。**数值闸抓不到它**：点估计一致、方向一致、
区间仍不含 0，唯一破口是「区间实际由少于声称的条数算出」。

所以本闸不看文档，直接**用命名空间合并重算双向 CI**，再与权威逐位比对：
1. **条数守恒**：聚合项 `n_call` == 成员批次记录条数之和；
2. **双向 CI 可复算**：以「批次序号 + 原键」为命名空间合并后重跑 `twoway`，
   结果必须与 `ci_canonical` 的 `ci_twoway` / `hw_twoway` 逐位相同（1e-9）；
3. **键冲突只告警不判错**：同名键是**事实**（三批刺激同一批文本），
   只要聚合时加了命名空间就无损失——它的作用是提示上游「这里必须加前缀」。
"""
from __future__ import annotations

import json
import sys
from itertools import combinations
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "code"))

CANON = ROOT / "results" / "ci_canonical.json"

# 批次 → (记录文件, 处理臂, 对照臂)；与 qq_recompute_all.BATCHES 同源
BATCHES = {
    "P153": ("qq_p153_rank5.json", "nosim", "lean6"),
    "P154": ("qq_p154_items20.json", "nosim", "lean6"),
    "P155": ("qq_p155_xauthor.json", "nosim", "lean6"),
    "P158": ("qq_p158_abs.json", "sim", "lean6"),
    "P159": ("qq_p159_abs.json", "simback", "nosim"),
    "P161": ("qq_p161_abs.json", "simoff", "simback"),
    "P162": ("qq_p162_abs.json", "simlen", "simoff"),
    "P163": ("qq_p163_abs.json", "orphan", "simlen"),
}


def load(name: str) -> dict:
    rel = BATCHES[name][0]
    d = json.loads((ROOT / "results" / rel).read_text(encoding="utf-8"))
    return d["records"] if "records" in d else d


def main() -> int:
    from qq_recompute_all import twoway          # 同一个实现，不另写一套

    canon = json.loads(CANON.read_text(encoding="utf-8"))
    aggs = {k: v for k, v in canon.items()
            if isinstance(v, dict) and isinstance(v.get("batches"), list)}
    if "--list" in sys.argv[1:]:
        print("聚合项 %d 个：%s" % (len(aggs), ", ".join(sorted(aggs))))
        for k in sorted(aggs):
            v = aggs[k]
            print("  %-8s batches=%s n_call=%s delta=%s ci_two=%s"
                  % (k, v["batches"], v.get("n_call"), v.get("delta"), v.get("ci_twoway")))
        return 0

    fails, warns = 0, 0
    print("聚合项 %d 个" % len(aggs))
    cache: dict = {}
    for key in sorted(aggs):
        agg = aggs[key]
        members = [b for b in agg["batches"] if b in BATCHES]
        if len(members) != len(agg["batches"]):
            print("  ⚠️ %s 有未登记批次：%s（跳过）" % (key, set(agg["batches"]) - set(members)))
            warns += 1
            continue
        for b in members:
            if b not in cache:
                cache[b] = load(b)
        recs = [cache[b] for b in members]

        # 1) 条数守恒
        n_sum, n_claim = sum(len(r) for r in recs), int(agg.get("n_call") or 0)
        ok_count = n_sum == n_claim

        # 2) 命名空间合并后重算双向 CI（这才是「记录没被吞掉」的证据）
        merged = {}
        for bi, r in enumerate(recs):
            for k, v in r.items():
                merged["%d|%s" % (bi, k)] = v
        treat, ctrl = BATCHES[members[0]][1], BATCHES[members[0]][2]
        for b in members[1:]:                       # 聚合项要求各批同臂
            if (BATCHES[b][1], BATCHES[b][2]) != (treat, ctrl):
                print("  ⚠️ %s 成员臂不一致（%s vs %s）：%s" % (key, b, treat, ctrl, BATCHES[b][:3]))
                warns += 1
        tt = twoway(merged, treat, ctrl)
        ok_ci = (tt["ci"] == list(agg.get("ci_twoway") or []) and
                 abs(tt["half_width"] - float(agg.get("hw_twoway") or 0)) < 1e-9)
        ok_merge = len(merged) == n_sum             # 命名空间后条数不得减少

        # 3) 键冲突：告警
        clashes = []
        for a, b in combinations(range(len(recs)), 2):
            inter = set(recs[a]) & set(recs[b])
            if inter:
                clashes.append("%s∩%s=%d" % (members[a], members[b], len(inter)))

        tag = "PASS" if (ok_count and ok_ci and ok_merge) else "FAIL"
        fails += tag == "FAIL"
        print("  %s %-8s 成员 %s｜条数 %d/%d｜合并后 %d｜键冲突 %d｜双向复算 %s vs 权威 %s"
              % (tag, key, "+".join(members), n_sum, n_claim, len(merged), len(clashes),
                 tt["ci"], agg.get("ci_twoway")))
        if clashes:
            print("      ℹ️ 同名键（必须加批次前缀，否则静默覆盖）：%s" % ", ".join(clashes[:3]))

    print("闸门：%s" % ("✅ 聚合项记录守恒" if not fails
                        else "❌ %d 个聚合项记录不守恒" % fails))
    return 0 if not fails else 1


if __name__ == "__main__":
    raise SystemExit(main())
