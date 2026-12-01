# -*- coding: utf-8 -*-
"""机械核查 reg21 提示词里的硬约束。用法: python check_style.py <file>
输出: 字数、句/分句统计、分句起头比例、接缝违规、的的定语、而/但计数、数字出现处。
"""
import re
import sys

PUNCT = set("，。；：？！、\n\r\t 　")
CLAUSE_SEP = "，。；：？！\n"
SENT_SEP = "。？！\n"
STARTER_SINGLE = set("他它这那其但而")
STARTER_WORDS = ("于是", "所以", "不过", "然而", "而且", "但是")
NUMERALS = re.compile(r"[0-9０-９一二三四五六七八九十百千万亿零八两半俩]")


def main(path):
    text = open(path, encoding="utf-8").read().strip()
    n_all = len(re.sub(r"\s", "", text))
    hanzi = len(re.findall(r"[\u4e00-\u9fff]", text))
    print(f"== {path}")
    print(f"非空白字符: {n_all}   汉字: {hanzi}")

    sentences = [s for s in re.split("[" + SENT_SEP + "]", text) if s.strip()]
    print(f"句子数: {len(sentences)}")

    # 分句：按标点切，保留位置以便分析接缝
    clauses = []
    for sent in sentences:
        parts = [p for p in re.split("[" + CLAUSE_SEP + "]", sent) if p.strip()]
        clauses.extend(parts)
    print(f"分句数: {len(clauses)}   平均每句分句: {len(clauses)/max(1,len(sentences)):.2f}")

    # 接缝
    total = len(clauses) - 1
    starter_cnt = 0
    bad_start = []   # 上一个分句末字出现在下一分句前两字
    bad_word = []
    for i in range(len(clauses) - 1):
        a, b = clauses[i].strip(), clauses[i + 1].strip()
        if not a or not b:
            continue
        head2 = b[:2]
        started = (b[0] in STARTER_SINGLE) or b.startswith(STARTER_WORDS)
        if started:
            starter_cnt += 1
        last_ch = a[-1]
        if last_ch in head2:
            bad_start.append((i, a[-6:], b[:4]))
        # 上一分句末二字（词）整词出现在下一分句前两字里
        if len(a) >= 2 and a[-2:] in head2:
            bad_word.append((i, a[-6:], b[:4]))
    print(f"接缝数: {total}   代词/连词起头: {starter_cnt} ({starter_cnt/max(1,total)*100:.0f}%)")
    if "--dump" in sys.argv:
        for i in range(len(clauses) - 1):
            a, b = clauses[i].strip(), clauses[i + 1].strip()
            started = (b[0] in STARTER_SINGLE) or b.startswith(STARTER_WORDS)
            print(f"   {'OK ' if started else '-- '}#{i} {a[-8:]} | {b[:8]}")
    if bad_start:
        print(f"!! 末字撞前两字 {len(bad_start)} 处:")
        for i, x, y in bad_start:
            print(f"   #{i} ...{x} | {y}...")
    else:
        print("接缝末字: 无撞")
    if bad_word:
        print(f"!! 末词撞前两字 {len(bad_word)} 处:")
        for i, x, y in bad_word:
            print(f"   #{i} ...{x} | {y}...")

    # 的……的 定语（3-8字间隔，中间无标点）
    dy = []
    for m in re.finditer(r"的([^，。；：？！、\n]{3,8})的", text):
        dy.append(m.group(0))
    print(f"的…的 定语数: {len(dy)}")
    for d in dy:
        print(f"   {d}")

    print(f"而: {text.count('而')}   但: {text.count('但')}")

    nums = [(m.start(), text[max(0, m.start() - 8):m.start() + 8]) for m in NUMERALS.finditer(text)]
    print(f"数字/量词字符出现: {len(nums)} 处")
    for pos, ctx in nums:
        print(f"   @{pos}: ...{ctx}...")

    if re.search(r"不是[^。]{0,20}[，,]\s*是", text):
        print("!! 出现 不是……是…… 句式")


if __name__ == "__main__":
    main(sys.argv[1])
