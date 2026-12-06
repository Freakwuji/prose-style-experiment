# -*- coding: utf-8 -*-
"""`plans/403`：lint 在**有真值标注的 12 个预注册**上的准确率（只读、零调用）。

真值来源：`plans/267` 里这些批次的实际结果与追记（哪批真犯了哪类错、哪批是干净的）。
用法：python -X utf8 code/qa_lint_criteria.py 之外单独跑本脚本
     python -X utf8 code/qa_lint_calib.py
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import qa_lint_criteria as L   # noqa: E402

# 文件名 → 该批**实际**犯过的缺陷类别（依据 plans/267 的追记）；空集 = 干净
LABELS = {
    "373-预注册-P7长度杠杆终局盘点-long2配额是不是空指令-2026-12-06.md": set(),
    "376-预注册-P6用池内合并样本重做2x2骨架乘配方-2026-12-06.md": set(),
    "377-预注册-P8补全2x4判别不数数还是冲突-2026-12-06.md": {"③"},   # 基线差当交互
    "380-预注册-B线P3句内高阶特征能否超过原八轴-2026-12-07.md": {"⑥"},  # 判据方向盲
    "384-预注册-edge_cv对分句口径的稳健性-2026-12-07.md": set(),
    "385-预注册-控制句长后edge_cv是否仍有区分力-2026-12-07.md": set(),   # 作废是因匹配残余，非判据缺陷
    "390-预注册-edge_cv与成品率的关系-2026-12-07.md": {"⑤"},   # 把臂级中位当单篇上限预测（追记已认）
    "391-预注册-edge_cv高分文档的来历与代价-2026-12-07.md": {"④"},      # 未控长度
    "392-预注册确认批-高edge_cv文档的Bc与S1代价-2026-12-07.md": set(),
    "393-预注册-S1代价是真代价还是句子组成假象-2026-12-07.md": set(),
    "395-预注册-人类兼得是否只在开篇窗口成立-2026-12-07.md": {"①"},
    "401-预注册-作者聚类后的不确定性-2026-12-07.md": {"⑥"},
}
ALL_RULES = ["①", "②", "③", "④", "⑤", "⑥", "⑦"]


def tags_of(path: Path):
    e, w = L.lint(path)
    out = set()
    for tag, _ in e + w:
        out.add(tag.strip()[:1])
    return out, e, w


def main() -> int:
    rows = []
    for name, want in LABELS.items():
        p = ROOT / "plans" / name
        if not p.exists():
            print("缺失 %s" % name[:20])
            continue
        got, e, w = tags_of(p)
        rows.append((name, want, got, len(e), len(w), sorted(got)))
        print("\n%s" % name[:44])
        print("   真值 %-10s 命中 %-14s %s" % ("".join(sorted(want)) or "—", "".join(sorted(got)) or "—",
              "ERROR %d WARN %d" % (len(e), len(w))))

    print("\n=== 逐规则（真值 vs 命中）===")
    print("规则   真阳  假阴  假阳  真阴   召全   专指")
    for r in ALL_RULES:
        tp = sum(1 for _, want, got, *_ in rows if r in want and r in got)
        fn = sum(1 for _, want, got, *_ in rows if r in want and r not in got)
        fp = sum(1 for _, want, got, *_ in rows if r not in want and r in got)
        tn = sum(1 for _, want, got, *_ in rows if r not in want and r not in got)
        rec = "%d/%d" % (tp, tp + fn) if (tp + fn) else "—"
        spec = "%d/%d" % (tn, tn + fp) if (tn + fp) else "—"
        print("%-4s  %4d  %4d  %4d  %4d   %-6s %-6s" % (r, tp, fn, fp, tn, rec, spec))

    covered = [r for r in ALL_RULES if any(r in w for _, w, *_ in rows)]
    missed = [r for r in ALL_RULES if r not in covered]
    print("\n有真值样本的规则：%s；无样本：%s" % ("".join(covered) or "—", "".join(missed) or "—"))
    print("覆盖到的真缺陷类别：%s" % "".join(sorted({r for _, w, *_ in rows for r in w})))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
