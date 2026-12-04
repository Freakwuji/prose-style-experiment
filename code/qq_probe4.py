# -*- coding: utf-8 -*-
"""R343 前置诊断 4：用「分别打分」替代「强制二选一」，能否消除首段偏好？

诊断 1–3 已确认：强制二选一有硬性首段偏好（FLIP 换位 3/3 恒选甲；
同一段既被判「更像人」又被判「更像机器」，4 对里 2 对自相矛盾）。
但 reasoning_content 显示判官**确实在分析文本**，只是结论随位置漂移。

假设：把「选一个」换成「两段各打一个分」，位置偏好对该数字的影响会小得多，
因为模型不需要在甲/乙之间做互斥选择。

问法（同一对文本仍一起呈现，保留配对控制）：
    请分别给甲、乙两段打一个 0–10 分，表示「有多像真人作家写的」
    （10 = 最像真人，0 = 最像机器生成）。只按格式输出：甲=X 乙=Y

判据（诊断用）：
    对每对文本跑两次换位，看**同一 arm 是否始终得分更高**（same_arm）。
    若 same_arm ≥2/3 ⇒ 打分法恢复了内容敏感性，正式实验改用打分法；
    若仍 ≤1/3 ⇒ 判官在本任务上不可用，阶段A 判为「仪器故障」而非「指标脱钩」。

成本约 6–8 次调用。用法：python -X utf8 code/qq_probe4.py [--form qq_mid]
"""
from __future__ import annotations

import json
import re
import sys
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import qq_judge as J                                       # noqa: E402

ITEMS = ROOT / "results" / "qq_items.json"

INSTR = ("问题：请分别给甲、乙两段各打一个 0–10 分，表示「有多像真人作家写的」"
         "（10 = 最像真人写的，0 = 最像机器生成的）。\n"
         "只按这个格式输出：甲=X 乙=Y")


def parse_scores(raw: str) -> tuple[float, float, str]:
    """从回答里抽出甲、乙两个分数。顺序无关。"""
    a = re.search(r"甲\s*[=＝:：]\s*(\d+(?:\.\d+)?)", raw)
    b = re.search(r"乙\s*[=＝:：]\s*(\d+(?:\.\d+)?)", raw)
    if not (a and b):
        nums = re.findall(r"(\d+(?:\.\d+)?)", raw)
        if len(nums) >= 2:
            return float(nums[0]), float(nums[1]), raw[:80]
        return float("nan"), float("nan"), raw[:80]
    return float(a.group(1)), float(b.group(1)), raw[:80]


def call_score(key: str, system: str, user: str) -> tuple[str, str, dict, str]:
    payload = {"model": J.MODEL, "temperature": 0, "max_tokens": 512,
               "messages": [{"role": "system", "content": system},
                            {"role": "user", "content": user}]}
    body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    last = ""
    for k in range(4):
        try:
            req = urllib.request.Request(
                J.API, data=body,
                headers={"Authorization": f"Bearer {key}",
                         "Content-Type": "application/json; charset=utf-8"})
            with urllib.request.urlopen(req, timeout=300) as r:
                d = json.loads(r.read().decode("utf-8"))
            msg = d["choices"][0]["message"]
            content = (msg.get("content") or "").strip()
            reasoning = (msg.get("reasoning_content") or "").strip()
            if content:
                return content, reasoning, (d.get("usage") or {}), ""
            last = "empty_content"
        except Exception as e:                        # noqa: BLE001
            last = f"{type(e).__name__}: {e}"
            time.sleep(65.0 if "429" in str(e) else 4.0 * (k + 1))
    return "", "", {}, last


def main() -> int:
    argv = sys.argv[1:]
    form = "qq_mid"
    if "--form" in argv:
        i = argv.index("--form")
        form = argv[i + 1] if i + 1 < len(argv) else "qq_mid"

    key = J.cred("WHU_ACTIVITY_API_KEY")
    if not key:
        print("!! 没有 WHU_ACTIVITY_API_KEY")
        return 3
    doc = json.loads(ITEMS.read_text(encoding="utf-8"))
    system = J.PERSONAS["pe1"][1]
    rows, total, same_arm_n = [], 0, 0

    print(f"== 打分法换位测试（form={form}）==")
    for sid in ("sc1", "sc3", "sc6"):
        it = next(x for x in doc["forms"][form]["items"] if x["id"] == sid)
        got = []
        for order, t1, t2 in ((0, it["text_a"], it["text_b"]),
                              (1, it["text_b"], it["text_a"])):
            user = (f"【甲】\n{t1.strip()}\n\n【乙】\n{t2.strip()}\n\n{INSTR}")
            content, reasoning, usage, err = call_score(key, system, user)
            total += int(usage.get("prompt_tokens") or 0) + int(usage.get("completion_tokens") or 0)
            s1, s2, raw = parse_scores(content)
            got.append({"order": order, "s1": s1, "s2": s2, "raw": raw,
                        "reasoning": reasoning[:200], "err": err[:120]})
            print(f"   {sid} 序{order} → 甲={s1} 乙={s2}  raw={raw!r}"
                  + (f"  ✗{err[:50]}" if err else ""))
            time.sleep(1.5)

        # a 的分数：序0 时 a=甲，序1 时 a=乙
        a0, b0 = got[0]["s1"], got[0]["s2"]
        b1, a1 = got[1]["s1"], got[1]["s2"]
        if all(not (v != v) for v in (a0, a1)):
            same = (a0 > b0) == (a1 > b1)
            same_arm_n += int(same)
            print(f"   → a 分 {a0}/{a1}，b 分 {b0}/{b1} ⇒ same_arm={same}")
        rows.append({"item": sid, "a_scores": [a0, a1], "b_scores": [b0, b1],
                     "raw": [g["raw"] for g in got],
                     "reasoning": [g["reasoning"] for g in got]})

    print(f"\n== 判定 ==")
    print(f"   same_arm {same_arm_n}/3")
    ok = same_arm_n >= 2
    print("   ⇒ " + ("打分法恢复内容敏感性，正式实验改用打分法"
                     if ok else "打分法仍无内容敏感性 ⇒ 判官在本任务上不可用（仪器故障，非指标脱钩）"))

    OUT = ROOT / "results" / f"qq_probe4_{form}.json"
    OUT.write_text(json.dumps({"tag": "qq_probe4", "form": form, "rows": rows,
                               "same_arm": same_arm_n, "usable": ok,
                               "tokens": total}, ensure_ascii=False, indent=1),
                   encoding="utf-8")
    print(f"\n   约 {total:,} tok → {OUT}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
