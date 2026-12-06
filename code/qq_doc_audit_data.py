"""P123b：403 的关键数值能否在 results/*.json 里找到原文（文档→数据闭环）。只读。"""
from __future__ import annotations

import json
import re
import sys
from collections import Counter
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")
ROOT = Path(__file__).resolve().parent.parent
MAIN = ROOT / "plans" / "403-B线最终综合第二版-2026-12-06.md"
NUM = re.compile(r"(?<![\d.])(\d{1,3}\.\d{2,4})(?![\d])")


def main() -> int:
    nums = sorted(set(NUM.findall(MAIN.read_text(encoding="utf-8"))))
    blob = []
    files = sorted((ROOT / "results").glob("*.json"))
    for p in files:
        try:
            blob.append(p.read_text(encoding="utf-8"))
        except Exception:  # noqa: BLE001
            continue
    text = "\n".join(blob)
    print("403 独立小数 %d 个；扫描 results 下 %d 个 *.json（含非 qq_ 前缀的既有结果）" % (len(nums), len(files)))
    hit, miss = [], []
    for v in nums:
        # 允许原文中出现该值或其邻域字符串
        (hit if v in text else miss).append(v)
    print("\n能在数据文件里找到原文：%d / %d（%.0f%%）" % (len(hit), len(nums), 100 * len(hit) / max(1, len(nums))))
    if miss:
        print("\n找不到原文的 %d 个（可能是派生值/人工取整）：" % len(miss))
        for v in miss:
            print("  " + v)
    out = ROOT / "results" / "qq_doc_audit_data.json"
    out.write_text(json.dumps({"n": len(nums), "hit": hit, "miss": miss},
                              ensure_ascii=False, indent=1), encoding="utf-8")
    print("\n已写 %s" % out.name)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
