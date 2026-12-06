# -*- coding: utf-8 -*-
"""分句数/句能被指令控制吗？（`plans/365` 预注册的执行脚本，零调用）

用 `a_no*` 六臂消融组：基准配方 w/ oneclause，各臂去掉一个片段。
主判据（`plans/365` §三）：Δ = mean(F1|含 oneclause 的 5 臂) − F1(a_noone)；
  Δ<0 且 |Δ|>MDE ⇒ oneclause 降低了分句数（可被指令控制）；|Δ|≤MDE ⇒ 未能证明有响应。

前置核对（§五 第 3 条）：六臂的场景与骨架必须一致，否则整体作废。

用法：python -X utf8 code/qa_oneclause_check.py
"""
from __future__ import annotations

import json
import math
import re
import statistics as st
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import cohesion as K  # noqa: E402

BASE = "dense,charhook,nosim,nobare,nb2,oneclause,short2"
ARMS = {"a_nodense": "dense", "a_nohook": "charhook", "a_nonb2": "nb2",
        "a_nonobare": "nobare", "a_noone": "oneclause", "a_nosim": "nosim"}
CL = re.compile(r"[，、；]")


def f1(text: str):
    ss = K.split_sents(text)
    if len(ss) < 3:
        return None
    return st.mean(max(1, len([c for c in CL.split(s) if K.hz(c)])) for s in ss)


def load(tag):
    d = ROOT / "results" / "pool_n19" / tag
    mp = next(iter(d.glob("*.meta.json")), None)
    meta = json.loads(mp.read_text(encoding="utf-8-sig")) if mp else {}
    files = [f for f in sorted(d.glob("s*c*.md")) if ".skel" not in f.name and ".meta" not in f.name]
    scene = skel = None
    if files:
        m = re.match(r"s(\d+)c", files[0].name)
        scene = int(m.group(1)) if m else None
        skel = meta.get("skel")
    vals = [f1(f.read_text(encoding="utf-8-sig")) for f in files]
    return dict(scene=scene, skel=skel, fill=meta.get("fill"), vals=[v for v in vals if v is not None])


def main() -> int:
    data = {}
    print("%-14s %-5s %-6s %5s %8s %8s %8s" % ("tag", "场景", "骨架", "篇", "F1均值", "SD", "去掉了"))
    for tag, drop in ARMS.items():
        d = load(tag)
        data[tag] = d
        if not d["vals"]:
            print("%-14s 缺数据" % tag)
            continue
        print("%-14s %-5s %-6s %5d %8.3f %8.3f %8s"
              % (tag, d["scene"], d["skel"], len(d["vals"]), st.mean(d["vals"]),
                 st.stdev(d["vals"]) if len(d["vals"]) > 1 else 0.0, drop))

    # 前置核对
    scenes = {t: d["scene"] for t, d in data.items() if d["scene"]}
    skels = {t: d["skel"] for t, d in data.items() if d["skel"]}
    if len(set(scenes.values())) != 1 or len(set(skels.values())) != 1:
        print("\n❌ 前置核对失败：场景 %s / 骨架 %s 不一致 ⇒ 按 `plans/365` §五第3条，本批作废。"
              % (set(scenes.values()), set(skels.values())))
        return 0
    print("\n前置核对 ✅ 六臂同场景 %s、同骨架 %s" % (list(set(scenes.values()))[0], list(set(skels.values()))[0]))

    # 填充一致性核对：其余五臂应含 oneclause，a_noone 不含
    for tag, d in data.items():
        parts = [p for p in (d["fill"] or "").split(",") if p.strip()]
        has = "oneclause" in parts
        flag = "✅" if has == (tag != "a_noone") else "❌"
        print("  %-14s oneclause=%s %s  (%s)" % (tag, has, flag, d["fill"]))

    others = [v for t in ARMS if t != "a_noone" for v in data[t]["vals"]]
    noone = data["a_noone"]["vals"]
    if len(others) < 10 or len(noone) < 5:
        print("样本不足。")
        return 0
    m1, s1, n1 = st.mean(others), st.stdev(others), len(others)
    m2, s2, n2 = st.mean(noone), st.stdev(noone), len(noone)
    d_ = m1 - m2
    mde = 2.8 * math.sqrt(s1 ** 2 / n1 + s2 ** 2 / n2)
    print("\n主判据：含 oneclause 五臂合并 F1=%.3f(n=%d)  a_noone F1=%.3f(n=%d)"
          % (m1, n1, m2, n2))
    print("  Δ=%+.3f  MDE=%.3f  z=%.2f" % (d_, mde, abs(d_) / mde if mde else 0))
    if d_ < 0 and abs(d_) > mde:
        print("  判决：**oneclause 降低了分句数**（分句数可被指令控制，但只证明了「往低压」）。")
    elif abs(d_) <= mde:
        print("  判决：**未能证明分句数对指令有响应**（|Δ|≤MDE）。")
    else:
        print("  判决：**方向相反**（Δ>MDE，去掉 oneclause 反而更低）——须查混杂。")

    med = sorted(((st.mean(v), t) for t, v in ((t, data[t]["vals"]) for t in ARMS) if v), reverse=True)
    print("\n副判据：F1 排名（高→低）：%s" % " ▸ ".join("%s(%.3f)" % (t, m) for m, t in med))
    print("  a_noone 是否最高：%s" % ("✅ 是" if med and med[0][1] == "a_noone" else "❌ 否（`nobare` 等片段也在动 F1，须写明混杂）"))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
