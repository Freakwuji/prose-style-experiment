# -*- coding: utf-8 -*-
"""B1 事件保真：用「事件四元组」替代 4-gram 保留率。

做法（纯规则、可解释，不是语义模型）：
  1. 把文本切成分句；2. 每个分句找一个动词（动词表）；
  3. 动词前 2–6 字取主语片段、动词后 2–6 字取宾语片段；
  4. 四元组 = (主语末2字, 动词, 宾语前2字)，数字/人名另记。
  5. 比对原文与改写稿的四元组多重集：recall = 改写保留了多少、precision = 改写里有多少是新的。

局限必须说清：这是**表层对齐**，同义改写（"推门进去"→"进了门"）会被算成丢失。
所以它衡量的是"叙述骨架是否还在"，不是"意思是否等价"。

用法：python -X utf8 code/event_fidelity.py [--json]
"""
from __future__ import annotations

import glob
import json
import re
import statistics as st
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

R = ROOT / "results"
CJK = re.compile(r"[\u4e00-\u9fff]")
CLAUSE = re.compile(r"[^，、；：。！？…\n]+")
NUM = re.compile(r"[0-9零一二三四五六七八九十百千万亿两]+")
VERBS = set("".join("""把拿推拉转伸抬低侧捏握拽掏按压翻蹲起站坐挪蹭撞踢跑冲抓放搁插拔拧擦捧端递接扫拖搬扛拎
说道问答喊叫嚷叹笑哭骂念读写看瞧望盯瞄瞥听闻嗅咬喝吃吞咽走迈踏踩跨退躲闪让给递送来去回进出开关
想起觉知道拼命使劲开始继续停下转身回头点头摇头抬手低头弯腰伸手""".split()))
NAMES = set("方兰 林砚 周德海 沈岚 郑铎 方晓 苏晚 陈默 许杭 叶知秋 周瑾".split())


def tuples(t: str):
    out = []
    for cl in CLAUSE.findall(t):
        cl = cl.strip()
        if len(CJK.findall(cl)) < 3:
            continue
        pos = [i for i, ch in enumerate(cl) if ch in VERBS]
        if not pos:
            continue
        i = pos[len(pos) // 2]
        subj = cl[max(0, i - 6):i]
        obj = cl[i + 1:i + 7]
        s2 = "".join(CJK.findall(subj))[-2:]
        o2 = "".join(CJK.findall(obj))[:2]
        out.append((s2, cl[i], o2))
    return out


def compare(a: str, b: str):
    ta, tb = Counter(tuples(a)), Counter(tuples(b))
    inter = sum(min(ta[k], tb[k]) for k in ta)
    rec = inter / max(1, sum(ta.values()))
    pre = inter / max(1, sum(tb.values()))
    na, nb = set(NUM.findall(a)), set(NUM.findall(b))
    num_keep = len(na & nb) / len(na) if na else 1.0
    names_a = [n for n in NAMES if n in a]
    name_keep = (len([n for n in names_a if n in b]) / len(names_a)) if names_a else 1.0
    return {"recall": rec, "precision": pre, "f1": 2 * rec * pre / max(1e-9, rec + pre),
            "num_keep": num_keep, "name_keep": name_keep,
            "n_orig": sum(ta.values()), "n_new": sum(tb.values())}


def main() -> int:
    ap = __import__("argparse").ArgumentParser()
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    items = []
    for p in sorted(glob.glob(str(R / "content_out_*.json"))):
        if p.endswith("_all.json"):
            continue
        items += json.loads(Path(p).read_text(encoding="utf-8"))["items"]
    inp = json.loads((R / "rewrite_inputs.json").read_text(encoding="utf-8"))["items"]
    base = {x["rid"]: x["text"] for x in inp}
    rows = []
    for it in items:
        if it["rid"] in base:
            rows.append({"rid": it["rid"], **compare(base[it["rid"]], it["text"])})
    if not rows:
        print("没有可配对的改写（content_out 的 rid 与 judge_abs_inputs 不匹配）")
        return 1
    print("== B1 事件四元组保真（%d 对改写 vs 原文）" % len(rows))
    print("   %-6s %7s %7s %7s %8s %9s" % ("rid", "recall", "prec", "f1", "数字保留", "人名保留"))
    for r in rows:
        print("   %-6s %7.3f %7.3f %7.3f %8.3f %9.3f"
              % (r["rid"], r["recall"], r["precision"], r["f1"], r["num_keep"], r["name_keep"]))
    agg = {k: round(st.mean([r[k] for r in rows]), 3)
           for k in ("recall", "precision", "f1", "num_keep", "name_keep")}
    print("\n   均值：recall %.3f｜precision %.3f｜F1 %.3f｜数字 %.3f｜人名 %.3f"
          % (agg["recall"], agg["precision"], agg["f1"], agg["num_keep"], agg["name_keep"]))
    print("   对照旧口径（4-gram 高频保留 .717）：事件骨架保留率 %.3f" % agg["recall"])
    print("   注意：表层对齐，同义改写会算丢失；recall 低不等于改坏了。")
    if a.json:
        (R / "event_fidelity.json").write_text(json.dumps({"pairs": rows, "mean": agg},
                                                          ensure_ascii=False, indent=1),
                                               encoding="utf-8", newline="")
        print("→ results/event_fidelity.json")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
