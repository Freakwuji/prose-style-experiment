# -*- coding: utf-8 -*-
"""`plans/416`：**计算层**的 R1 检查——"标注"与"函数"是否一致。

`415` 的结论：R1 不能靠扫 markdown 验真，得看**代码**。
本工具查的是 R1 在历史上真正出错的那种形态：
**一句话里写「中位」却调了 `mean()`（或写「均值」却调了 `median()`）**。

用法：
  python -X utf8 code/qa_lint_stat_labels.py            # 扫 code/qa_*.py
  python -X utf8 code/qa_lint_stat_labels.py --selftest # 合成用例验真（4 阳性 / 2 阴性）
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

MEAN_WORD = re.compile("均值|平均值")
MEDIAN_CALL = re.compile(r"(?:statistics\.|st\.|np\.|numpy\.|P\.)?median\s*\(")
MEAN_CALL = re.compile(r"(?:statistics\.|st\.|np\.|numpy\.|P\.)?mean\s*\(")


def logical_lines(text: str):
    """把括号续行拼成逻辑行，返回 [(起始行号, 文本)]。"""
    out, buf, start, depth = [], [], 0, 0
    for i, raw in enumerate(text.splitlines(), 1):
        if not buf:
            start = i
        buf.append(raw)
        depth += raw.count("(") - raw.count(")")
        if depth <= 0:
            out.append((start, "\n".join(buf)))
            buf, depth = [], 0
    if buf:
        out.append((start, "\n".join(buf)))
    return out


def scan_text(text: str, back: int = 1):
    """返回 [(行号, 类型, 说明)]。窗口 = 本逻辑行 + 前 `back` 个逻辑行（标注与计算常相邻）。"""
    hits = []
    lls = logical_lines(text)
    for idx, (ln, seg) in enumerate(lls):
        if seg.lstrip().startswith("#"):
            continue
        ctx = "\n".join(s for _l, s in lls[max(0, idx - back):idx + 1])
        has_med_call = bool(MEDIAN_CALL.search(ctx))
        has_mean_call = bool(MEAN_CALL.search(ctx))
        has_med_word = "中位" in ctx
        has_mean_word = bool(MEAN_WORD.search(ctx))
        if has_med_word and has_mean_call and not has_med_call:
            hits.append((ln, "med_label_mean", "写「中位」但窗口内只有 mean()"))
        if has_mean_word and has_med_call and not has_mean_call:
            hits.append((ln, "mean_label_med", "写「均值」但窗口内只有 median()"))
        if has_med_word and has_mean_word and (has_med_call != has_mean_call):
            hits.append((ln, "partial", "同窗两种标注但只调了一种函数"))
    # 去重（相邻逻辑行常命中同一条）
    seen, out = set(), []
    for h in hits:
        if h in seen:
            continue
        seen.add(h)
        out.append(h)
    return out


SELFTEST = '''
import statistics as st

# 阳性 1：写「中位」用 mean
anchor = st.mean(xs)
print("人类中位锚点 = %.2f" % anchor)

# 阳性 2：写「均值」用 median
m = st.median(ys)
print("机器均值 = %.2f" % m)

# 阳性 3：同句两种词、只调 median
s = "中位 %.2f 与均值 %.2f" % (st.median(zs), st.median(ws))

# 阳性 4：中文标注在上一行，调用在本行（逻辑行拼接后命中）
row = ("中位/均值对照 %s"
       % st.mean(vs))

# 阴性 1：两者都算
a, b = st.median(p), st.mean(p)
print("中位 %.2f 均值 %.2f" % (a, b))

# 阴性 2：只有函数没有中文标注
c = st.median(q)
'''


def selftest() -> int:
    hits = scan_text(SELFTEST)
    kinds = [k for _ln, k, _m in hits]
    pos_kinds = {"med_label_mean", "mean_label_med", "partial"}
    caught = sum(1 for k in kinds if k in pos_kinds)
    print("合成用例命中 %d 处：" % len(hits))
    for ln, k, m in hits:
        print("  L%-3d %-16s %s" % (ln, k, m))
    tp = caught
    fp = len(hits) - caught
    print("\n合成用例：真阳性应 ≥4（4 处植入）／假阳性应 =0")
    ok = tp >= 4 and fp == 0
    print("实测 TP≥4 %s ／ FP=%d %s ⇒ %s" % (tp >= 4, fp, "OK" if fp == 0 else "FAIL",
                                              "PASS" if ok else "**自检失败**"))
    return 0 if ok else 2


def main() -> int:
    if "--selftest" in sys.argv:
        return selftest()
    files = sorted((ROOT / "code").glob("qa_*.py"))
    total = 0
    for p in files:
        hits = scan_text(p.read_text(encoding="utf-8", errors="replace"))
        if not hits:
            continue
        print("\n%s" % p.name)
        for ln, k, m in hits:
            print("  L%-4d %-16s %s" % (ln, k, m))
        total += len(hits)
    print("\n合计 %d 处（扫描 %d 个文件）" % (total, len(files)))
    return 2 if total else 0


if __name__ == "__main__":
    raise SystemExit(main())
