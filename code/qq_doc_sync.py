# -*- coding: utf-8 -*-
"""清单口径闸（第 22 道）：把「文档里抄写的计数」与「文件里的真值」现读现比。

为什么加：2026-12-10 心跳的 B 段（校验 `docs/投稿清单.md`）一眼扫出三处**过期抄写**——
表 5 写着 22 行（实为 23 = 预注册 16 + 事后 7）、两页摘要写着 3192/3200（实为 3195）、
判定总量算式全靠手加。这类数每改一次稿就漂一次，而正文闸门只管正文不管清单。
规则：**能从文件读出来的一律不许在文档里说了算**；文档里的数字必须等于现读值，否则退出码 1。

用法：python -X utf8 code/qq_doc_sync.py
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
QD = ROOT / "docs" / "投稿清单.md"
TB = ROOT / "paper" / "B线" / "tables.md"
MN = ROOT / "paper" / "B线" / "main.md"
TP = ROOT / "docs" / "外审摘要-两页.md"
fails: list[str] = []


def rd(p: Path) -> str:
    return p.read_text(encoding="utf-8")


def eq(what: str, doc_val, truth_val) -> None:
    if doc_val is None:
        fails.append("%s：清单里**找不到**这个数（该写却没写）" % what)
    elif str(doc_val) != str(truth_val):
        fails.append("%s：清单写 %s，文件实为 %s" % (what, doc_val, truth_val))
    else:
        print("✅ %-22s = %s（现读一致）" % (what, truth_val))


def main() -> int:
    if not QD.exists():
        print("❌ 缺 %s" % QD)
        return 1
    qd, tb, mn = rd(QD), rd(TB), rd(MN)

    # 1. 表 5 的行数与来源拆分
    m = re.search(r"预注册\s*(\d+)\s*条\s*\+\s*事后登记\s*(\d+)\s*条，共\s*(\d+)\s*行", tb)
    if not m:
        raise SystemExit("❌ tables.md 表头读不出「预注册 N 条 + 事后登记 M 条，共 K 行」")
    pre, post, rows = (int(x) for x in m.groups())
    if pre + post != rows:
        fails.append("tables.md 自身不自洽：%d + %d ≠ %d" % (pre, post, rows))
    d = re.search(r"表 5（\*\*(\d+) 行\*\*\s*= 预注册 (\d+) \+ 事后登记 (\d+)）", qd)
    eq("表 5 行数", d and d.group(1), rows)
    eq("表 5 预注册条数", d and d.group(2), pre)
    eq("表 5 事后登记条数", d and d.group(3), post)

    # 2. 两页摘要的字数余量
    n = len(re.sub(r"\s", "", rd(TP)))
    d2 = re.search(r"两页摘要 \*\*(\d+)/3200 非空白字符\*\*", qd)
    eq("两页摘要非空白字符", d2 and d2.group(1), n)

    # 3. 正文 §6 的条数（清单若引用条号，最大值不得越界）
    sec6 = mn.split("## 6　局限")[1].split("## 7　复现")[0] if "## 6　局限" in mn else ""
    n6 = len(re.findall(r"^\d+\. \*\*", sec6, re.M))
    cited = [int(x) for x in re.findall(r"§6 第 (\d+) 条", qd)]
    if cited and max(cited) > n6:
        fails.append("清单引用了 §6 第 %d 条，但正文 §6 只有 %d 条" % (max(cited), n6))
    else:
        print("✅ %-22s = %d 条（清单引用最大 %s）" % ("正文 §6 条数", n6, max(cited) if cited else "无"))

    # 4. 判定总量：算式必须自己加得平，且清单/正文一致
    d3 = re.search(r"全文判定总量 = ([\d +]+?) = \*\*([\d ]+) 次\*\*", mn)
    if not d3:
        fails.append("正文 §2.2 的判定总量算式读不出（格式变了？该闸要跟着改）")
    else:
        addends = [int(x.replace(" ", "")) for x in d3.group(1).split("+")]
        stated = int(d3.group(2).replace(" ", ""))
        if sum(addends) != stated:
            fails.append("判定总量加不平：%s = %d，但写的是 %d"
                         % (" + ".join(map(str, addends)), sum(addends), stated))
        else:
            print("✅ %-22s = %d（%d 个加数现加）" % ("全文判定总量", stated, len(addends)))
        if str(stated) not in re.sub(r"[ ,]", "", qd):
            fails.append("清单里没有全文判定总量 %d（正文改了清单没跟上）" % stated)
        else:
            print("✅ %-22s 已抄入清单（去空格后命中）" % "判定总量入清单")

    # 5. plans/ 短号引用索引：正文每个 plans/<号> 必须在 docs/plans-索引.md 左列有一行，
    #    且右列写出的文件必须真实存在（plans/ 有 278 个重号，短号本身无法定位到文件）
    idx = ROOT / "docs" / "plans-索引.md"
    if not idx.exists():
        fails.append("缺 docs/plans-索引.md（正文里有 plans/ 短号引用时必须登记索引）")
    else:
        it = rd(idx)
        refs = sorted(set(re.findall(r"plans/([0-9]{2,4}[a-z]?)", mn)))
        rows_idx = {}
        for line in it.splitlines():
            mm = re.match(r"\|\s*`plans/([0-9]{2,4}[a-z]?)`\s*\|", line)
            if mm:
                rows_idx[mm.group(1)] = line
        miss = [r for r in refs if r not in rows_idx]
        if miss:
            fails.append("索引缺这些引用：%s" % "、".join("plans/" + r for r in miss))
        badf = []
        for r, line in rows_idx.items():
            for fn in re.findall(r"`([^`]+\.(?:md|txt))`", line):
                if not (ROOT / "plans" / fn).exists():
                    badf.append("plans/%s → %s" % (r, fn))
        if badf:
            fails.append("索引右列有不存在文件：%s" % "；".join(badf))
        if not miss and not badf:
            print("✅ %-22s 正文 %d 个短号全部有登记，右列文件全部存在"
                  % ("plans 引用索引", len(refs)))

    for f in fails:
        print("❌", f)
    if fails:
        print("\n修法：改**文档里的抄写**去对齐文件真值；若真值本身不对，那是上游闸的事，别在这里改数。")
        return 1
    print("清单口径一致：全部现读项对账通过（逐项见上，不再自报项数——会漂）。")
    return 0


if __name__ == "__main__":
    sys.exit(main())
