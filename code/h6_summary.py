# -*- coding: utf-8 -*-
"""h6 人评汇总：从 CloudBase 直接读判断与点评，还原到臂名并打印 Markdown 表。

用法：python code/h6_summary.py [--tag h6]

为什么要这个脚本：人评结论必须由脚本从库里重算，不能手抄（历史上有过
结果码粘贴被单字节损坏的事故）。本脚本只读：SELECT 两张表，不改库。
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from collections import defaultdict
from math import comb

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from make_board import rows_of  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def binom_two_sided(k: int, n: int) -> float:
    """精确二项检验（p=0.5）双侧 p 值：累加所有概率 <= P(k) 的项。"""
    if n <= 0:
        return float("nan")
    tot = 2 ** n
    pk = comb(n, k)
    return sum(comb(n, i) for i in range(n + 1) if comb(n, i) <= pk) / tot


def fmt_p(p: float) -> str:
    if p != p:  # nan
        return "—"
    return ("%.4f" % p).rstrip("0").rstrip(".")


def wilson(k: int, n: int, z: float = 1.96):
    """Wilson 95% 区间，n 小时比正态近似可靠。"""
    if n <= 0:
        return (float("nan"), float("nan"))
    p = k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * ((p * (1 - p) / n + z * z / (4 * n * n)) ** 0.5) / d
    return (max(0.0, c - h), min(1.0, c + h))


def load_keys(tag: str) -> dict:
    p = os.path.join(ROOT, "results", "eval_keys", tag + ".json")
    with open(p, encoding="utf-8") as f:
        return json.load(f)


def arm_of(keys: dict, item: str, side: str, ordv=None) -> str:
    """把「甲/乙」（页面位置）或 'a'/'b' 还原成臂名。

    ordv 是该评者该题的展示顺序（0: 甲=a 乙=b；1: 甲=b 乙=a）。
    点评表存的是页面位置，缺 ord 会错判，故调用方应尽量传 ordv。
    """
    if side in ("甲", "乙"):
        if ordv is not None and int(ordv) == 1:
            side = "b" if side == "甲" else "a"
        else:
            side = "a" if side == "甲" else "b"
    k = keys[item]
    return k.get("keys", {}).get(side, side) if "keys" in k else k[side]


def resolve(keys: dict, item: str, pick: str, ordv: int) -> str:
    """把「选了甲/乙」还原成臂名：ord=0 时 甲=a、乙=b；ord=1 时反之。"""
    a_name = "甲" if ordv == 0 else "乙"
    side = "a" if pick == a_name else "b"
    return arm_of(keys, item, side)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--tag", default="h6")
    args = ap.parse_args()
    tag = args.tag

    keys = load_keys(tag)
    ans = rows_of(
        "select uid,item,pick,ord,ms,coalesce(note_a,'') as note_a,"
        "coalesce(note_b,'') as note_b,created_at from eval_answers "
        "where tag='%s' order by uid,item" % tag
    )
    ann = rows_of(
        "select uid,item,side,start_off,end_off,sent_text,comment,created_at "
        "from eval_annotations where tag='%s' order by created_at" % tag
    )

    per = defaultdict(dict)
    for a in ans:
        per[a["uid"]][a["item"]] = {
            "arm": resolve(keys, a["item"], a["pick"], int(a["ord"])),
            "pick": a["pick"],
            "ord": a["ord"],
            "ms": a["ms"],
            "note_a": a["note_a"],
            "note_b": a["note_b"],
        }

    print("## 判断表（%d 人 / %d 条判断）\n" % (len(per), len(ans)))
    print("| 评者 | p1 | p2 | p3 | p4 | 配对一(p1+p2) | 配对二(p3+p4) |")
    print("|---|---|---|---|---|---|---|")
    tally = defaultdict(int)
    for uid, items in sorted(per.items()):
        cells = []
        for it in ("p1", "p2", "p3", "p4"):
            d = items.get(it)
            cells.append("%s(%s)" % (d["arm"], d["pick"]) if d else "—")
            if d:
                pair = "一" if it in ("p1", "p2") else "二"
                tally[(pair, d["arm"])] += 1
        r1 = sum(1 for it in ("p1", "p2") if items.get(it, {}).get("arm") == "人类")
        r1b = sum(1 for it in ("p1", "p2") if items.get(it, {}).get("arm") == "R101")
        r2 = sum(1 for it in ("p3", "p4") if items.get(it, {}).get("arm") == "R101")
        r2b = sum(1 for it in ("p3", "p4") if items.get(it, {}).get("arm") == "N4")
        print(
            "| `%s` | %s | %s | %s | %s | 人类 %d : R101 %d | R101 %d : N4 %d |"
            % (uid[:12], cells[0], cells[1], cells[2], cells[3], r1, r1b, r2, r2b)
        )

    print("\n## 两种配对的分项计票\n")
    print("| 配对 | 臂 | 票数 |")
    print("|---|---|---|")
    for (pair, arm), n in sorted(tally.items()):
        print("| 配对%s | %s | %d |" % (pair, arm, n))

    full = [u for u, it in per.items() if len(it) == 4]
    print("\n4 题齐全：%d 人（共 %d 个 uid）\n" % (len(full), len(per)))

    print("\n## 精确二项检验（双侧，H0: 两臂各 50%）\n")
    print("| 配对 | 题级 | 题级 p | 评者级（1:1 不计） | 评者级 p | 后一臂题级胜率 [Wilson 95%] |")
    print("|---|---|---|---|---|---|")
    for pair, a_arm, b_arm in (("一", "R101", "人类"), ("二", "R101", "N4")):
        items_of = ("p1", "p2") if pair == "一" else ("p3", "p4")
        a_tot = sum(1 for u, it in per.items() for k in items_of
                    if it.get(k, {}).get("arm") == a_arm)
        b_tot = sum(1 for u, it in per.items() for k in items_of
                    if it.get(k, {}).get("arm") == b_arm)
        pa = binom_two_sided(a_tot, a_tot + b_tot)
        ra = rb = 0
        for u, it in per.items():
            va = sum(1 for k in items_of if it.get(k, {}).get("arm") == a_arm)
            vb = sum(1 for k in items_of if it.get(k, {}).get("arm") == b_arm)
            if va > vb:
                ra += 1
            elif vb > va:
                rb += 1
        pr = binom_two_sided(ra, ra + rb)
        lo, hi = wilson(b_tot, a_tot + b_tot)
        rate = b_tot / (a_tot + b_tot) if (a_tot + b_tot) else float("nan")
        print("| %s | %s %d : %s %d | %s | %s %d : %s %d | %s | %s %.1f%% [%.1f%%, %.1f%%] |"
              % (pair, a_arm, a_tot, b_arm, b_tot, fmt_p(pa),
                 a_arm, ra, b_arm, rb, fmt_p(pr),
                 b_arm, rate * 100, lo * 100, hi * 100))

    print("\n## 划线点评（%d 条）\n" % len(ann))
    print("| uid | 题 | 位置 | 臂 | 偏移 | 原句 | 点评 |")
    print("|---|---|---|---|---|---|---|")
    for a in ann:
        item_ord = per.get(a["uid"], {}).get(a["item"], {}).get("ord")
        arm = arm_of(keys, a["item"], a["side"], item_ord)
        print(
            "| `%s` | %s | %s | %s | %s-%s | %s | %s |"
            % (
                a["uid"][:12],
                a["item"],
                a["side"],
                arm,
                a["start_off"],
                a["end_off"],
                (a["sent_text"] or "").replace("|", "\\|"),
                (a["comment"] or "").replace("|", "\\|"),
            )
        )

    notes = [
        (u, it, k, v["note_" + k])
        for u, items in per.items()
        for it, v in items.items()
        for k in ("a", "b")
        if v.get("note_" + k)
    ]
    print("\n## 段评（note_a/note_b 非空 %d 条）\n" % len(notes))
    for u, it, k, txt in notes:
        print("- `%s` %s %s：%s" % (u[:12], it, k, txt))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
