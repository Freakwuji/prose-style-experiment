# -*- coding: utf-8 -*-
"""T13 自查（P4）：负对照 + h7 重测信度骨架。

两块：

① **句子随机打乱**的负对照（从 wave1 题包的机器侧派生，固定种子可复现）
   若六轴 + T11 线索确实在量「像不像人」，打乱后的稿子应该**更差**（缺陷更高、线索更多）。
   若打乱稿反而不差，说明这些量对「连贯性」不敏感，评者骂的「不像人」不是它们——
   这与 plans/97 的投影结果同向，值得写进结论。

② **h7 重测信度**（同一人做多套会重复遇到 h7 四组）
   函数 `h7_retest(rows)`：同人、同题型（如 R102 vs 人类）的相邻两次是否选同侧 →
   一致率 + Cohen's κ。数据不足（<10 对）返回 None，票到了能直接算。

用法：
  python -X utf8 code/make_controls.py              # 负对照 + h7 骨架（有票则顺带算）
  python -X utf8 code/make_controls.py --json       # 写 results/controls_shuffle.json
"""
from __future__ import annotations

import argparse
import json
import random
import statistics as st
import sys
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import defect_axes as D          # noqa: E402  六轴
import cue_detect as C           # noqa: E402  T11 线索（C1/C2/C3/C6/C7/C8/C12）

SEED = 20261203
SENT_END = "。！？…"


def machine_side_specs() -> list[dict]:
    """wave1 题包里机器侧的正文（评者真正看到的那一段）。"""
    out = []
    for f in sorted(ROOT.glob("results/eval_specs/pool_v*.json")):
        spec = json.loads(f.read_text(encoding="utf-8-sig"))
        for pr in spec.get("pairs", []):
            a, b = pr.get("a") or {}, pr.get("b") or {}
            if (a.get("arm") == "人类") == (b.get("arm") == "人类"):
                continue
            m = b if a.get("arm") == "人类" else a
            out.append({"id": pr.get("id"), "text": m.get("text", "")})
    return out


def shuffle_sentences(text: str, rng: random.Random) -> str:
    """按句末标点切句后整体打乱顺序（保留句子本身，只破坏顺序/连贯）。"""
    sents, buf = [], ""
    for ch in text:
        buf += ch
        if ch in SENT_END and len(buf) > 1:
            sents.append(buf)
            buf = ""
    if buf.strip():
        sents.append(buf)
    if len(sents) < 3:
        return text
    rng.shuffle(sents)
    return "".join(sents)


def cue_row(t: str) -> dict:
    """cue_detect.score 每条是 {code: {n, den, rate, ex}} → 只取 rate（每千小句/小句占比口径）。"""
    s = C.score(t) or {}
    out = {}
    for k, v in s.items():
        if isinstance(v, dict) and isinstance(v.get("rate"), (int, float)):
            out[k] = float(v["rate"])
    return out


def block_neg_control(texts: list[dict]) -> dict:
    rng = random.Random(SEED)
    rows, changed = [], 0
    for it in texts:
        t = it["text"]
        sh = shuffle_sentences(t, rng)
        if sh == t:
            continue
        changed += 1
        d0, d1 = D.rates(t), D.rates(sh)
        c0, c1 = cue_row(t), cue_row(sh)
        rows.append({"id": it["id"], "axes_orig": d0, "axes_shuf": d1,
                     "cue_orig": c0, "cue_shuf": c1})

    print("== ① 负对照：句子随机打乱（wave1 机器侧 %d 段，seed=%d）" % (len(rows), SEED))
    print("   实际被打乱的稿子 %d/%d 段（其余句子太少，未动）" % (changed, len(texts)))
    print("   判读：打乱稿应当更差。列 = 中位差（打乱 − 原稿），正=打乱后指标升高。")
    print("   %-10s %9s %9s %8s %10s" % ("指标", "原稿中位", "打乱中位", "Δ中位", "打乱更差占比"))
    summary = {}
    for name in D.AXES:
        o = [r["axes_orig"][name] for r in rows if name in r["axes_orig"]]
        s = [r["axes_shuf"][name] for r in rows if name in r["axes_shuf"]]
        if not o or not s:
            continue
        worse = sum(1 for r in rows if r["axes_shuf"].get(name, 0) > r["axes_orig"].get(name, 0)) / len(rows)
        print("   %-10s %9.2f %9.2f %+8.2f %9.0f%%" % (name, st.median(o), st.median(s),
                                                       st.median(s) - st.median(o), 100 * worse))
        summary[name] = {"orig": st.median(o), "shuf": st.median(s),
                         "d": st.median(s) - st.median(o), "worse_frac": round(worse, 3)}

    keys = sorted({k for r in rows for k in r["cue_orig"]})
    print("\n   %-10s %9s %9s %8s %10s" % ("线索", "原稿中位", "打乱中位", "Δ中位", "打乱更差占比"))
    cue_sum = {}
    for name in keys:
        o = [r["cue_orig"].get(name, 0.0) for r in rows]
        s = [r["cue_shuf"].get(name, 0.0) for r in rows]
        worse = sum(1 for a, b in zip(o, s) if b > a) / len(rows)
        print("   %-10s %9.2f %9.2f %+8.2f %9.0f%%" % (name, st.median(o), st.median(s),
                                                       st.median(s) - st.median(o), 100 * worse))
        cue_sum[name] = {"orig": st.median(o), "shuf": st.median(s),
                         "d": st.median(s) - st.median(o), "worse_frac": round(worse, 3)}

    flat = all(abs(v["d"]) < 1e-9 for v in summary.values()) and \
           all(abs(v["d"]) < 1e-9 for v in cue_sum.values())
    if flat:
        print("\n   ⚠ 所有指标 Δ=0：六轴与现有线索都是**顺序不变**的统计量（只数局部句法），")
        print("     句子顺序被打乱后它们一个数字都不动 ⇒ 它们**无法**回答「打乱是否更差」。")
        print("     这正是 C5（语序别扭）/ C9（因果断裂）没有仪器化的直接证据（见 why_lexicon 的 2/2/7）。")
    return {"n": len(rows), "changed": changed, "seed": SEED, "axes": summary, "cues": cue_sum,
            "order_invariant": flat}


def h7_retest(rows: list[dict]):
    """h7 重测信度：同人、同题型（臂对）相邻两次是否选同侧。

    rows: [{uid, arms:(x,y), pick_side:'人类'|'机器', seq:int}]
    返回 {"pairs":n,"agree":a,"kappa":k} 或 None（<10 对，或只有单侧）。
    """
    by = defaultdict(list)
    for r in rows:
        by[(r["uid"], tuple(sorted(r["arms"])))].append(r)
    pairs, agree = [], 0
    for lst in by.values():
        lst.sort(key=lambda x: x["seq"])
        for a, b in zip(lst, lst[1:]):
            pairs.append((a["pick_side"], b["pick_side"]))
    if len(pairs) < 10:
        return None
    n = len(pairs)
    agree = sum(1 for a, b in pairs if a == b)
    p = agree / n
    ph = sum(1 for a, _ in pairs if a == "人类") / n
    pe = ph * ph + (1 - ph) * (1 - ph)
    kappa = (p - pe) / (1 - pe) if pe < 1 else 0.0
    return {"pairs": n, "agree": agree, "rate": round(p, 3), "kappa": round(kappa, 3)}


def load_h7_rows() -> list[dict]:
    from make_board import rows_of
    from h6_summary import resolve
    try:
        rows = rows_of("select uid,item,pick,ord from eval_answers where item like 'h%' order by id")
    except Exception:
        return []
    keys = {}
    for kd, pat in (("eval_keys_v3", "pool3_v*.json"), ("eval_keys", "pool_v*.json"),
                    ("eval_keys_v2", "pool2_v*.json")):
        for f in (ROOT / "results" / kd).glob(pat):
            keys.update(json.loads(f.read_text(encoding="utf-8")))
    out, seq = [], Counter()
    for r in rows:
        arm = keys.get(r["item"]) or {}
        if len(arm) != 2 or "人类" not in arm.values():
            continue
        try:
            a = resolve(keys, r["item"], (r.get("pick") or "").strip(), int(r.get("ord") or 0))
        except Exception:
            continue
        side = "人类" if a == "人类" else "机器"
        u = r.get("uid") or "?"
        seq[u] += 1
        out.append({"uid": u, "arms": tuple(arm.values()), "pick_side": side, "seq": seq[u]})
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()

    texts = machine_side_specs()
    res = block_neg_control(texts) if texts else {"n": 0}

    rows = load_h7_rows()
    retest = h7_retest(rows)
    print("\n== ② h7 重测信度（同人同题型相邻两次一致率 + Cohen κ）")
    if retest is None:
        print("   可用配对不足 10（当前 %d 条 h7 票）→ 返回 None，票到了自动可算" % len(rows))
    else:
        print("   配对 %d 条，一致 %d，一致率 %.1f%%，κ = %.3f"
              % (retest["pairs"], retest["agree"], 100 * retest["rate"], retest["kappa"]))
    print("   口径：κ 用边际概率算期望一致；同人同题型相邻两次 = 一轮内或跨轮重复遇到同一臂对。")

    if a.json:
        p = ROOT / "results" / "controls_shuffle.json"
        p.write_text(json.dumps({"shuffle": res, "h7_retest": retest}, ensure_ascii=False, indent=1),
                     encoding="utf-8")
        print("\n→ results/controls_shuffle.json")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
