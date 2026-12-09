# -*- coding: utf-8 -*-
"""第 14 道闸：§8「不能主张的」逐条机器化。

    python -X utf8 code/qq_claims_guard.py            # 判定
    python -X utf8 code/qq_claims_guard.py --list     # 带上下文列出违例

每条规则 = (编号, §8 的哪一条, 禁的写法, 允许的上下文正则, 说明)。
判定方式：在扫描窗口内命中「禁的写法」，但窗口内**没有**出现「允许的上下文」⇒ 记违例。
窗口 = 命中处前后 120 字（中文按字符），跨行不断句。

这样做的意义：§8 的每一条禁令原来是**靠人读**的，现在变成**机器否决**。
新增禁令只需在 RULES 里加一行；写新段落时若越界，本闸直接失败。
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
WIN = 120

# (编号, §8 条目, 禁, 允许上下文, 说明)
RULES = [
    ("G01", "第 1 条", r"glm[^。\n]{0,40}(复现|更敏感|支持了?|证明确?)",
     r"不可判定|饱和|天花板|读不出|不构成", "glm 只能记「读不出差异」"),
    ("G02", "第 2 条", r"(P162|−0\.0175)[^。\n]{0,30}显著",
     r"提示|未做多重|校正|不算|不是|跨零|含\s*0", "P162 唯一 p<0.05 只作提示"),
    ("G03", "第 1/2 条", r"6\s*/\s*6\s*(显著|都显著)|六族(均|都)?显著",
     r"同号|同向|符号一致|不给族层|描述性", "6/6 只是族层同号，不是显著"),
    ("G04", "第 8 条", r"(单轴|干净)操纵[^。\n]{0,24}(独立贡献|C\s*轴)",
     r"不等于|不可干净识别|缺等强度|不能|仍不可|不构成", "单轴≠C 可干净归因"),
    ("G05", "第 2 条", r"支撑结构(才)?是关键|关键在支撑",
     r"不(说|能|是)|禁|不许|不得|沿用预注册|只结算代理", "「支撑结构是关键」被 §8 禁止"),
    ("G06", "第 2 条", r"数量与位置(都|完全|全部)?不变",
     r"非严格|近似|791|812|不是严格", "片段数 791→812，不是严格不变"),
    ("G07", "第 3 条", r"(加|拆)[^。\n]{0,12}(之差|的差)[^。\n]{0,12}[−\-+]\s*0\.0",
     r"不报数|不能当作|没有配对", "两臂点估计相减不得报数"),
    ("G08", "第 6 条", r"(0\.1317|0\.0911)[^。\n]{0,24}(倍|占比|百分比)",
     r"不可相减|不同窗集|量级对照|不可比|不是分解|不给倍数", "跨窗集不做减法/占比"),

    ("G09", "第 1 条", r"(判官|一般性)[^。\n]{0,20}(已解决|已证明|稳健|通用)",
     r"不(能|主张)|未解决|仍不|只到|单判官|只有一个判官|不可用", "判官一般性未解决"),
    ("G10", "第 8 条", r"(C\s*约\s*51|重写贡献约一半|贡献一半)",
     r"禁|不(说|许)|黑名单|不可识别|缺等强度|占\s*X%", "「C 约 51%」是黑名单句"),
    ("G11", "第 4 条", r"人(读|看)(不出|不到)[^。\n]{0,16}(所以|说明)[^。\n]{0,12}(无|没有)",
     r"只走了|第一步|不能主张", "人读链条只走了一步"),
    ("G12", "第 5 条", r"跨(题面|族)[^。\n]{0,12}(稳定|不变|一致)[^。\n]{0,8}(已|被)?(证明|证实)",
     r"只算|同一批|不给|不能主张", "族间一致只算同批刺激上的稳定"),
]


def main() -> int:
    bad = []
    for rel in SCAN:
        p = ROOT / rel
        if not p.exists():
            continue
        text = p.read_text(encoding="utf-8")
        for rid, item, pat, allow, why in RULES:
            for m in re.finditer(pat, text):
                lo, hi = max(0, m.start() - WIN), m.end() + WIN
                win = text[lo:hi]
                if re.search(allow, win):
                    continue
                ln = text[:m.start()].count("\n") + 1
                bad.append((rel, ln, rid, item, m.group(0)[:40].replace("\n", " "), why))
    print("规则 %d 条 × 文件 %d 个" % (len(RULES), len([r for r in SCAN if (ROOT / r).exists()])))
    if bad:
        print("❌ 违例 %d 处：" % len(bad))
        for rel, ln, rid, item, seg, why in bad[:30]:
            print("   %s:%d [%s %s] %r ⇒ %s" % (rel, ln, rid, item, seg, why))
            if "--list" in sys.argv:
                t = (ROOT / rel).read_text(encoding="utf-8").split("\n")[ln - 1]
                print("      " + t.strip()[:150])
        return 1
    print("✅ §8 的 %d 条禁令在扫描范围内零违例" % len(RULES))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
