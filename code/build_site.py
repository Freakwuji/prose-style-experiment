# -*- coding: utf-8 -*-
"""生成受试者页面的刺激材料：4 卷 × 4 题 + 1 道控制题。

设计要点（对应实验协议）：
  · 类1（E vs P0）：给【参照】（人类原文 1000 字），问"哪段更接近参照的写法"——正对照。
  · 类2（E vs 人类原文）：不给参照，问"哪一段是真人作家写的"——绝对效度。
  · 同一份人类原文，在一位受试者看到的卷里**只会出现一次**：要么当参照（类1），
    要么当选项（类2），不会既当参照又当选项。
  · 每个题目在 2 个卷里出现，两份的顺序相反 → 甲乙位置在全局精确均衡。
  · 控制题：每卷末重复本卷第一题（文本、顺序完全相同），两次不一致即判为乱点。

输出：cloudbase/site/data.js   （window.EXP_DATA = {...}）
用法：python code/build_site.py
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SITE = ROOT / "cloudbase" / "site"
REF_DIR = ROOT / "evals" / "blind" / "r6" / "src"

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

SCENES = ["s1", "s2", "s3", "s4"]

# 每卷：类1 用哪两个场景（给参照），类2 用哪两个场景（不给参照）
KITS = {
    "A": {"c1": ["s1", "s2"], "c2": ["s3", "s4"]},
    "B": {"c1": ["s3", "s4"], "c2": ["s1", "s2"]},
    "C": {"c1": ["s1", "s3"], "c2": ["s2", "s4"]},
    "D": {"c1": ["s2", "s4"], "c2": ["s1", "s3"]},
}

Q1 = "这两段里，哪一段更接近【参照】的写法？"
Q2 = "这两段里，哪一段是真人作家写的？"


def read(p: Path) -> str:
    t = p.read_text(encoding="utf-8", errors="replace")
    return re.sub(r"\n{3,}", "\n\n", t).strip()


def main() -> int:
    ref = {s: read(REF_DIR / f"{s}.txt") for s in SCENES}
    e = {s: read(ROOT / "results" / "samples_r7" / f"{s}e.md") for s in SCENES}
    p0 = {s: read(ROOT / "results" / "samples_r15" / f"{s}p0.md") for s in SCENES}

    # 先记录每个题目被哪些卷用到，再交叉赋顺序
    appear: dict[str, list[str]] = {}
    for kit, spec in KITS.items():
        for s in spec["c1"]:
            appear.setdefault(f"c1-{s}", []).append(kit)
        for s in spec["c2"]:
            appear.setdefault(f"c2-{s}", []).append(kit)
    order: dict[tuple[str, str], int] = {}
    for item, kits in appear.items():
        for i, kit in enumerate(sorted(kits)):
            order[(kit, item)] = i % 2      # 同一题在两个卷里顺序相反

    kits_out = {}
    for kit, spec in KITS.items():
        items = []
        for s in spec["c1"]:
            o = order[(kit, f"c1-{s}")]
            opts = {"甲": e[s], "乙": p0[s]} if o == 0 else {"甲": p0[s], "乙": e[s]}
            items.append({"kind": "c1", "scene": s, "q": Q1, "ref": ref[s],
                          "opt": opts, "target": "甲" if o == 0 else "乙"})
        for s in spec["c2"]:
            o = order[(kit, f"c2-{s}")]
            opts = {"甲": e[s], "乙": ref[s]} if o == 0 else {"甲": ref[s], "乙": e[s]}
            items.append({"kind": "c2", "scene": s, "q": Q2, "ref": None,
                          "opt": opts, "target": "甲" if o == 0 else "乙"})
        # 控制题：重复第一题（文本与顺序完全一致）
        ctrl = dict(items[0])
        ctrl["kind"] = "ctrl"
        ctrl["q"] = items[0]["q"]
        items.append(ctrl)
        kits_out[kit] = items

    data = {"kits": kits_out, "plan": {}, "envId": "uniform-porpoise-d3eeynv71aaeb6f",
            "fnUrl": "https://uniform-porpoise-d3eeynv71aaeb6f.service.tcloudbase.com/submitAnswer"}
    # 计分表：每题 target = E 臂（M6 之前的冠军臂）所在的那一侧，用于统计"判者是否偏向 E"
    for kit, items in kits_out.items():
        data["plan"][kit] = [{"q": (i["kind"] + ":" + (i.get("scene") or "")),
                              "kind": i["kind"], "scene": i.get("scene"),
                              "target": i["target"]} for i in items]
    SITE.mkdir(parents=True, exist_ok=True)
    (SITE / "data.js").write_text(
        "window.EXP_DATA = " + json.dumps(data, ensure_ascii=False) + ";\n", encoding="utf-8")

    for kit, items in kits_out.items():
        kinds = "".join(i["kind"][-1] for i in items)
        chars = sum(len(i["opt"]["甲"]) + len(i["opt"]["乙"]) + (len(i["ref"]) if i["ref"] else 0)
                    for i in items)
        print(f"  卷{kit}: {len(items)} 题  题序 {kinds}  总字数约 {chars}")
    print(f"\n已写 {SITE/'data.js'}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
