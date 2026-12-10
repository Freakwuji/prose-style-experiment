# -*- coding: utf-8 -*-
"""`plans/921`：**交付主表 v4（五列）**生成器，修复盘缺陷 P3。0 calls。

列：claim ｜ 一句话结论 ｜ 证据 ｜ MDE/统计口径 ｜ 边界 ｜ 类型 ｜ 评级

选条（写死）：被 `plans/893` 或 `plans/407` 引用的编号 ∪ A500 起全部。

不用位置映射（历史行结构不统一），改内容判定：
  · 证据 = 含反引号路径的单元格
  · 评级 = 匹配 ^A/B/C/D 的最后一个单元格（排除 id 格）
  · 规模 = 匹配「N 篇/N 格/N calls」的短单元格
  · 结论 = 其余单元格里**最长**的那一格
类型：**边界**（措辞/适用性修正）｜**统计**（有 MDE/CI/p/n/pp）｜**工程**（calls/脚本/管道）。
"""
import os
import re
import sys
from pathlib import Path

ROOT = Path(".").resolve()
REG = ROOT / "plans/440-可引用结论总表v1-2026-12-09.md"
OUT = ROOT / "plans/921-交付主表v4-五列-claimx证据xMDEx边界x类型-2026-12-17.md"

lines = [l for l in REG.read_text(encoding="utf-8").split("\n") if re.match(r"^\| A\d+ \|", l)]
claims = {re.match(r"^\| (A\d+) \|", l).group(1): l for l in lines}
refs = set()
for f in ("plans/893-成品率配方交付主表v3定稿-四场景x三门x落窗x成本x语体档-2026-12-15.md",
          "plans/407-B线交付报告v4-2026-12-07.md"):
    refs |= set(re.findall(r"A(\d+)", (ROOT / f).read_text(encoding="utf-8")))
ALL = os.environ.get("QA_MASTER_ALL", "") == "1" or "--all" in sys.argv
pick = (sorted(claims, key=lambda a: int(a[1:])) if ALL else
        sorted([a for a in claims if int(a[1:]) >= 500 or a[1:] in refs],
               key=lambda a: int(a[1:])))


def clean(t, n):
    t = re.sub(r"\*\*|`", "", t)
    t = re.sub(r"\s+", " ", t).strip(" ｜|")
    return t if len(t) <= n else t[:n].rstrip() + "…"


def parse(row):
    cells = [c.strip() for c in row.strip().strip("|").split("|")]
    aid, rest = cells[0], cells[1:]
    # 先定位"结论格"：以 ** 开头的长格（排除 **N calls**、**A（…）** 这类短格）
    bold = [c for c in rest if c.startswith("**")
            and not re.fullmatch(r"\*\*([\d.]+\s*(calls|篇|格)|[ABCD][^*]{0,48})\*\*.*", c)]
    claim = max(bold, key=len) if bold else (max(rest, key=len) if rest else "—")
    rating = next((c for c in reversed(rest)
                   if c is not claim and re.match(r"^\**[ABCD]\**", c.strip()) and len(c) < 60), "—")
    ev = next((c for c in rest if "`" in c and c is not claim and c.count("**") < 2), "—")
    scale = next((c for c in rest
                  if c not in (claim, rating, ev)
                  and re.search(r"\d+\s*(篇|格|目录|次|calls|新题面)", c) and len(c) < 40), "—")
    others = [c for c in rest if c not in (claim, rating, ev, scale) and c]
    if ev == "—":
        # 老条目把路径写在正文里（没有反引号）：兜底抽取并补反引号
        found = re.findall(r"(?:plans|results|code)/[A-Za-z0-9_.\-/]+", " ".join(rest))
        found = [f.rstrip("、，。；/") for f in found]
        uniq = list(dict.fromkeys(found))[:3]
        if uniq:
            ev = "、".join("`%s`" % u for u in uniq)
    return aid, claim, others, ev, rating


def mde_of(body):
    m = re.findall(r"(MDE[^；;。|)]{0,34}|Wilson[^；;。|)]{0,22}|CI\s*\[[^\]]{0,22}\]|"
                   r"p\s*[≈=]\s*[0-9.]+|z\s*=\s*[0-9.]+|"
                   r"n=\d+(?:/\d+)*|\d+(?:\.\d+)?pp)", body)
    m = [x for x in m if len(x) > 3 and (re.search(r"\d", x) or x.startswith("Wilson"))]
    return clean("；".join(list(dict.fromkeys(m))[:3]), 80) if m else "—（非统计结论）"


def kind(claim):
    if "修正" in claim:
        return "边界"
    if re.search(r"MDE|CI|p≈|p=|±|\dpp|n=\d", claim):
        return "统计"
    if re.search(r"calls|脚本|工具|管道|幂等|入口|代码", claim):
        return "工程"
    return "边界"


def boundary(body):
    seg = [s.strip() for s in re.split(r"⇒|；", body) if s.strip()]
    keyed = [s for s in seg if re.search(r"边界|仅|不|未|限制|风险|纪律", s)]
    return clean(keyed[0] if keyed else "—", 110)


out = ["# 921 · 交付主表 v4（五列）：claim × 证据 × MDE × 边界 × 类型\n",
       "> 2026-12-17 19:50（北京）。**0 calls**，由 `code/qa_master921.py` 从 `plans/440` 自动重组。"
       "上承 `plans/912` 缺陷 **P3**：旧主表把「需 MDE 的统计结论」与「工程/边界结论」混在一起，"
       "读者无法一眼判断该不该要效应量。\n",
       "> 选条（写死）：① 被 `plans/893`/`plans/407` 引用的编号；② **A500 起全部**；"
       "`--all` 时=**全部编号**（当前版本见下表行数与 §类型分布）。"
       "类型：**边界**（措辞/适用性修正）｜**统计**（有 MDE/CI/p/n）｜**工程**（calls/脚本/管道）。"
       "**本表不新增编号，编号可回查 `plans/440`**。\n",
       "| claim | 一句话结论 | 证据 | **MDE / 统计口径** | **边界** | **类型** | 评级 |",
       "|---|---|---|---|---|---|---|"]
counts = {"统计": 0, "工程": 0, "边界": 0}
for a in pick:
    aid, claim, others, ev, rating = parse(claims[a])
    body = claim + " " + " ".join(others)
    k = kind(claim)
    counts[k] += 1
    out.append("| **%s** | %s | %s | %s | %s | **%s** | %s |" %
               (aid, clean(claim, 150), ev, mde_of(body),
                boundary(" ".join(others) or claim), k, clean(rating, 22)))
out += ["", "## 类型分布\n", "| 类型 | 条数 | 读法 |", "|---|---|---|",
        "| **统计** | %d | 引用必须同时给 MDE 列；升级/否定配方只认它 |" % counts["统计"],
        "| **工程** | %d | 看 calls 与代码路径；**不得当作语体证据** |" % counts["工程"],
        "| **边界** | %d | 只改措辞与适用范围，不用新批次「洗白」 |" % counts["边界"],
        "", "## 使用规则（写死）\n",
        "1. 引用**统计**结论必须同时引用 MDE 列，缺 MDE 视为未完成（`A201`）；",
        "2. **工程**结论不能支持「配方更好」这类语体判断；",
        "3. **边界**结论只能改措辞；",
        "4. 本表与 `plans/440` 一一对应，编号不增不减。"]
sys.path.insert(0, os.path.join(str(ROOT), "code"))
from qa_truthguard import guard_write_text                 # A617 写前守卫（本文件产物是 markdown，走文本守卫）
guard_write_text(str(OUT), "\n".join(out) + "\n")
print("rows=%d 统计=%d 工程=%d 边界=%d" % (len(pick), counts["统计"], counts["工程"], counts["边界"]))
