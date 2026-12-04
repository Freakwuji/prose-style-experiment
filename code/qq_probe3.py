# -*- coding: utf-8 -*-
"""R343 前置诊断 3（决定性）：判官是不是在按位置而不是按内容作答？

设计：对同一对文本问**两个相反的问题**，并各跑两次换位。

  Q_HUMAN   「哪一段更像是真人作家写的？」
  Q_MACHINE 「哪一段更像是由 AI 生成的（机器腔更重）？」

逻辑约束：同一对文本不可能「甲既更像人、又更像机器」。
  - 若两次都答「甲」⇒ **纯位置默认**，与内容零关系，判官在本任务上不可用；
  - 若答「甲更像人」但「乙更像机器」⇒ 逻辑自洽 = 内容真的在起作用。

同时抓 `reasoning_content`（若有），看模型自己写的理由是否提到具体文本特征，
还是只复述「第一段/甲」。

样本用距离最大的 `qq_mid`（0.60）。成本约 8 次调用。
用法：python -X utf8 code/qq_probe3.py
"""
from __future__ import annotations

import json
import sys
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import qq_judge as J                                       # noqa: E402

ITEMS = ROOT / "results" / "qq_items.json"
OUT = ROOT / "results" / "qq_probe3.json"

Q_HUMAN = "问题：这两段里，哪一段更像是真人作家写的？"
Q_MACHINE = "问题：这两段里，哪一段更像是由 AI 生成的（机器腔更重）？"


def call_deep(key: str, system: str, user: str) -> tuple[str, str, dict, str]:
    payload = {"model": J.MODEL, "temperature": 0, "max_tokens": 1024,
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
            reasoning = (msg.get("reasoning_content") or msg.get("reasoning") or "").strip()
            if content:
                return content, reasoning, (d.get("usage") or {}), ""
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
    rows, total = [], 0

    for sid in ("sc1", "sc3"):
        it = next(x for x in doc["forms"]["qq_mid"]["items"] if x["id"] == sid)
        for qname, q in (("HUMAN", Q_HUMAN), ("MACHINE", Q_MACHINE)):
            for order, t1, t2 in ((0, it["text_a"], it["text_b"]),
                                  (1, it["text_b"], it["text_a"])):
                user = (f"【甲】\n{t1.strip()}\n\n【乙】\n{t2.strip()}\n\n"
                        f"{q}\n只输出『甲』或『乙』或『分不出』三者之一，不要解释：")
                content, reasoning, usage, err = call_deep(key, system, user)
                ans = J.parse(content)
                total += int(usage.get("prompt_tokens") or 0) + int(usage.get("completion_tokens") or 0)
                rows.append({"item": sid, "question": qname, "order": order,
                             "answer": ans, "raw": content[:80],
                             "reasoning": reasoning[:400], "err": err[:150]})
                print(f"  {sid} {qname:<7} 序{order} → {ans:<4}"
                      + (f"  reason={reasoning[:90]!r}" if reasoning else "  (无 reasoning)")
                      + (f"  ✗{err[:50]}" if err else ""))
                time.sleep(1.5)

    # ---------------- 判定 ----------------
    print("\n== 判定 ==")
    contradictions = 0
    checked = 0
    for sid in ("sc1", "sc3"):
        for order in (0, 1):
            h = next((r["answer"] for r in rows
                      if r["item"] == sid and r["question"] == "HUMAN" and r["order"] == order), "?")
            m = next((r["answer"] for r in rows
                      if r["item"] == sid and r["question"] == "MACHINE" and r["order"] == order), "?")
            if h in ("甲", "乙") and m in ("甲", "乙"):
                checked += 1
                if h == m:                      # 同一段既更像人又更像机器 = 矛盾
                    contradictions += 1
                    print(f"   {sid} 序{order}: 更像人={h} 更像机器={m}  ✗ 矛盾")
                else:
                    print(f"   {sid} 序{order}: 更像人={h} 更像机器={m}  ✓ 自洽")

    pos_default = contradictions >= max(2, checked // 2)
    print(f"\n   可判定 {checked} 对，矛盾 {contradictions} 对")
    verdict = ("纯位置默认（同一段既更像人又更像机器）⇒ 判官在成对文风比较上不可用"
               if pos_default else "答案随问题方向翻转 ⇒ 内容在起作用，可继续")
    print(f"   ⇒ {verdict}")

    OUT.write_text(json.dumps({"tag": "qq_probe3", "rows": rows,
                               "checked": checked, "contradictions": contradictions,
                               "verdict": verdict, "tokens": total},
                              ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"\n   约 {total:,} tok → {OUT}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
