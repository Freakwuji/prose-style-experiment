"""引用面数字一致性审计（P123）——`plans/403` 里的每个关键数值是否在台账/综合里有同值。

做法：抽取形如 1-2 位整数+小数（如 4.038、0.9286）与百分比，比对 `plans/403` →
`plans/267`/`plans/307` 是否出现同样字符串。未出现者列为"待核"。
只读，不改任何文件。
"""
from __future__ import annotations

import re
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
MAIN = ROOT / "plans" / "403-B线最终综合第二版-2026-12-06.md"
REF = [ROOT / "plans" / "267-结论台账-B线可引用结论-2026-12-05.md",
       ROOT / "plans" / "307-收口综合-B线最终可引用结论-2026-12-06.md"]
NUM = re.compile(r"(?<![\d.])(\d{1,3}\.\d{2,4})(?![\d])")


def _close(v: str, pool) -> str | None:
    """若池中有值在四舍五入后等于 v，返回该值（视为同值不同精度）。"""
    x = float(v)
    for cand in pool:
        if abs(float(cand) - x) <= 0.005:
            return cand
    return None


def nums(text: str) -> Counter:
    return Counter(NUM.findall(text))


def main() -> int:
    main_t = MAIN.read_text(encoding="utf-8")
    ref_t = "\n".join(p.read_text(encoding="utf-8") for p in REF)
    a, b = nums(main_t), nums(ref_t)
    print("403 中独立小数 %d 个（去重），台账/综合中 %d 个" % (len(a), len(b)))
    missing, rounded = [], []
    for v, c in a.items():
        if v in b:
            continue
        alt = _close(v, b.keys())
        (rounded if alt else missing).append((v, c, alt))
    print("\n在台账/综合中**找不到同值**的（按出现次数排序，最多 40 个）：")
    for v, c, _ in sorted(missing, reverse=True)[:40]:
        print("  %-8s 403 中出现 %d 次" % (v, c))
    print("\n仅精度不同（四舍五入等价）%d 个：%s"
          % (len(rounded), [(v, alt) for v, _, alt in sorted(rounded, reverse=True)][:10]))
    print("\n共 %d 个真待核 / %d 个仅精度不同 / %d 个已有同值"
          % (len(missing), len(rounded), len(a) - len(missing) - len(rounded)))

    # 反向：台账有、403 没有的关键数（未必是错，仅供核对）
    extra = sorted([v for v in b if v not in a], reverse=True)
    print("\n（反向）台账有而 403 未引用的数值 %d 个，例如：%s" % (len(extra), extra[:12]))

    out = ROOT / "results" / "qq_doc_audit.json"
    import json
    out.write_text(json.dumps({"missing": missing, "n_missing": len(missing),
                               "rounded": rounded, "n_rounded": len(rounded),
                               "n_total": len(a)}, ensure_ascii=False, indent=1), encoding="utf-8")
    print("\n已写 %s" % out.name)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
