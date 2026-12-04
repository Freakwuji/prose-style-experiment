# -*- coding: utf-8 -*-
"""R344 判官改进：地基化提示词（先引用具体细节再打分）能否压低位置偏置？

背景（`plans/208` §4.4）：双向打分在 qq_mid 上的换位一致性只有 6/17（35%），
位置偏置 65.7 pp；qq_nq 更是 0/18、100 pp。判官的分数大半由「第几段」决定。

假设：位置偏置来自「没有可锚定的具体证据就按位置给分」。
若强制它**先各自摘出一处具体细节**（或先各写一句评价），再给分，
它就有了与位置无关的锚点，换位一致性应上升。

两个变体，各跑 qq_mid 的 sc1/sc3/sc6 × 两个顺序 = 6 次，共 12 次：

  GROUND  「先分别从甲、乙各摘出 1 处最能体现写法的具体细节（各 ≤20 字），
           再各打 0–10 分」
  EVAL    「先各写一句话评价甲、乙，再各打 0–10 分」

判据（与 `plans/208` 4.4 的基线 6/17 = 35% 对照）：
  GROUND 的换位一致性 ≥ 70%（即 2/3 的 item 双向同向）且位置偏置 ≤ 30 pp
  ⇒ 视为「地基化有效」，阶段A 用该提示词重跑。
  否则 ⇒ 判官在本任务上不可修复，转阶段B 真人。

成本约 12 次调用。用法：python -X utf8 code/qq_probe5.py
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
OUT = ROOT / "results" / "qq_probe5.json"
FORM = "qq_mid"

VARIANTS = {
    "GROUND": ("问题：请先分别从甲、乙两段各摘出一处最能体现写法的具体细节"
               "（每处不超过 20 字，直接引原文片段），"
               "再分别给甲、乙各打一个 0–10 分，表示「有多像真人作家写的」"
               "（10 = 最像真人，0 = 最像机器生成）。\n"
               "只按这个格式输出：\n甲细节=…\n乙细节=…\n甲=X 乙=Y"),
    "EVAL": ("问题：请先各写一句话评价甲、乙两段（≤30 字），"
             "再分别给甲、乙各打一个 0–10 分，表示「有多像真人作家写的」"
             "（10 = 最像真人，0 = 最像机器生成）。\n"
             "只按这个格式输出：\n甲评=…\n乙评=…\n甲=X 乙=Y"),
}


def parse_scores(raw: str) -> tuple[float, float]:
    a = re.search(r"甲\s*[=＝:：]\s*(\d+(?:\.\d+)?)\s*$", raw or "", re.M)
    b = re.search(r"乙\s*[=＝:：]\s*(\d+(?:\.\d+)?)\s*$", raw or "", re.M)
    if a and b:
        return float(a.group(1)), float(b.group(1))
    return J.parse_scores(raw)


def call(key: str, system: str, user: str) -> tuple[str, str, dict, str]:
    payload = {"model": J.MODEL, "temperature": 0, "max_tokens": 700,
               "messages": [{"role": "system", "content": system},
                            {"role": "user", "content": user}]}
    body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    last = ""
    for k in range(5):
        try:
            req = urllib.request.Request(
                J.API, data=body,
                headers={"Authorization": f"Bearer {key}",
                         "Content-Type": "application/json; charset=utf-8"})
            with urllib.request.urlopen(req, timeout=300) as r:
                d = json.loads(r.read().decode("utf-8"))
            msg = d["choices"][0]["message"]
            content = (msg.get("content") or "").strip()
            if content:
                return content, (msg.get("reasoning_content") or ""), (d.get("usage") or {}), ""
            last = "empty_content"
        except Exception as e:                        # noqa: BLE001
            last = f"{type(e).__name__}: {e}"
            time.sleep(65.0 if "429" in str(e) else 4.0 * (k + 1))
    return "", "", {}, last


def main() -> int:
    key = J.cred("WHU_ACTIVITY_API_KEY")
    if not key:
        print("!! 没有 WHU_ACTIVITY_API_KEY")
        return 3
    doc = json.loads(ITEMS.read_text(encoding="utf-8"))
    system = J.PERSONAS["pe1"][1]
    out, total = [], 0

    for vname, instr in VARIANTS.items():
        print(f"\n== 变体 {vname}（q <-> mid）==")
        flips = []
        for sid in ("sc1", "sc3", "sc6"):
            it = next(x for x in doc["forms"][FORM]["items"] if x["id"] == sid)
            got = []
            for order, t1, t2 in ((0, it["text_a"], it["text_b"]),
                                  (1, it["text_b"], it["text_a"])):
                user = f"【甲】\n{t1.strip()}\n\n【乙】\n{t2.strip()}\n\n{instr}"
                content, reasoning, usage, err = call(key, system, user)
                total += int(usage.get("prompt_tokens") or 0) + int(usage.get("completion_tokens") or 0)
                sl, sr = parse_scores(content)
                got.append({"order": order, "sl": sl, "sr": sr,
                            "raw": content[:160], "err": err[:120]})
                print(f"   {sid} 序{order} → 甲={sl} 乙={sr}"
                      + (f"  ✗{err[:50]}" if err else ""))
                time.sleep(1.5)
            # a 的分数
            a0, b0 = got[0]["sl"], got[0]["sr"]
            b1, a1 = got[1]["sl"], got[1]["sr"]
            ok = all(v == v for v in (a0, a1, b0, b1))
            same = bool(ok and ((a0 > b0) == (a1 > b1)))
            flips.append({"item": sid, "a": [a0, a1], "b": [b0, b1],
                          "same_arm": same, "ok": ok,
                          "raw": [g["raw"] for g in got]})
            print(f"   → a {a0}/{a1} ｜ b {b0}/{b1} ⇒ same_arm={same}")
        n_ok = sum(1 for f in flips if f["ok"])
        same_n = sum(1 for f in flips if f["same_arm"])
        # 位置偏置：a 在甲位的平均胜率 vs 在乙位
        pos0 = [1.0 if f["a"][0] > f["b"][0] else 0.0 for f in flips if f["ok"]]
        pos1 = [1.0 if f["a"][1] > f["b"][1] else 0.0 for f in flips if f["ok"]]
        w0 = sum(pos0) / len(pos0) if pos0 else float("nan")
        w1 = sum(pos1) / len(pos1) if pos1 else float("nan")
        gap = abs(w0 - w1) * 100
        print(f"   → 换位一致性 {same_n}/{n_ok} ｜ 位置偏置 {gap:.1f}pp")
        out.append({"variant": vname, "flips": flips,
                    "same_arm": same_n, "n_ok": n_ok, "pos_gap_pp": round(gap, 1)})

    print("\n== 判定（基线：v2 打分在 qq_mid 上 6/17=35%、位置偏置 65.7pp）==")
    for o in out:
        rate = o["same_arm"] / o["n_ok"] if o["n_ok"] else 0
        good = rate >= 2 / 3 and o["pos_gap_pp"] <= 30
        print(f"   {o['variant']:<7} 一致 {o['same_arm']}/{o['n_ok']}（{rate:.0%}）｜ "
              f"偏置 {o['pos_gap_pp']}pp ⇒ {'有效' if good else '无效'}")

    OUT.write_text(json.dumps({"tag": "qq_probe5", "form": FORM, "variants": out,
                               "tokens": total}, ensure_ascii=False, indent=1),
                   encoding="utf-8")
    print(f"\n   约 {total:,} tok → {OUT}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
