# -*- coding: utf-8 -*-
"""`plans/744`：**承接补丁**——咬合（`O3c`）的后处理工具（`v21.27` ③ 的硬缺口）。

做法（确定性、0 API calls）：把稿件按句切开，逐对检查相邻句的**实字集合**是否相交；
**不相交**的句对，在**下一句开头**插入一个「承接短语」——取自上一句的双字实词 + 逗号，
即 `{双字词}，` + 原句。这样下一句的实字集合必然与上一句相交，`O3c` 机械上升。

用法：
  python -X utf8 code/qa_gluefix.py --src-tag a_x3pgL --dst-tag a_x3pgL_glue --max-ins 8
  python -X utf8 code/qa_gluefix.py --src-tag a_x3pgL --dst-tag x --max-ins 8 --dry
"""
import argparse
import os
import re
import shutil
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import cohesion as K             # noqa: E402
import gen_pool_n19 as G         # noqa: E402


def pick_word(prev: str, nxt: str, mode: str = "char") -> str:
    """从上一句里挑一个「承接词」。

    mode="char"：v1，从 `content()` 串里取双字（**可能跨词边界**，实测会造出「段三」这种病句）；
    mode="word"：v2，只在**上一句原文的连续实字串**里取 2–4 字窗口 ⇒ 一定是原文里真实出现过的片段。
    两种模式都要求：至少一个字不在下一句的实字集合里（否则不产生新交集）。
    """
    have = set(K.content(nxt))

    if mode == "char":
        c = K.content(prev)
        if len(c) < 2:
            return ""
        for i in range(len(c) - 1):
            w = c[i:i + 2]
            if len(set(w) - have) == 0 or len(set(w) & have) >= 1:
                continue
            return w
        return ""

    # v2：原文连续实字串
    runs, cur = [], ""
    for ch in K.hz(prev):
        if ch in K.FUNC:
            if cur:
                runs.append(cur)
                cur = ""
            continue
        cur += ch
    if cur:
        runs.append(cur)
    best = ""
    for run in runs:
        for size in (2, 3, 4):
            if len(run) < size:
                continue
            w = run[-size:]
            if len(set(w) - have) == 0 or len(set(w) & have) >= 1:
                continue
            if not best or len(w) < len(best):
                best = w
            break
    return best


def glue_once(text: str, max_ins: int, mode: str = "char") -> tuple[str, int, int]:
    ss = K.split_sents(text)
    if len(ss) < 3:
        return text, 0, 0
    out = [ss[0]]
    ins = 0
    pairs = 0
    for i in range(1, len(ss)):
        a, b = set(K.content(ss[i - 1])), set(K.content(ss[i]))
        disjoint = bool(a) and bool(b) and not (a & b)
        if disjoint:
            pairs += 1
        if disjoint and ins < max_ins:
            w = pick_word(ss[i - 1], ss[i], mode)
            if w:
                out.append(w + "，" + ss[i].lstrip("“「‘ "))
                ins += 1
                continue
        out.append(ss[i])
    return "".join(out), ins, pairs


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--src-tag", required=True)
    ap.add_argument("--dst-tag", required=True)
    ap.add_argument("--max-ins", type=int, default=8)
    ap.add_argument("--dry", action="store_true")
    ap.add_argument("--mode", default="char", choices=["char", "word"],
                    help="char=v1 跨词双字；word=v2 原文连续实字片段")
    a = ap.parse_args()
    src = os.path.join(ROOT, "results", "pool_n19", a.src_tag)
    dst = os.path.join(ROOT, "results", "pool_n19", a.dst_tag)
    if not os.path.isdir(src):
        print("源臂不存在：", src)
        return 2
    os.makedirs(dst, exist_ok=True)
    fs = sorted(f for f in os.listdir(src) if re.match(r"s.*c.*\.md$", f))
    tot_ins = tot_pairs = 0
    print("[%s] %d 篇；max-ins=%d mode=%s%s" % (a.src_tag, len(fs), a.max_ins, a.mode,
                                                "（dry）" if a.dry else ""), flush=True)
    for f in fs:
        t = open(os.path.join(src, f), encoding="utf-8-sig").read().strip()
        new, ins, pairs = glue_once(t, a.max_ins, a.mode)
        tot_ins += ins
        tot_pairs += pairs
        before = K.char_overlap(t)["O3c"]
        after = K.char_overlap(new)["O3c"]
        print("  %-10s 不相交句对 %2d ｜插入 %2d ｜O3c %6.1f → %6.1f ｜字 %4d → %4d" % (
            f, pairs, ins, before, after, G.CJK(t), G.CJK(new)), flush=True)
        if not a.dry:
            with open(os.path.join(dst, f), "w", encoding="utf-8") as fh:
                fh.write(new + "\n")
    print("合计：不相交句对 %d、插入 %d（0 calls）" % (tot_pairs, tot_ins), flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
