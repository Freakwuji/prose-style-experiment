# -*- coding: utf-8 -*-
"""第 18 道闸：**判官原文的可复核性不许静默丢失**。

    python -X utf8 code/qq_raw_guard.py
    python -X utf8 code/qq_raw_guard.py --list

背景：正文能说的最强的一句话是「Δ 与 CI 可以从逐次判定重算」——这是**统计层**。
但八批主设计的记录里只有 `pick`/`correct`，判官当时的响应文本没留下，
所以「判官行为层」（它是不是按位置作答、解析有没有吃掉内容、有没有拒答）
第三方**无法**复核。这不是可以含糊过去的小事：它决定了本文复现边界画在哪。

这道闸把边界变成可机判的两条：
1. 记录里有 `raw*` 字段 ⇒ 原文在，直接过；
2. 没有原文 ⇒ 必须**在 `docs/判官原文不可复核登记.md` 里逐文件登记**（含原因与替代复核路径），
   否则 FAIL。

于是「新增一批却忘了落盘原文」会被立刻拦住，而历史批次的缺口只以登记形式存在、不被偷偷抹平
（改历史 = 篡改，允许的唯一动作是如实登记）。
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REGISTER = ROOT / "docs" / "判官原文不可复核登记.md"


def registered_files() -> set[str]:
    if not REGISTER.exists():
        return set()
    out = set()
    for line in REGISTER.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line.startswith("|") and ".json" in line:
            for cell in line.split("|"):
                cell = cell.strip().strip("`")
                if cell.endswith(".json"):
                    out.add(Path(cell).name)   # 表里可写带目录的路径，比对用基名
    return out


def main() -> int:
    reg = registered_files()
    rows = []
    for p in sorted((ROOT / "results").glob("*.json")):
        try:
            d = json.loads(p.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, UnicodeDecodeError):
            continue
        if not isinstance(d, dict) or not isinstance(d.get("records"), dict) or not d["records"]:
            continue
        recs = d["records"]
        n_raw = sum(1 for v in recs.values()
                    if isinstance(v, dict) and any(k.startswith("raw") for k in v))
        rows.append((p.name, len(recs), n_raw))

    if "--list" in sys.argv[1:]:
        for name, n, n_raw in rows:
            print("  %-30s n=%-5d 原文=%-5d %s" % (name, n, n_raw, "登记" if name in reg else ""))
        return 0

    bad, have, hist = [], [], []
    for name, n, n_raw in rows:
        if n_raw == n:
            have.append(name)
        elif n_raw > 0:
            bad.append((name, "原文只落了一部分：%d/%d" % (n_raw, n)))
        elif name in reg:
            hist.append(name)
        else:
            bad.append((name, "无原文且未登记（新批次必须落原文：code/qq_asklog.py）"))

    print("闸门 18（判官原文可复核性）：%d 份带逐次判定的产物｜有原文 %d 份｜"
          "已登记缺口 %d 份｜违规 %d 份" % (len(rows), len(have), len(hist), len(bad)))
    if bad:
        print("❌ 违规 %d 份：" % len(bad))
        for name, why in bad[:20]:
            print("   %s ⇒ %s" % (name, why))
        return 1
    print("✅ 原文要么在、要么登记在案（%s）" % (REGISTER.name))
    if hist:
        print("   ℹ️ 已登记缺口（只到统计层可复核）：%s" % "、".join(sorted(hist)))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
