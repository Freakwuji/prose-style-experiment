# -*- coding: utf-8 -*-
"""把评者的划线批注投影回原文，检验「他们指认的句子」是不是我们测的那几个轴。

为什么做这件事：人评是终点指标，但「为什么觉得假」通常以批注形式留在线下。
如果不把批注投影回文本仪器，我们无法知道**我们测的轴**（A 助词省略 / Bc 无主小句 /
C 比喻 / Ds 顶针）与**人真正看见的线索**是不是同一件事。
反过来若批注集中在别的现象（语序、八股短句、对话逻辑），说明仪器测错了对象。

用法：
    python -X utf8 code/anno_probe.py --wave 3
    python -X utf8 code/anno_probe.py --wave 3 --uid emx7i00pov41ru3 --show
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

from defect_axes import CJK, detect   # noqa: E402
from make_board import rows_of       # noqa: E402


def per_k(text: str) -> dict:
    """每千汉字密度；句子很短也照算（`rates()` 对 <200 汉字一律返回 0，不能用于句子级）。"""
    d = detect(text)
    h = max(d["hanzi"], 1)
    return {ax: 1000.0 * len(d["hit"][ax]) / h for ax in d["n"]}, d

SENT_END = re.compile(r"[。！？；…\n]")


def sentence_at(text: str, pos: int) -> tuple[int, int]:
    """返回包含 pos 的句子区间（按中文句末标点与换行切）。"""
    s = pos
    while s > 0 and not SENT_END.search(text[s - 1]):
        s -= 1
    e = pos
    while e < len(text) and not SENT_END.search(text[e]):
        e += 1
    return s, min(e + 1, len(text))


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--wave", default="3")
    ap.add_argument("--uid", default="")
    ap.add_argument("--show", action="store_true", help="逐条打印批注句与四轴计数")
    ap.add_argument("--min-len", type=int, default=8, help="句子太短不计")
    a = ap.parse_args()

    idx = json.loads((ROOT / "results" / ("pool_index_v%s.json" % a.wave))
                     .read_text(encoding="utf-8"))["index"]
    keys = {}
    for f in (ROOT / "results" / ("eval_keys_v%s" % a.wave)).glob("pool%s_v*.json" % a.wave):
        keys.update(json.loads(f.read_text(encoding="utf-8")))

    rows = rows_of("select tag,uid,item,side,start_off,end_off,sent_text,comment,kind "
                   "from eval_annotations order by id")
    rows = [r for r in rows if r["item"] in keys and r["item"] in idx]
    if a.uid:
        rows = [r for r in rows if r["uid"] == a.uid]
    print("批注 %d 条（wave%s%s）" % (len(rows), a.wave, "，uid=" + a.uid if a.uid else ""))

    hit = 0
    miss = 0
    ann_rates = defaultdict(list)     # 批注句：轴 → 每千字率
    rest_rates = defaultdict(list)    # 同篇其余部分
    by_kind = Counter()
    for r in rows:
        it = r["item"]
        spec_file = ROOT / "results" / ("eval_specs_v%s" % a.wave) / (r["tag"] + ".json")
        if not spec_file.exists():
            continue
        spec = json.loads(spec_file.read_text(encoding="utf-8"))
        pair = next((p for p in spec["pairs"] if p["id"] == it), None)
        if not pair:
            continue
        side = (r["side"] or "").strip()
        text = pair["a"]["text"] if side == "甲" else pair["b"]["text"]
        s0, s1 = int(r["start_off"] or 0), int(r["end_off"] or 0)
        if not (0 <= s0 < len(text)):
            miss += 1
            continue
        # 用 sent_text 校验偏移：对不上就按正文里找第一次出现的位置（记录为 fallback）
        frag = (r["sent_text"] or "").strip()
        if frag and text[s0:s1] != frag:
            k = text.find(frag)
            if k < 0:
                miss += 1
                continue
            s0, s1 = k, k + len(frag)
            by_kind["offset_fallback"] += 1
        hit += 1
        ss, se = sentence_at(text, s0)
        sent = text[ss:se]
        if len(CJK.findall(sent)) < a.min_len:
            continue
        rr, rd = per_k(sent)
        for ax, v in rr.items():
            ann_rates[ax].append(v)
        body = text[:ss] + text[se:]
        rb, _ = per_k(body)
        for ax, v in rb.items():
            rest_rates[ax].append(v)
        if a.show:
            print("- %s/%-2s %s  「%s」" % (it, side, r["kind"], sent.strip()[:70]))
            print("    A=%d Bs=%d Bc=%d C=%d Ds=%d Dc=%d（句）"
                  % tuple(len(rd["hit"][x]) for x in ("A", "Bs", "Bc", "C", "Ds", "Dc")))

    print("\n偏移匹配 %d 条，失败 %d 条%s"
          % (hit, miss, "（含 fallback %d）" % by_kind["offset_fallback"]
             if by_kind["offset_fallback"] else ""))
    if not hit:
        return 0

    print("\n%-4s %-22s %-22s %s" % ("轴", "批注句 中位/均值(‰)", "同篇其余 中位/均值(‰)", "倍数"))
    for ax in ("A", "Bs", "Bc", "C", "Ds", "Dc"):
        xs, ys = ann_rates.get(ax, []), rest_rates.get(ax, [])
        if not xs or not ys:
            continue
        import statistics as st
        mx, my = st.median(xs), st.median(ys)
        ax_m, ay_m = sum(xs) / len(xs), sum(ys) / len(ys)
        ratio = (ay_m / ax_m) if ax_m > 0 else float("inf")
        print("%-4s %6.1f / %6.1f        %6.1f / %6.1f        %s"
              % (ax, mx, ax_m, my, ay_m,
                 ("%.2f×" % ratio) if ratio != float("inf") else "∞"))
    print("\n读法：倍数 <1 = 批注句里该缺陷比同篇其余更密（人确实盯着这个轴）；"
          "≈1 = 无关；>1 = 批注句反而更干净。")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
