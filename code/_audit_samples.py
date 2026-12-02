# -*- coding: utf-8 -*-
"""审计生成样本的**有效性**：生成器是否把思考过程/英文说明写进了正文。

这是 R6 踩到的坑：glm 的 s1g.md 开头是 "Let me carefully parse the requirements..."，
25% 位置的摘录全是英文分析 ⇒ 那个 0/24 不是文风测度，是脏数据。

用法：python code/_audit_samples.py results/samples_r28 results/samples_r27
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
import gate_axes as G  # noqa: E402

META = re.compile(r"Let me|I need to|We need|Requirements|constraints?|^\*\*|Let's|"
                  r"^\s*\d+\.\s|Hmm|wait,|分析|约束|要求[:：]", re.M)


def audit(p: Path) -> dict:
    t = p.read_text(encoding="utf-8-sig")
    cjk = len(G.CJK.findall(t))
    lat = len(re.findall(r"[A-Za-z]", t))
    latin_ratio = lat / max(len(t), 1)
    meta = len(META.findall(t))
    # 第一段像不像正文（有没有中文叙事）
    head = t.strip()[:200]
    head_cjk = len(G.CJK.findall(head))
    return {"file": p.name, "汉字": cjk, "拉丁字母": lat,
            "拉丁占比": latin_ratio, "元标记命中": meta,
            "开头汉字": head_cjk,
            "判定": "脏" if (latin_ratio > 0.02 or meta > 2 or head_cjk < 20) else "干净"}


def main() -> int:
    rows = []
    for d in sys.argv[1:]:
        for f in sorted(Path(d).glob("*.md")):
            rows.append(audit(f))
    print(f"{'文件':<12}{'汉字':>6}{'拉丁':>6}{'拉丁占比':>9}{'元标记':>7}{'开头汉字':>8}  判定")
    dirty = 0
    for r in rows:
        if r["判定"] == "脏":
            dirty += 1
        print(f"{r['file']:<12}{r['汉字']:>6}{r['拉丁字母']:>6}{r['拉丁占比']:>8.1%}"
              f"{r['元标记命中']:>7}{r['开头汉字']:>8}  {r['判定']}")
    print(f"\n共 {len(rows)} 份，脏 {dirty} 份（{dirty/max(len(rows),1):.0%}）")
    print("判定线：拉丁占比 >2% 或 元标记 >2 或 开头 200 字汉字 <20 → 脏。")
    return 0


if __name__ == "__main__":
    sys.exit(main())
