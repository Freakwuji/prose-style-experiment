# -*- coding: utf-8 -*-
"""第 17 道闸：**因果主张必须有臂**（claim-strength guard）。

    python -X utf8 code/qq_strength_guard.py
    python -X utf8 code/qq_strength_guard.py --list
    python -X utf8 code/qq_strength_guard.py --selftest

前面 16 道闸管的是「数能不能追到产物」；这一道管「这句话有没有资格说」。
判据只有一条可机判的形式：

> **构念若没有对应操纵臂，就不许用因果动词说它。**

- 「有臂的构念」= 在 `results/*.json` 里有对照条件的那些：拆/加比喻、造比喻、
  长度匹配、位置/顺序、改写、等强度对照、等长插删（C1）。这些可以说「X 使识破率上升」。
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

中英两套规则：正文是中文、`preprint/main.md` 是英文，两套各自的构念表 / 动词表 / 限定语表，
切句与引号豁免各算各的（英文按 `[.!?;]` 切、引号是 `"…"`）。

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
NO_ARM_ZH = [
    ("支撑结构", r"支撑结构"),
    ("支撑网络", r"支撑网络"),
    ("缺支撑", r"缺支撑"),
    ("C 轴", r"C\s*轴"),
    ("C2", r"C2"),
    ("贴切度", r"贴切度"),
    ("语义贴切", r"语义贴切"),
    ("读者感知", r"读者(?:侧)?(?:感知|接受度)"),
]
NO_ARM_EN = [
    ("support structure", r"support(?:ing)? structure|support network|lack of support"),
    ("C axis", r"\bC[- ]axis\b"),
    ("C2", r"\bC2\b"),
    ("semantic fit", r"semantic fit|\bfit\b(?![ a-z]*ing)"),
    ("reader perception", r"reader perception|reader acceptance"),
]

CAUSAL_ZH = (r"(导致|造成|使得|致使|(?<![假即倘让])使(?!用)|因为|由于|归因于|归因|机制|起作用|"
             r"驱动|源于|来自|决定|取决于|主导|推动|贡献)")
ASSERT_ZH = r"(关键|主因|决定性|根源|才是|根本原因|真正原因)"
DIRECT_ZH = r"因果(?:效应|作用|关系)"
HEDGE_ZH = (r"代理|不可分离|不可(?:分|区分|识别)|测不到|测不出|无法分离|不是因果|不能归因|"
            r"无法归因|不可归因|不构成|并置|相关而非|同向|只(?:是|能|到)|仅仅|描述性|沿用预注册|"
            r"不(?:说|许|得)|禁|黑名单|不能主张|待检验|未检验|不可干净识别|空档|无此操纵|"
            r"不称|不写|不许写|从不写|不得写|不主张|不给")

CAUSAL_EN = (r"\b(?:cause[sd]?|causing|lead[s]? to|driv(?:e|es|den|ing)|attribut\w+|"
             r"mechanis\w+|due to|stem(?:s)? from|result(?:s)? from|contribute[sd]?|"
             r"account[s]? for|determin\w*|drive[sd]?)\b")
ASSERT_EN = r"\b(?:key factor|the key|main cause|the cause|root cause|decisive|crucial)\b"
DIRECT_EN = r"causal (?:effect|role|contribution|relationship)"
HEDGE_EN = (r"\b(?:proxy|proxies|cannot|can not|not separable|inseparable|not identifiable|"
            r"unidentifiable|do not claim|not claim|cannot attribute|do not attribute|"
            r"associat\w+|alongside|descriptive|pre-?registered|untestable|confound\w*|"
            r"no direct test|not test\w*|nevertheless|however|limitation)\b")

RULESETS = [
    # (语言, 切句, 构念表, 因果, 断言, 直陈, 限定语, 左引号, 右引号)
    ("zh", re.compile(r"[^。！？；\n]{4,}"), NO_ARM_ZH, CAUSAL_ZH, ASSERT_ZH, DIRECT_ZH,
     HEDGE_ZH, "「", "」"),
    ("en", re.compile(r"[^.!?;\n]{12,}"), NO_ARM_EN, CAUSAL_EN, ASSERT_EN, DIRECT_EN,
     HEDGE_EN, '"', '"'),
]

# 同句已落到**有臂**构念上时不报（那些句子的因果主语是操纵过的东西）
HAS_ARM_ZH = r"(套话|喻体|比喻|孤立|篇幅|长度|位置|顺序|插删|标记)"
HAS_ARM_EN = r"\b(?:clich\w*|simile|metaphor|length|position|order|insert\w*|marker\w*)\b"
HAS_ARM = {"zh": HAS_ARM_ZH, "en": HAS_ARM_EN}


def _in_quote(seg: str, pos: int, q: str) -> bool:
    if q == '"':                          # 英文成对引号：之前出现奇数次即在引号内
        return seg.count(q, 0, pos) % 2 == 1
    return seg.count(q, 0, pos) > seg.count(RULESETS[0][8], 0, pos)


def violations(text: str):
    """返回 [(行号, 组, 构念名, 句子)]；纯函数，便于自测。"""
    out = []
    for lang, SENT, NO_ARM, CAUSAL, ASSERT, DIRECT, HEDGE, ql, _qr in RULESETS:
        has_arm = HAS_ARM[lang]
        for s in SENT.finditer(text):
            seg = s.group(0)
            for disp, pat in NO_ARM:
                m = re.search(pat, seg)
                if not m:
                    continue
                if ql == "「" and seg.count("「", 0, m.start()) > seg.count("」", 0, m.start()):
                    continue              # 中文引号内 = 提及而非使用
                if ql == '"' and seg.count('"', 0, m.start()) % 2 == 1:
                    continue              # 英文引号内同理
                if re.search(HEDGE, seg) or re.search(has_arm, seg):
                    continue
                grp = None
                for name, verb in (("A", CAUSAL), ("B", ASSERT), ("C", DIRECT)):
                    if re.search(verb, seg):
                        grp = name
                        break
                if grp:
                    ln = text[:s.start()].count("\n") + 1
                    out.append((ln, grp + ":" + lang, disp, seg.strip()[:78]))
    return out


def selftest() -> int:
    cases = [
        ("支撑结构导致读者识破率上升。", True),
        ("C 轴是关键。", True),
        ("主效应源于语义贴切度。", True),
        ("读者感知决定了这一效应的大小。", True),
        ("支撑结构主导了读者判断。", True),
        ("支撑结构使文本更容易被识破。", True),
        ("「只动 C 与 C2」这一点决定了它的表述上限。", False),
        ("支撑结构只作代理，本文测不到它的直接效应。", False),
        ("主因是套话化：禁比喻后识破率上升。", False),
        ("C 轴的独立贡献无法归因，只能并置。", False),
        ("The support structure causes the effect.", True),
        ("The C axis is not separable from the accompanying rewriting.", False),
        ('We never claim that "support structure" drives detection.', False),
        ("Cliché markers drive the observed gap.", False),   # 有臂构念（套话/标记）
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
    print("闸门 17（因果必须有臂）：%d 条无臂构念（中 %d / 英 %d）× 3 组规则 × %d 个文件"
          % (len(NO_ARM_ZH) + len(NO_ARM_EN), len(NO_ARM_ZH), len(NO_ARM_EN), len(files)))
    if "--list" in sys.argv[1:]:
        for _l, _s, _c, _v, _h, _d, _e, ql, qr in RULESETS:
            pass
        for disp, pat in NO_ARM_ZH + NO_ARM_EN:
            print("   无臂构念 %-18s %s" % (disp, pat))
        return 0
    if bad:
        print("❌ 违例 %d 处：" % len(bad))
        for rel, ln, grp, disp, seg in bad[:40]:
            print("   %s:%d [%s] 无臂构念「%s」⇒ %s" % (rel, ln, grp, disp, seg))
        print("   修法只有两种：①改成并置/代理表述；②若真有臂，先在 results 里补对照条件。")
        return 1
    print("✅ 无臂构念未承担任何因果/断言句式（全部只作并置或带限定语）")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
