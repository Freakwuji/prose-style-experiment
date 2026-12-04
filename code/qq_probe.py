# -*- coding: utf-8 -*-
"""R343 阶段A 前置诊断：判官到底在判，还是在默认选第一段？

试点 6/6 全答「甲」——这可能是位置默认，也可能是真偏好，必须分开。
三个互相独立的探针：

  AA    同一段文字同时放在甲乙两侧（内容完全一样，任何「更像真人」的判断
        都应该落到 50/50 或「分不出」）。全选甲/全选乙 = 纯位置默认。
  FLIP  同一对文本跑两次，甲乙互换。若答案恒为「甲」，说明读的是位置不是内容；
        若答案跟着内容走（两次都指向同一个 arm），说明在判。
  LABEL  换成 A/B、第一段/第二段 标签，看默认是否随标签变。

判据（诊断用，不参与正式判定）：
  AA 同一标签被选 ≥2/3  ⇒ 位置默认成立，正式实验必须做双向抵消；
  FLIP 两次指向同一 arm ⇒ 内容有信号；两次都选首位 ⇒ 位置主导。

成本：约 11 次调用（≈3 万 token）。用法：python -X utf8 code/qq_probe.py
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import qq_judge as J                                       # noqa: E402

ITEMS = ROOT / "results" / "qq_items.json"
OUT = ROOT / "results" / "qq_probe.json"


def prompt_labels(t1: str, t2: str, l1: str, l2: str, q: str) -> str:
    return (f"【{l1}】\n{t1.strip()}\n\n【{l2}】\n{t2.strip()}\n\n"
            f"{q}\n只输出『{l1}』或『{l2}』或『分不出』三者之一，不要解释：")


def ask(key: str, system: str, user: str) -> dict:
    content, usage, err = J.call(key, system, user)
    return {"raw": (content or "")[:60], "usage": usage, "err": (err or "")[:200],
            "content": content}


def norm_choice(raw: str, l1: str, l2: str) -> str:
    """把回答折算成 L1 / L2 / 分不出 / ?。"""
    t = (raw or "").strip()
    if not t:
        return "?"
    for w in J._ABSTAIN:
        if w in t:
            return "分不出"
    if l1 and l1 in t:
        return l1
    if l2 and l2 in t:
        return l2
    return "?"


def main() -> int:
    key = J.cred("WHU_ACTIVITY_API_KEY")
    if not key:
        print("!! 没有 WHU_ACTIVITY_API_KEY")
        return 3
    doc = json.loads(ITEMS.read_text(encoding="utf-8"))
    recs = []

    def run(tag: str, persona: str, t1: str, t2: str, l1: str, l2: str,
            question: str = J.QUESTION.split("\n")[0]) -> dict:
        system = J.PERSONAS[persona][1]
        user = prompt_labels(t1, t2, l1, l2, question)
        got = ask(key, system, user)
        choice = norm_choice(got["content"], l1, l2)
        r = {"probe": tag, "persona": persona, "labels": [l1, l2],
             "choice": choice, "raw": got["raw"], "err": got["err"],
             "tok": got["usage"].get("prompt_tokens")}
        recs.append(r)
        print(f"  [{tag:<6}] {persona} {l1}/{l2} → {choice:<4} raw={got['raw']!r} tok={r['tok']}")
        return r

    # ---------------- AA：同文两侧 ----------------
    print("== AA 对照（甲乙两侧同一段文字）==")
    t_q1 = doc["forms"]["qq_nq"]["items"][0]["text_a"]
    qa = doc["forms"]["qq_nq"]["items"][0]["text_b"]
    # 只取一段（sc1 的 q 侧文本）
    t_aa = t_q1 if doc["forms"]["qq_nq"]["items"][0]["a"] == "q" else qa
    aa = [run("AA-甲乙", p, t_aa, t_aa, "甲", "乙") for p in ("pe1", "pe2", "pe3")]
    run("AA-AB", "pe1", t_aa, t_aa, "A", "B")
    run("AA-序", "pe1", t_aa, t_aa, "第一段", "第二段")

    # ---------------- FLIP：同一对换位 ----------------
    print("\n== FLIP 对照（同对文本，甲乙互换）==")
    flips = []
    for sid in ("sc1", "sc3", "sc6"):
        it = next(x for x in doc["forms"]["qq_nq"]["items"] if x["id"] == sid)
        # 标签位置固定为 甲/乙，只交换内容：这才是纯位置检验
        # 第一遍：a 在甲位
        r1 = run("FLIP+" + sid, "pe1", it["text_a"], it["text_b"], "甲", "乙")
        # 第二遍：b 在甲位（a 退到乙位）
        r2 = run("FLIP-" + sid, "pe1", it["text_b"], it["text_a"], "甲", "乙")
        chose_a = [r1["choice"] == "甲", r2["choice"] == "乙"]
        flips.append({"item": sid, "first_choice": r1["choice"],
                      "second_choice": r2["choice"],
                      "chose_a": chose_a,
                      "same_arm": chose_a[0] == chose_a[1],
                      "always_first": (r1["choice"] == "甲" and r2["choice"] == "甲")})

    # ---------------- 汇总 ----------------
    aa_deg = [r for r in recs if r["probe"].startswith("AA-甲乙")]
    first = ["甲", "A", "第一段"]
    aa_first = sum(1 for r in aa_deg if r["choice"] == first[0])
    aa_pick_first_total = sum(1 for r in recs if r["probe"].startswith("AA") and r["choice"] in first)

    flip_same_arm = sum(1 for f in flips if f["same_arm"])
    flip_always_first = sum(1 for f in flips if f["always_first"])

    print("\n== 诊断结论 ==")
    print(f"   AA（甲乙，3 persona）：选甲 {aa_first}/{len(aa_deg)}")
    print(f"   AA（含 A/B、第一段/第二段）：选首位 {aa_pick_first_total}/{sum(1 for r in recs if r['probe'].startswith('AA'))}")
    print(f"   FLIP：两遍指向同一 arm {flip_same_arm}/{len(flips)}；"
          f"恒选首位（甲→乙）{flip_always_first}/{len(flips)}")

    verdict = []
    if aa_first >= 2:
        verdict.append("位置默认成立：同文两侧仍偏首位 ⇒ 正式实验必须 AB+BA 双向抵消")
    if flip_always_first >= 2:
        verdict.append("FLIP 恒选首位 ⇒ 判官读的是位置不是内容，单向结果不可用")
    if flip_same_arm >= 2:
        verdict.append("FLIP 两次指向同一 arm ⇒ 内容仍有信号，双向平均可用")
    if not verdict:
        verdict.append("未见明显位置默认，按原单向协议可继续（但 AA 仍需如实报告）")
    for v in verdict:
        print("   ⇒ " + v)

    doc_out = {"tag": "qq_probe", "aa": [r for r in recs if r["probe"].startswith("AA")],
               "flip": flips, "verdict": verdict,
               "aa_first": aa_first, "flip_always_first": flip_always_first,
               "flip_same_arm": flip_same_arm,
               "tokens": sum(r["tok"] or 0 for r in recs)}
    OUT.write_text(json.dumps(doc_out, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"\n   共 {len(recs)} 次调用，input {doc_out['tokens']:,} tok → {OUT}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
