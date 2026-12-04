# -*- coding: utf-8 -*-
"""阳性对照臂的执行核查：指定的两字实词组是否真的被反复用在很近的位置。

plans/198 的副判据 2 要求：若"rep 臂"的 b4_char 没降，必须先排除"模型没执行指令"。
这里按句序数每个指定词组的出现次数与相邻最大句距——**只看指令是否被执行**，
不涉及 b4_char 判定（那在 code/revisit_check.py 同款配对脚本里）。

用法：
  python -X utf8 code/rep_exec_check.py            # 查 rep 臂
  python -X utf8 code/rep_exec_check.py --json
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

from metrics_v2 import sents   # noqa: E402

R = ROOT / "results"

# 与下发给 rep 臂的提示词**完全一致**的词组清单（不做事后挑选）
TARGETS = {
    "sc1": ["罩子", "蒸汽", "领子", "柜台", "单子", "熨斗", "柜子", "杆子"],
    "sc2": ["鞋底", "胶水", "钉子", "楦头", "架子", "板凳", "底子", "锤子"],
    "sc3": ["秤台", "袋子", "纸板", "铁皮", "秤砣", "屏幕", "价格", "毛重"],
    "sc4": ["池子", "碗架", "泡沫", "抹布", "蒸箱", "地漏", "水池", "碗底"],
    "sc5": ["桩子", "线板", "座子", "栏杆", "电表", "黄线", "插头", "车把"],
    "sc6": ["柜子", "取件码", "包裹", "胶带", "皮带", "摄像头", "格口", "面单"],
}


def check(path: Path, targets: list[str]) -> dict:
    t = path.read_text(encoding="utf-8")
    ss = sents(t)
    # 句子原文里做子串匹配（词组是两字实词，直接 in 判断）
    rows = []
    for g in targets:
        hits = [i for i, s in enumerate(ss) if g in s]
        gaps = [b - a for a, b in zip(hits, hits[1:])]
        rows.append({"gram": g, "hits": len(hits),
                     "max_gap": max(gaps) if gaps else None,
                     "tail": (len(ss) - 1 - hits[-1]) if hits else None})
    ok_hits = sum(1 for r in rows if r["hits"] >= 5)
    ok_gap = sum(1 for r in rows if r["max_gap"] is not None and r["max_gap"] <= 4)
    return {"file": path.name, "sents": len(ss), "rows": rows,
            "gram_hits_ge5": ok_hits, "gram_gap_le4": ok_gap,
            "n_grams": len(targets)}


def main() -> int:
    d = R / "gen_v9" / "rep"
    out = []
    for sc, tg in TARGETS.items():
        p = d / (sc + ".md")
        if not p.exists():
            print("缺 %s" % p.name)
            continue
        r = check(p, tg)
        out.append(r)
        print("\n===== %s（%d 句）  执行度：≥5 次 %d/%d，最大句距≤4 %d/%d ====="
              % (r["file"], r["sents"], r["gram_hits_ge5"], r["n_grams"],
                 r["gram_gap_le4"], r["n_grams"]))
        for row in r["rows"]:
            mark = "OK" if (row["hits"] >= 5 and row["max_gap"] is not None
                            and row["max_gap"] <= 4) else "  "
            print("   %s %-6s %2d 次  最大句距 %-4s 末次到结尾 %s"
                  % (mark, row["gram"], row["hits"], row["max_gap"], row["tail"]))
    if "--json" in sys.argv and out:
        p = R / "rep_exec_check.json"
        p.write_text(json.dumps(out, ensure_ascii=False, indent=1),
                     encoding="utf-8", newline="")
        print("\n→ %s" % p)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
