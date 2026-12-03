# -*- coding: utf-8 -*-
"""辅助侧 R176：把「引述体惩罚」做成可执行规则（零判者调用）。

§25 的结论：判者惩罚「整段被大段引语占满」的段落（dr 0.85–0.95），而不惩罚叙事对话（dr 0.3–0.6）。
本轮把它变成一条**有实测特异性**的生成侧规则：

定义
  段   = 按换行切出的自然段
  引述段 = 段内引语汉字占该段汉字 ≥ 80%  且  段长 ≥ 80 字
  文本级指标 = 引述段汉字数 / 全文汉字数

要做的事
  1. 在 300 个刘慈欣窗口上量这条指标的分布（真人基线），确定「不误伤真人」的阈值；
  2. 确认 R173 被判者压制的 3 个极端段确实被规则抓住（敏感性）；
  3. 量各生成臂里的出现率（R101、N4、r109、r145），看这条规则对生成侧是否常用。
"""
from __future__ import annotations

import json
import re
import statistics as st
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
from aux_r160 import CJK  # noqa: E402

DIALOG = re.compile(r"“[^”]{2,}”")
MIN_PARA = 80
DR = 0.80


def paras(t: str) -> list[str]:
    return [p for p in re.split(r"\n+", t) if len(CJK.findall(p)) >= MIN_PARA]


def is_transcript(p: str) -> bool:
    h = len(CJK.findall(p))
    if h < MIN_PARA:
        return False
    return len(CJK.findall("".join(DIALOG.findall(p)))) / h >= DR


def text_metric(t: str) -> dict:
    ps = paras(t)
    tr = [p for p in ps if is_transcript(p)]
    h_all = max(len(CJK.findall(t)), 1)
    h_tr = sum(len(CJK.findall(p)) for p in tr)
    return {"para_n": len(ps), "tr_n": len(tr), "tr_share": h_tr / h_all,
            "max_para_dr": max([len(CJK.findall("".join(DIALOG.findall(p)))) / max(len(CJK.findall(p)), 1)
                                for p in ps], default=0.0)}


def main() -> None:
    out = {}
    # 1) 真人基线
    from aux_r173 import pool
    ws = [r["text"] for r in pool()]
    ms = [text_metric(w) for w in ws]
    shares = [m["tr_share"] for m in ms]
    anytr = sum(1 for m in ms if m["tr_n"] > 0)
    print(f"刘慈欣窗口 {len(ms)} 个（800 字）：含引述段的窗口 {anytr}/{len(ms)} = {anytr / len(ms):.1%}")
    print(f"  文本级引述段占比：P50={sorted(shares)[len(shares) // 2]:.2f} "
          f"P95={sorted(shares)[int(.95 * (len(shares) - 1))]:.2f} max={max(shares):.2f}")
    print(f"  单段最大对话占比：P50={st.median([m['max_para_dr'] for m in ms]):.2f} "
          f"P95={sorted([m['max_para_dr'] for m in ms])[int(.95 * (len(ms) - 1))]:.2f}")

    # 2) 敏感性：R173 的 3 个极端段
    print("\nR173 极端段（被押者压制的 3 个）：")
    for r in pool()[:3]:
        m = text_metric(r["text"])
        print(f"  dr={r['dr']:.2f} ⇒ 引述段 {m['tr_n']} 段、占比 {m['tr_share']:.2f}"
              f"  {'✅ 规则抓住' if m['tr_n'] else '❌ 漏网'}")

    # 3) 人评 6 篇 + 生成臂
    print("\n人评 6 篇与生成臂：")
    targets = {}
    for g in ("human", "r101", "n4"):
        for i in (1, 2):
            targets[f"{g}_s{i}"] = ROOT / "results/eval_texts_h6" / f"{g}_s{i}.md"
    targets["r109-ds"] = ROOT / "results/samples_r109/base_1.md"
    targets["r145-qwen"] = ROOT / "results/samples_r145/qwen38flash_1.md"
    for name, p in targets.items():
        if not p.exists():
            continue
        m = text_metric(p.read_text(encoding="utf-8"))
        out[name] = m
        print(f"  {name:10s} 段数 {m['para_n']:3d} 引述段 {m['tr_n']} 占比 {m['tr_share']:.2f} "
              f"单段最大 dr {m['max_para_dr']:.2f}")

    (ROOT / "results" / "aux_transcript_gate.json").write_text(
        json.dumps({"human_windows": len(ms), "human_with_transcript": anytr,
                    "human_share_p95": sorted(shares)[int(.95 * (len(shares) - 1))],
                    "targets": out}, ensure_ascii=False, indent=1), encoding="utf-8")
    print("\n→ results/aux_transcript_gate.json")


if __name__ == "__main__":
    main()
