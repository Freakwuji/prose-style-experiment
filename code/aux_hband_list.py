# -*- coding: utf-8 -*-
"""生成 `协作/H带-改写清单.md`：plans/ 里「H」字面用法的三分类清单。

起因：收件箱 Q1 主会话答复「采纳，并在每处首次出现时加注」，要求辅助侧
「把含『H 带』的段落位置（文件:行）列出来发到本块」，且**只给清单、不直接改**
（`plans/` 是主会话的块）。本脚本只读 `plans/*.md`，不写 `plans/`。

三分类不是按字符串分的，是按**语义**分的——同一个字面 `H` 在 `plans/` 里
至少指三样东西，混改会改坏：
  甲 「H 带」统计带（本文要保留的写法）；
  乙 单字 H 但语义是**带**（需补「带」）；
  丙 单字 H 但语义是**判者问句/H 帧**（需补「帧」）；
  丁 假阳性：H1–H4 假设、G/H 两臂、HA/HB 臂名——**不要动**。
乙丙两张表是人工判读后写死的（判读依据写在各行备注里），不用正则猜。

用法：python -X utf8 code/aux_hband_list.py
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PLANS = ROOT / "plans"
OUT = ROOT / "协作" / "H带-改写清单.md"
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

PAT_BAND = re.compile(r"H\s*带")
BARE = re.compile(r"(?<![A-Za-z0-9_])H(?![A-Za-z0-9_\u4e00-\u9fff])")

# 人工判读：单字 H 语义为「带」的行（文件, 行号）→ 备注
AS_BAND = {
    ("25-轮次小结-R5-2026-12-02.md", 50): "「1c L 8.0% / H 1.0%」= 1c 在 H 带的自检拒绝率",
    ("30-预注册-2026-12-02-语料与题包.md", 84): "「每个结论标带（H/L）」",
    ("31-小结-2026-12-02-语料与题包.md", 4): "「结论标带（H / L）」",
    ("31-小结-2026-12-02-语料与题包.md", 24): "「L≠H 只有三轴在重采样下…」",
    ("31-小结-2026-12-02-语料与题包.md", 330): "表头「L IQR / H IQR」两带对比",
    ("31-小结-2026-12-02-语料与题包.md", 339): "「像 H 不像 L」= 落入哪条带",
    ("31-小结-2026-12-02-语料与题包.md", 340): "「在 L 与 H 之间整段重叠」「不能用来判带」",
    ("64-口径更正-L带与H带-2026-12-03.md", 54): "「目标作者带（L）与人类带（H）」",
    ("64-口径更正-L带与H带-2026-12-03.md", 56): "「recompute_14axes_H.json（H）」",
    ("65-R105复现率-2026-12-03.md", 29): "「H 在带 8 → 13」",
    ("70-条件带失败-2026-12-03.md", 33): "「H 池的 P95」",
    ("70-条件带失败-2026-12-03.md", 40): "「H 池 P10–P90」",
}

# 人工判读：单字 H 语义为「判者问句 / H 帧」的行
AS_FRAME = {
    ("00-goal.md", 323): "v3.11「判读粒度与 H 出局」——H 指判者问句，不是带",
    ("00-goal.md", 328): "v3.6「禁止用…（H）」= 问句简称",
    ("31-小结-2026-12-02-语料与题包.md", 2560): "「只能用 L（H 已永久出局）」= 问句出局（与同文件 193 行的带不同命运）",
    ("31-小结-2026-12-02-语料与题包.md", 2616): "「原文胜 100%(L)/95.8%(H)」= 两个判者问句",
    ("31-小结-2026-12-02-语料与题包.md", 2710): "「H 出局、L 只报方向」= 问句",
    ("46-轮次小结-R43-R65-2026-12-02.md", 25): "「H 问句下生成文能胜过真人」",
    ("46-轮次小结-R43-R65-2026-12-02.md", 27): "「H 问句必须排除」",
    ("46-轮次小结-R43-R65-2026-12-02.md", 77): "「H 问句只测了 deepseek 一个判者」",
    ("48-轮次小结-R82-R85-2026-12-02.md", 30): "「H 问句在两个真人之间打平」",
    ("48-轮次小结-R82-R85-2026-12-02.md", 71): "「H 问句的读数在…两地都复现」",
    ("49-收尾综合-R82-R97-2026-12-02.md", 1): "标题「H 问句是倒置的」",
    ("49-收尾综合-R82-R97-2026-12-02.md", 4): "「L/H 问句正文如下」",
    ("49-收尾综合-R82-R97-2026-12-02.md", 8): "「H（「更像一位人类作家」）」",
    ("49-收尾综合-R82-R97-2026-12-02.md", 29): "小节标题「H 问句：倒置的检测器」",
    ("49-收尾综合-R82-R97-2026-12-02.md", 35): "「H 在当前判者手里…」",
    ("49-收尾综合-R82-R97-2026-12-02.md", 83): "「所有『H 问句方向反了』的判断」",
    ("49-收尾综合-R82-R97-2026-12-02.md", 88): "「先解决 H 的反常」",
    ("53-判读粒度与段落维度-2026-12-02.md", 24): "小节标题「L 稳健、H 反向」",
    ("53-判读粒度与段落维度-2026-12-02.md", 46): "「H 永久出局」",
    ("53-判读粒度与段落维度-2026-12-02.md", 55): "「整篇判读下 H 仍反向」",
    ("58-判者迁移官方API与等长模型对照-2026-12-02.md", 58): "「旧结论（H 出局…）」",
}

# 假阳性提示：这些 H 不是带也不是帧，别改
FALSE_POS = [
    ("01-topic.md, 03-experiments.md, 05-m3-m4.md, 06-next.md", "H1–H4 是假设编号"),
    ("16-Zenodo对表与三根新轴.md:161–162, 17-…:65, 18-…:105, 20-…:26", "G/H 是两个**臂**（材料来源），不是带"),
    ("09-repetition-experiment.md:715–755", "HA/HB/IA/JA 是**配方编号**"),
    ("03-experiments.md:111", "「H 统计量」= Kruskal-Wallis 的 H"),
]


def esc(s: str) -> str:
    return s.replace("|", "\\|")


def main() -> None:
    rows: list[tuple[str, int, str]] = []
    per: dict[str, int] = {}
    for p in sorted(PLANS.glob("*.md")):
        for i, line in enumerate(p.read_text(encoding="utf-8", errors="replace").splitlines(), 1):
            if PAT_BAND.search(line):
                rows.append((p.name, i, line.strip()))
                per[p.name] = per.get(p.name, 0) + len(PAT_BAND.findall(line))

    total = sum(per.values())
    bands = sorted(set(range(1, len(rows) + 1)))

    out: list[str] = []
    w = out.append
    w("# `plans/` 里「H」字面用法清单（辅助侧 → 主会话）")
    w("")
    w("> 应答收件箱 Q1。**只给清单，未改 `plans/` 任何文件**（那是主会话的块）。")
    w("> 生成脚本：`code/aux_hband_list.py`（只读，可重跑复现）。")
    w("> 生成时间：2026-12-03 19:2x（R198 同一提交）。")
    w("")
    w(f"**总量**：「H 带」出现在 **{len(rows)} 行 / {total} 次 / {len(per)} 个文件**。")
    w("但按字符串找会改坏东西——同一个字面 `H` 在 `plans/` 里至少指四样，"
      "所以下面按**语义**分甲乙丙丁四表。甲乙丙都要改，**丁不要动**。")
    w("")
    w("---")
    w("")
    w("## 甲 · 已是「H 带」（{0} 行，{1} 次）——保留写法，按你的计划就地加注".format(len(rows), total))
    w("")
    w("按文件聚合（逐行明细见文末附录）：")
    w("")
    w("| 文件 | 次数 |")
    w("|---|---:|")
    for k, v in sorted(per.items(), key=lambda kv: -kv[1]):
        w(f"| `plans/{esc(k)}` | {v} |")
    w("")
    w("**建议优先加注的三处**（首现处，语境最容易混淆）：")
    w("")
    w("1. `plans/00-goal.md:193` — 定义行，紧跟其后 196 行就是「禁止用 H 带评判『像不像刘慈欣』」；")
    w("2. `plans/64-口径更正-L带与H带-2026-12-03.md` — 整篇在讲两条带，2 次/行的密度最高；")
    w("3. `plans/88` / `plans/89` 若后续补写，首次出现时带一句后缀。")
    w("")
    w("---")
    w("")
    w("## 乙 · 单字 `H`，但语义是**带**（{0} 行）——建议补成「H带」".format(len(AS_BAND)))
    w("")
    w("| 位置 | 原文片段 | 判读依据 |")
    w("|---|---|---|")
    for (f, n), note in AS_BAND.items():
        src = ""
        p = PLANS / f
        if p.exists():
            ls = p.read_text(encoding="utf-8", errors="replace").splitlines()
            if 0 < n <= len(ls):
                src = ls[n - 1].strip()[:70]
        w(f"| `plans/{esc(f)}:{n}` | {esc(src)} | {esc(note)} |")
    w("")
    w("---")
    w("")
    w("## 丙 · 单字 `H`，但语义是**判者问句 / H 帧**（{0} 行）——建议补成「H 帧」".format(len(AS_FRAME)))
    w("")
    w("| 位置 | 原文片段 | 判读依据 |")
    w("|---|---|---|")
    for (f, n), note in AS_FRAME.items():
        src = ""
        p = PLANS / f
        if p.exists():
            ls = p.read_text(encoding="utf-8", errors="replace").splitlines()
            if 0 < n <= len(ls):
                src = ls[n - 1].strip()[:70]
        w(f"| `plans/{esc(f)}:{n}` | {esc(src)} | {esc(note)} |")
    w("")
    w("**这一表里有一对必须分开的**：")
    w("")
    w("- `plans/00-goal.md:193` 与 `plans/31…:2560`：前者说「H 带」是统计带、后者说「H 已永久出局」。"
      "**同一字母、相反命运**——带没出局，出局的是问句。现在两句都只写一个 H，未来必被读成矛盾。")
    w("- `plans/00-goal.md:323`（v3.11「H 永久出局」）与 `plans/00-goal.md:325`（v3.9「H 带」语境）相邻两行。")
    w("")
    w("---")
    w("")
    w("## 丁 · 假阳性——**不要改**".format())
    w("")
    w("| 位置 | 实际含义 |")
    w("|---|---|")
    for loc, note in FALSE_POS:
        w(f"| {esc(loc)} | {esc(note)} |")
    w("")
    w("---")
    w("")
    w(f"## 附录 · 甲表逐行明细（{len(rows)} 行）")
    w("")
    w("| # | 位置 | 原文片段 |")
    w("|---:|---|---|")
    for i, (f, n, line) in enumerate(rows, 1):
        w(f"| {i} | `plans/{esc(f)}:{n}` | {esc(line[:90])} |")
    w("")
    w("附：`H带`（无空格）{0} 次、`H 带`（有空格）{1} 次——两种写法目前混用，"
      "建议统一为有空格版（与「H 帧」「L 带」一致）。".format(
          sum(1 for _, _, l in rows if "H带" in l),
          sum(1 for _, _, l in rows if re.search(r"H\s+带", l))))
    w("")

    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text("\n".join(out), encoding="utf-8")
    print(f"→ {OUT.relative_to(ROOT)}  （甲 {len(rows)} 行 / 乙 {len(AS_BAND)} / 丙 {len(AS_FRAME)}）")


if __name__ == "__main__":
    main()
