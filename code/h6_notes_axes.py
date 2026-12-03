# -*- coding: utf-8 -*-
"""人类划线处 vs 同文其它地方：现有轴能不能把「人标出来的地方」区分出来？

## 为什么要做
`plans/73` 的结论是「仪器与人评的分歧不在带，在轴」。要验证这句话，最直接的办法是：
拿 h6 那 6 条**人类亲手划的**点评（带位置 + 理由），看它们所在的局部文本
在现有轴上是否真的比同文别处更「机器」。

## 做法
1. 从 `eval_annotations`（tag=h6）取 6 条：uid / item / side(甲乙) / start_off / end_off / comment；
2. 复现页面的确定性映射 `flip = FNV1a(uid+'s'+i) % 2`（i 为 spec 里的序号）→ 甲=flip?b:a；
3. 对该侧原文取 `[start-220, end+220]` 的窗口，算：严格/宽顶针、助词省略、无主占比、H 带在带根数；
4. 与**同一篇文本**的对应值比较（同文对照，避开跨文本差异）。

用法：python -X utf8 code/h6_notes_axes.py [--json results/h6_notes_axes.json]
"""
from __future__ import annotations

import argparse
import json
import statistics as st
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import gate_axes as G                        # noqa: E402
import probe_defects as PD                   # noqa: E402
from probe_anad_strict import rate_strict    # noqa: E402

SPEC = ROOT / "results" / "eval_specs" / "h6.json"
KEYS = ROOT / "results" / "eval_keys" / "h6.json"
NOTES = ROOT / "results" / "h6_notes.json"
GATE = json.loads((ROOT / "results" / "gate.json").read_text(encoding="utf-8"))
H = GATE["bands"]["H"]["stats"]
CJK = G.CJK


def fnv(s: str) -> int:
    """与页面 JS 的 hash() 一致：FNV-1a 32 位，按 UTF-16 码元。"""
    h = 2166136261
    for ch in s:
        h ^= ord(ch)
        h = (h * 16777619) & 0xFFFFFFFF
    return h


def side_names(uid: str, item_ids: list[str]) -> dict[str, dict[str, str]]:
    """每个 uid 每题：甲/乙 分别对应 spec 的 a/b。"""
    out = {}
    for uid_ in {uid}:
        m = {}
        for i, pid in enumerate(item_ids):
            f = fnv(uid_ + "s" + str(i)) % 2
            m[pid] = {"甲": "b" if f else "a", "乙": "a" if f else "b"}
        out[uid_] = m
    return out


def measures(t: str) -> dict:
    ax = G.axes(t) or {}
    out = [k for k in G.ALL_AXES if k in ax and not (H[k]["p10"] <= ax[k] <= H[k]["p90"])]
    m = PD.measure(t)
    return {"n": m["hanzi"], "strict": round(rate_strict(t), 2),
            "wide": round(m["anad_per1k"], 2), "e": round(m["e_per1k"], 2),
            "s_ratio": round(100 * m["s_ratio"], 1),
            "in13": len(G.ALL_AXES) - len(out)}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--json", default="results/h6_notes_axes.json")
    a = ap.parse_args()

    spec = json.loads(SPEC.read_text(encoding="utf-8"))
    keys = json.loads(KEYS.read_text(encoding="utf-8"))
    notes = json.loads(NOTES.read_text(encoding="utf-8"))
    ids = [p["id"] for p in spec["pairs"]]
    texts = {p["id"]: {s: p[s]["text"] if "text" in p[s] else
                       (ROOT / p[s]["file"]).read_text(encoding="utf-8", errors="replace")
                       for s in ("a", "b")} for p in spec["pairs"]}

    rows = []
    print("%-3s %-4s %-3s %-8s %s" % ("组", "甲/乙", "臂", "局部窗口", "理由"))
    for n in notes:
        uid, pid, side = n["uid"], n["item"], n["side"]
        flip = fnv(uid + "s" + str(ids.index(pid))) % 2
        s = ("b" if flip else "a") if side == "甲" else ("a" if flip else "b")
        full = texts[pid][s]
        lo = max(0, int(n["start_off"]) - 220)
        hi = min(len(full), int(n["end_off"]) + 220)
        win = full[lo:hi]
        if len(CJK.findall(win)) < 120:
            print("%-3s %-4s %-3s 窗口太短，跳过" % (pid, side, keys[pid][s]))
            continue
        mw, mf = measures(win), measures(full)
        rows.append({"item": pid, "side": side, "arm": keys[pid][s], "window": mw,
                     "full": mf, "comment": (n.get("comment") or "")[:60],
                     "sent": (n.get("sent_text") or "")[:60]})
        print("%-3s %-4s %-3s 顶针 %.2f/%.2f  助词 %.2f/%.2f  无主 %.1f%%/%.1f%%  在带 %d/%d  %s" % (
            pid, side, keys[pid][s], mw["strict"], mf["strict"], mw["e"], mf["e"],
            mw["s_ratio"], mf["s_ratio"], mw["in13"], mf["in13"], rows[-1]["comment"][:24]))

    if not rows:
        print("没有可用样本")
        return 1

    print("\n方向统计（局部 vs 同文整体）：")
    for key, label, up_bad in (("strict", "严格顶针", True), ("wide", "宽顶针", True),
                               ("e", "助词省略", True), ("s_ratio", "无主占比", True),
                               ("in13", "H 带在带根数", False)):
        hi = sum(1 for r in rows if r["window"][key] > r["full"][key])
        lo = sum(1 for r in rows if r["window"][key] < r["full"][key])
        same = len(rows) - hi - lo
        expect = "越高越机器" if up_bad else "越低越机器"
        verdict = "✅ 与人类标注一致" if (hi > lo if up_bad else lo > hi) else "❌ 反向或打平"
        print("  %-12s 局部更高 %d / 更低 %d / 相同 %d（%s）→ %s" % (label, hi, lo, same, expect, verdict))

    agree = sum(1 for r in rows if r["window"]["strict"] > r["full"]["strict"])
    print("\n严格顶针：6 处里 %d 处局部高于全文均值（人类点名的现象之一就是这个）" % agree)
    print("均值：局部 %.2f vs 全文 %.2f" % (
        st.mean([r["window"]["strict"] for r in rows]), st.mean([r["full"]["strict"] for r in rows])))

    (ROOT / a.json).write_text(json.dumps({"rows": rows}, ensure_ascii=False, indent=1), encoding="utf-8")
    print("\n→ %s" % a.json)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
