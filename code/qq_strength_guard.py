# -*- coding: utf-8 -*-
"""第 17 道闸：**因果主张必须有臂**（claim-strength guard）。

    python -X utf8 code/qq_strength_guard.py
    python -X utf8 code/qq_strength_guard.py --list
    python -X utf8 code/qq_strength_guard.py --selftest

前面 16 道闸管的是「数能不能追到产物」；这一道管「这句话有没有资格说」。
判据只有一条可机判的形式：

> **构念若没有对应操纵臂，就不许用因果动词说它。**

- 「有臂的构念」= 在 `results/*.json` 里有对照条件的那些：拆/加比喻、造比喻、
  长度匹配、位置/顺序、改写、等强度对照。这些可以说「X 使识破率上升」。
- 「无臂的构念」= 本文**没有**单独操纵的：支撑结构（只经套话化代理）、
  C 轴独立性、语义贴切度、（读者侧）感知。这些只能并置、不能说因果，
  除非同句带限定语（代理／不可分离／测不到／不能归因…）。

为什么不是靠黑名单：黑名单只能封已想到的写法。这条闸反过来用**构念清单 × 因果动词**，
写新段落时换多少种说法都躲不开——只要构念在无臂清单里，因果句就必须带限定语。

三组规则：
- A 组：无臂构念 + 因果动词（导致/造成/使得/因为/归因/机制/起作用/驱动/决定/取决于…）；
- B 组：无臂构念 + 断言词（关键/主因/决定性/根源/才是…）；
- C 组：无臂构念 + 「因果效应/因果作用/因果关系」直陈。

两处豁免（都是「提及而非使用」）：
1. 引号内（`「只动 C 与 C2」` 这类被引述的标签）；
2. 同句带限定语（HEDGE）。

**不重算、不联网、不调模型。**
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCAN = [
    "paper/B线/main.md",
    "paper/B线/tables.md",
    "preprint/main.md",
    "docs/外审摘要-两页.md",
    "docs/cover-letter.md",
    "docs/rebuttal预案.md",
]

# ── 无臂构念（本文没有单独操纵，只能并置/说代理）：(显示名, 正则) ──
NO_ARM = [
    ("支撑结构", r"支撑结构"),
    ("支撑网络", r"支撑网络"),
    ("缺支撑", r"缺支撑"),
    ("C 轴", r"C\s*轴"),
    ("C2", r"C2"),
    ("贴切度", r"贴切度"),
    ("语义贴切", r"语义贴切"),
    ("读者感知", r"读者(?:侧)?(?:感知|接受度)"),
]

CAUSAL = (r"(导致|造成|使得|致使|因为|由于|归因于|归因|机制|起作用|驱动|源于|来自|"
          r"决定|取决于|主导|推动|贡献)")
ASSERT = r"(关键|主因|决定性|根源|才是|根本原因|真正原因)"
DIRECT = r"因果(?:效应|作用|关系)"

HEDGE = (r"代理|不可分离|不可(?:分|区分|识别)|测不到|测不出|无法分离|不是因果|不能归因|"
         r"无法归因|不可归因|不构成|并置|相关而非|同向|只(?:是|能|到)|仅仅|描述性|沿用预注册|"
         r"不(?:说|许|得)|禁|黑名单|不能主张|待检验|未检验|不可干净识别|空档|无此操纵|"
         r"不称|不写|不许写|从不写|不得写|不主张|不给")

# 同句切分（因果与断言都只在句内判，跨句不报）
SENT = re.compile(r"[^。！？；\n]{4,}")


def _in_quote(seg: str, pos: int) -> bool:
    return seg.count("「", 0, pos) > seg.count("」", 0, pos)


def violations(text: str):
    """返回 [(行号, 组, 构念名, 句子)]；纯函数，便于自测。"""
    out = []
    for s in SENT.finditer(text):
        seg = s.group(0)
        for disp, pat in NO_ARM:
            m = re.search(pat, seg)
            if not m or _in_quote(seg, m.start()):
                continue
            if re.search(HEDGE, seg):
                continue
            if re.search(r"(套话|喻体|比喻|孤立|篇幅|长度|位置|顺序)", seg):
                continue           # 同句已落到有臂构念上
            grp = None
            for name, verb in (("A", CAUSAL), ("B", ASSERT), ("C", DIRECT)):
                if re.search(verb, seg):
                    grp = name
                    break
            if grp:
                ln = text[:s.start()].count("\n") + 1
                out.append((ln, grp, disp, seg.strip()[:70]))
    return out


def selftest() -> int:
    cases = [
        ("支撑结构导致读者识破率上升。", True),
        ("C 轴是关键。", True),
        ("主效应源于语义贴切度。", True),
        ("读者感知决定了这一效应的大小。", True),
        ("支撑结构主导了读者判断。", True),
        ("「只动 C 与 C2」这一点决定了它的表述上限。", False),
        ("支撑结构只作代理，本文测不到它的直接效应。", False),
        ("主因是套话化：禁比喻后识破率上升。", False),
        ("C 轴的独立贡献无法归因，只能并置。", False),
    ]
    ok = 0
    for sent, want in cases:
        got = bool(violations(sent))
        ok += got == want
        print(("✔" if got == want else "❌"), "期望", want, "实际", got, "|", sent)
    print("自测 %d/%d" % (ok, len(cases)))
    return 0 if ok == len(cases) else 1


def main() -> int:
    if "--selftest" in sys.argv[1:]:
        return selftest()

    files = [r for r in SCAN if (ROOT / r).exists()]
    bad = []
    for rel in files:
        text = (ROOT / rel).read_text(encoding="utf-8")
        for ln, grp, disp, seg in violations(text):
            bad.append((rel, ln, grp, disp, seg))
    print("闸门 17（因果必须有臂）：%d 条无臂构念 × 3 组规则 × %d 个文件"
          % (len(NO_ARM), len(files)))
    if bad:
        print("❌ 违例 %d 处：" % len(bad))
        for rel, ln, grp, disp, seg in bad[:40]:
            print("   %s:%d [%s] 无臂构念「%s」⇒ %s" % (rel, ln, grp, disp, seg))
        print("   修法只有两种：①改成并置/代理表述；②若真有臂，先在 results 里补对照条件。")
        return 1
    print("✅ 无臂构念未承担任何因果/断言句式（%d 条构念全部只作并置或带限定语）" % len(NO_ARM))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
