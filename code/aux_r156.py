# -*- coding: utf-8 -*-
"""辅助侧 R156：去术语化（de-jargon）因果检验。

链条：R101 的器械名词密度是刘慈欣基线 76 倍（§15）→ S 帧下判者也把它看得更「具体可核验」（6/6 翻默认）
→ 那么把 R101 的专业术语换成通用说法、结构与长度保持不变后，H 帧下判者是否还偏爱它？

若「原版 6/6 胜去术语版」⇒ 判者的 H 帧偏爱由术语密度驱动（机制确认）。
若「去术语版反胜/打平」⇒ 偏爱不来自术语密度，机制另找。

操纵方式：逐处手工最小替换（同 R152 的方法），每处留痕于 EDITS；
自检：instr/proc 密度必须显著下降，长度变化 ≤10%，句子数不变。
判者调用：2 组 × 2 序 × 3 重复 = 12（H 帧 A/A 基线已测：12/12 = 100%）。
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
import program_r53 as P  # noqa: E402
from aux_detail_density import INSTR, PROC, CJK, rate  # noqa: E402

P.STORE = ROOT / "results" / "aux_r156.json"
OUT = ROOT / "results" / "samples_r156"
H = P.FRAMES["H"]

EDITS = {
    "s1": [
        ("操作票", "单子"), ("隔离开关", "头一个开关"), ("断路器", "第二个开关"),
        ("灭弧用的时间", "把火花压下去的时间"), ("弧光", "火花"), ("监护人", "陪同的人"),
        ("操作人", "动手的人"), ("复诵", "念一遍"), ("倒闸", "一处一处地动"),
        ("变压器", "大铁箱子"), ("母线", "粗线"), ("平衡度", "数值"), ("油温", "油的温度"),
        ("接地", "碰地"), ("刀闸", "闸刀"), ("绝缘", "隔绝"),
    ],
    "s2": [
        ("氯气瓶", "药瓶"), ("紫铜管", "铜色的管子"), ("投氯机", "那台机器"),
        ("防爆墙", "墙"), ("转子流量计", "表"), ("小红线", "一道线"), ("浮子", "指针"),
        ("余氯", "剩下的药量"), ("比色法", "看颜色"), ("试剂", "药水"), ("铁锈", "铁腥"),
        ("水样", "水"), ("瓶阀", "瓶口的开关"), ("倒吸", "往回抽"),
    ],
}


def build() -> dict:
    OUT.mkdir(parents=True, exist_ok=True)
    out = {}
    for tag, edits in EDITS.items():
        raw = (ROOT / "results/samples_r97" / f"{tag}n12.md").read_text(encoding="utf-8")
        t, hits = raw, 0
        for old, new in edits:
            c = t.count(old)
            if c:
                hits += c
                t = t.replace(old, new)
        a, b = rate(raw), rate(t)
        la, lb = len(CJK.findall(raw)), len(CJK.findall(t))
        sents_a = len(re.findall(r"[。！？]", raw))
        sents_b = len(re.findall(r"[。！？]", t))
        print(f"[{tag}] 替换命中 {hits} 处  汉字 {la}→{lb}（{(lb - la) / la:+.0%}）"
              f"  句数 {sents_a}→{sents_b}")
        print(f"      instr {a['instr']:.1f}→{b['instr']:.1f}/千  proc {a['proc']:.1f}→{b['proc']:.1f}/千"
              f"  合计 {sum(a.values()):.1f}→{sum(b.values()):.1f}")
        (OUT / f"{tag}_dejargon.md").write_text(t, encoding="utf-8")
        out[tag] = (raw, t)
    return out


def main() -> None:
    texts = build()
    if len(sys.argv) > 1 and sys.argv[1] == "build":
        return
    doc = P.load()
    pairs = []
    for tag, (raw, new) in texts.items():
        for rep in range(3):
            pairs.append((f"{tag}|r{rep}", raw, new))
    P.run(doc, "R156C", pairs, {"H": H}, "deepseek-flash", "左臂=R101 原版（高术语密度）")
    rows = {k: v for k, v in doc["data"].get("R156C", {}).items() if isinstance(v, dict)}
    ab = [v for v in rows.values() if v.get("left_is_A") and v.get("pick") in ("A", "B")]
    ba = [v for v in rows.values() if not v.get("left_is_A") and v.get("pick") in ("A", "B")]
    fl = sum(1 for v in ba if v["pick"] == "B")   # 原版在 B 位翻默认 ⇒ 判者偏爱原版
    print(f"\n【关键读数】原版在 B 位翻默认 {fl}/{len(ba)}（基线同文 100% 选 A）")


if __name__ == "__main__":
    main()
