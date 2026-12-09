# -*- coding: utf-8 -*-
"""`plans/843`：**C3 机械修复器**——删掉「上句尾词=下句首词」的重复首词。**0 calls**。

用法：python -X utf8 code/qa_c3fix.py            # 四场景 880 稿
"""
from __future__ import annotations

import json
import os
import re
import statistics as st
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import band_twoside as BS          # noqa: E402
import gen_pool_n19 as G           # noqa: E402
from cue_detect import cue_c3, STOP  # noqa: E402
from defect_axes import overlap, hz  # noqa: E402
from qa_trim import trim            # noqa: E402

POOL = os.path.join(ROOT, "results", "pool_n19")
WIN, GATE, BAND = (764, 809), (600, 900), (39.13, 78.26)
CHUNK = re.compile(r"[^，、；：。！？!?\n]+[，、；：。！？!?\n]*")


def split_chunks(t: str):
    """返回 (前缀空白, [(content, delim)…], 后缀) —— 保留原文一切字符。"""
    out = []
    pos = 0
    for m in CHUNK.finditer(t):
        if m.start() > pos:
            out.append((t[pos:m.start()], ""))       # 纯空白/标点
        s = m.group(0)
        mm = re.match(r"([^，、；：。！？!?\n]*)([，、；：。！？!?\n]*)$", s)
        out.append((mm.group(1), mm.group(2)))
        pos = m.end()
    if pos < len(t):
        out.append((t[pos:], ""))
    return out


def delete_hanzi_prefix(content: str, k: int) -> str:
    """删掉 content 开头的 k 个汉字（只删汉字，跳过非汉字字符）。"""
    n = 0
    for i, ch in enumerate(content):
        if "\u4e00" <= ch <= "\u9fff":
            n += 1
            if n == k:
                return content[i + 1:]
    return content


def fix_once(text: str):
    """一轮修复：返回 (新文本, 修复条数, 删除汉字数)。"""
    parts = split_chunks(text)
    # 句子边界：delim 含 。！？ 视为句末
    sent_groups, cur = [], []
    for idx, (c, d) in enumerate(parts):
        cur.append(idx)
        if any(x in d for x in "。！？!?"):
            sent_groups.append(cur)
            cur = []
    if cur:
        sent_groups.append(cur)
    fixed = 0
    cut = 0
    for g in sent_groups:
        for x, y in zip(g, g[1:]):
            a = hz(parts[x][0])
            b = hz(parts[y][0])
            if not a or not b:
                continue
            k = overlap(a, b, 1)
            if not k:
                continue
            if k == 1 and (a[-1] in STOP or b[0] in STOP):
                continue
            c, d = parts[y]
            parts[y] = (delete_hanzi_prefix(c, k), d)
            fixed += 1
            cut += k
    return "".join(c + d for c, d in parts), fixed, cut


def fix(text: str, max_pass: int = 5):
    tot_fix = tot_cut = 0
    for _ in range(max_pass):
        if cue_c3(text)[0] == 0:
            break
        text, f, c = fix_once(text)
        tot_fix += f
        tot_cut += c
        if f == 0:
            break
    return text, tot_fix, tot_cut


def gates(t):
    n = G.CJK(t)
    v = BS.feat(t)["O3c"]
    c = cue_c3(t)[0]
    lg, ib, c3 = GATE[0] <= n <= GATE[1], BAND[0] <= v <= BAND[1], c == 0
    return dict(n=n, win=WIN[0] <= n <= WIN[1], sw=bool(lg and c3 and ib), c3=c3, band=ib, O3c=v)


def main() -> int:
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("--suffix", default="")
    ap.add_argument("--scenes", default="1,2,3,4")
    ap.add_argument("--out", default="qa_c3fix.json")
    args = ap.parse_args()
    res = {}
    print("%-5s %4s |%7s |%13s |%14s |%10s |%9s" %
          ("场景", "篇", "违规/篇", "C3=0 原→修", "∧ 原→修", "落窗 原→修", "删字数"))
    print("-" * 78)
    for sc in [int(x) for x in args.scenes.split(",")]:
        d = os.path.join(POOL, "a_s%d_sent880%s" % (sc, args.suffix))
        if not os.path.isdir(d):
            continue
        pref = "s%dc" % sc
        viol, c0, c1, a0, a1, w0, w1, cuts, n0, n1, b0, b1 = [], [], [], [], [], [], [], [], [], [], [], []
        for f in sorted(os.listdir(d)):
            if not re.match(r"%s\d+_r1\.md$" % pref, f):
                continue
            with open(os.path.join(d, f), encoding="utf-8-sig") as fh:
                t = fh.read().strip()
            if not t:
                continue
            t = trim(t)                       # 先修剪（长度），再修 C3
            before = gates(t)
            viol.append(before["c3"])
            t2, f1, k1 = fix(t)
            after = gates(trim(t2))           # 修完再修剪一次（删字可能掉出窗口下沿）
            c0.append(1.0 if before["c3"] else 0.0)
            c1.append(1.0 if after["c3"] else 0.0)
            a0.append(1.0 if (before["sw"] and before["win"]) else 0.0)
            a1.append(1.0 if (after["sw"] and after["win"]) else 0.0)
            w0.append(1.0 if before["win"] else 0.0)
            w1.append(1.0 if after["win"] else 0.0)
            b0.append(1.0 if before["band"] else 0.0)
            b1.append(1.0 if after["band"] else 0.0)
            cuts.append(k1)
            n0.append(before["n"])
            n1.append(after["n"])
        if not c0:
            continue
        print("%-5d %4d |%7.1f |%6.1f→%5.1f%% |%7.1f→%5.1f%% |%7.1f→%5.1f%% |%7.1f→%5.1f%% |%9.1f" %
              (sc, len(c0), st.mean(viol), 100 * st.mean(c0), 100 * st.mean(c1),
               100 * st.mean(a0), 100 * st.mean(a1), 100 * st.mean(w0), 100 * st.mean(w1),
               100 * st.mean(b0), 100 * st.mean(b1), st.mean(cuts)))
        res["s%d" % sc] = dict(n=len(c0), viol_mean=round(st.mean(viol), 2),
                               c3zero0=round(st.mean(c0), 4), c3zero1=round(st.mean(c1), 4),
                               sw0=round(st.mean(a0), 4), sw1=round(st.mean(a1), 4),
                               win0=round(st.mean(w0), 4), win1=round(st.mean(w1), 4),
                               cut=round(st.mean(cuts), 2), len0=round(st.mean(n0), 1),
                               len1=round(st.mean(n1), 1))
    json.dump(res, open(os.path.join(ROOT, "results", args.out), "w", encoding="utf-8"),
              ensure_ascii=False, indent=1)
    print("→ results/%s" % args.out)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
