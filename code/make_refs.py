import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
rows = json.loads((ROOT / "docs" / "literature.json").read_text(encoding="utf-8"))

DIRS = {
    "A": "人机判别 / AI 文本检测",
    "B": "文体计量 / 作者归属",
    "C": "风格迁移与作者风格模仿",
    "D": "指令遵循与提示预算",
    "E": "后训练与输出多样性",
    "F": "长篇与长上下文生成",
    "G": "中文文本与中文 LLM",
}

out = ["# 参考文献（62 条，全部来自 API 返回并逐条验证）\n"]
for d in "ABCDEFG":
    sel = [r for r in rows if r["direction"] == d]
    if not sel:
        continue
    out.append(f"\n## {d} · {DIRS[d]}（{len(sel)} 条）\n")
    for r in sorted(sel, key=lambda x: -int(x.get("year") or 0)):
        auth = ", ".join(r.get("authors", [])[:3]) or "—"
        venue = r.get("venue") or "—"
        out.append(
            f"- **{r['id']}** · {r['title']} · {auth} · {venue} · {r.get('year')} · 等级 {r['evidence_grade']}\n"
            f"  - 可用于：{r['claim_usable_for']}\n"
            f"  - {r['url']}"
        )
text = "\n".join(out) + "\n"
(ROOT / "docs" / "references.md").write_text(text, encoding="utf-8")
print(f"生成 {len(rows)} 条 → docs/references.md")
