# -*- coding: utf-8 -*-
"""解析「人评页」回传的结果码，输出每组的胜负与备注。

用法：
  python code/parse_eval_codes.py 收到的文本.txt

结果码里每题带 order（0=甲是 a 臂，1=甲是 b 臂）与 pick（甲/乙），
所以哪位评者把哪一侧判赢都能还原，不受随机分侧影响。
"""
from __future__ import annotations

import base64
import json
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
KEYS = ROOT / "results" / "eval_keys"

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

TOKEN = re.compile(r"[A-Za-z0-9+/]{40,}={0,2}")
LAB = ["甲", "乙", "丙", "丁", "戊", "己"]


def side_label(tok: str) -> str:
    """两段页的 key 是 `pid|甲`，四选一页的是 `pid|0`；这里统一成人能读的侧名。"""
    if tok in ("甲", "乙"):
        return tok
    try:
        return LAB[int(tok)]
    except (ValueError, IndexError):
        return tok


def decode(tok: str):
    for pad in ("", "=", "=="):
        try:
            obj = json.loads(base64.b64decode(tok + pad).decode("utf-8"))
        except Exception:
            continue
        if isinstance(obj, dict) and obj.get("tag") and isinstance(obj.get("answers"), list):
            return obj
    return None


def main() -> int:
    src = Path(sys.argv[1])
    text = src.read_text(encoding="utf-8-sig", errors="replace")
    codes = [c for c in (decode(t) for t in TOKEN.findall(text)) if c]

    seen, rows = set(), []
    for c in codes:
        if c["uid"] in seen:
            continue
        seen.add(c["uid"])
        tag = c["tag"]
        kp = KEYS / f"{tag}.json"
        if not kp.exists():
            print(f"!! 找不到 {tag} 的 key（{kp}）")
            continue
        key = json.loads(kp.read_text(encoding="utf-8"))
        for a in c["answers"]:
            pid = a.get("pid")
            if pid not in key:
                continue
            sa, sb = key[pid]["a"], key[pid]["b"]
            pick, order = a.get("pick"), a.get("order")
            # order=0 → 甲=a 臂；order=1 → 甲=b 臂
            a_won = (order == 0 and pick == "甲") or (order == 1 and pick == "乙")
            mk = a.get("marks") or {}
            # 新版页面（v2/v3）把划线点评放在顶层 anno 里，key = `pid|侧`，
            # 坐标是**字符偏移** s/e（v2 之前的旧码用的是句序号 i，这里兼容读）
            my_anno = []
            for e in (c.get("anno") or []):
                k = str(e.get("k") or "")
                if k.split("|")[0] != pid or "|" not in k:
                    continue
                s = int(e.get("s", e.get("i", 0)) or 0)
                end = int(e.get("e", s + 1) or (s + 1))
                my_anno.append((
                    side_label(k.split("|", 1)[1]),
                    s, end,
                    (e.get("t") or "").strip(),
                    [str(x).strip() for x in (e.get("c") or []) if str(x).strip()],
                ))
            rows.append({
                "judge": c["uid"][:8], "tag": tag, "pid": pid,
                "pair": f"{sa} vs {sb}", "winner": sa if a_won else sb,
                "ms": a.get("ms"), "note": (a.get("note") or "").strip(),
                "notes": {k: (v or "").strip() for k, v in (a.get("notes") or {}).items()},
                "marks甲": [m.get("text", "") for m in (mk.get("甲") or [])],
                "marks乙": [m.get("text", "") for m in (mk.get("乙") or [])],
                "anno": my_anno,
            })

    if not rows:
        print("没有解析出答案"); return 1

    print(f"{len(seen)} 位评者，{len(rows)} 次判断\n")
    by_pair: dict[str, Counter] = defaultdict(Counter)
    for r in rows:
        by_pair[r["pair"]][r["winner"]] += 1
    for pair, cnt in by_pair.items():
        tot = sum(cnt.values())
        parts = "，".join(f"{k} {v}/{tot}" for k, v in cnt.most_common())
        print(f"  {pair:<14} {parts}")
    marked = [r for r in rows if r.get("marks甲") or r.get("marks乙")]
    if marked:
        print(f"\n标记（共 {sum(len(r['marks甲'])+len(r['marks乙']) for r in marked)} 处）：")
        for r in marked:
            print(f"  {r['pair']}")
            for t in r["marks甲"]:
                print(f"    甲 ✎ {t}")
            for t in r["marks乙"]:
                print(f"    乙 ✎ {t}")
    notes = [r["note"] for r in rows if r["note"]]
    if notes:
        print(f"\n备注 {len(notes)} 条：")
        for n in notes:
            print(f"  · {n}")
    sidenotes = [(r, side, txt) for r in rows for side, txt in (r.get("notes") or {}).items() if txt]
    if sidenotes:
        print(f"\n段评 {len(sidenotes)} 条：")
        for r, side, txt in sidenotes:
            print(f"  {r['pair']} · {side}：{txt}")
    annos = [(r, a) for r in rows for a in r["anno"]]
    if annos:
        print(f"\n划线点评（共 {len(annos)} 处）：")
        for r, (side, s, e, text, cs) in annos:
            print(f"  {r['pair']} · {side} 第{s+1}–{e}字  {text}")
            for c in cs:
                print(f"      · {c}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
