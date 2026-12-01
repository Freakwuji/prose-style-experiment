# -*- coding: utf-8 -*-
"""解析受试者回传的「结果码」，输出可分析的表 + 一份健康检查。

结果码 = base64(JSON)，由页面生成。受试者可能用微信发给你、或粘进收集表，
所以这里接受**任意文本**：把整段聊天/表格内容倒进一个 txt，脚本自己找码。

用法：
  python code/parse_codes.py 收到的文本.txt
  python code/parse_codes.py 收到的文本.txt --csv out/human_answers.csv

输出：
  · 每个结果码一行（同一 uid 只保留第一次，防重发）
  · 剔除标记：fast（有题 <8 秒）、ctrl_mismatch（重复题答反）、incomplete（不足 5 题）
  · 每题命中率：pick 是否等于该题 E 臂所在标签（即"人类是否选 E"）
"""
from __future__ import annotations

import argparse
import base64
import csv
import json
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA_JS = ROOT / "cloudbase" / "site" / "data.js"

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

TOKEN = re.compile(r"[A-Za-z0-9+/]{40,}={0,2}")


def load_plan() -> dict:
    txt = DATA_JS.read_text(encoding="utf-8")
    js = txt[txt.index("{"): txt.rindex("}") + 1]
    return json.loads(js)["plan"]


def decode(tok: str) -> dict | None:
    for pad in ("", "=", "=="):
        try:
            raw = base64.b64decode(tok + pad)
            obj = json.loads(raw.decode("utf-8"))
        except Exception:
            continue
        if isinstance(obj, dict) and obj.get("uid") and isinstance(obj.get("answers"), list):
            return obj
    return None


def flags_of(a: dict, want: int, plan_items: list | None = None) -> list[str]:
    f = []
    ans = a.get("answers") or []
    if len(ans) < want:
        f.append("incomplete")
    if any((x.get("ms") or 10 ** 9) < 30000 for x in ans):
        f.append("fast")
    # 末题是本卷第一题的重复，按位置比；控制题的 q 前缀是 ctrl:，与 c1: 不同，
    # 所以不能按 q 字符串判断"是否同一题"。
    is_ctrl_last = bool(plan_items) and plan_items[-1].get("kind") == "ctrl"
    if (is_ctrl_last or len(ans) >= 5) and len(ans) >= 2:
        if ans[0].get("pick") != ans[-1].get("pick"):
            f.append("ctrl_mismatch")
    return f


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("src", help="包含结果码的文本文件（随便什么格式）")
    ap.add_argument("--csv", default=str(ROOT / "results" / "human_answers.csv"))
    args = ap.parse_args()

    plan = load_plan()
    text = Path(args.src).read_text(encoding="utf-8-sig", errors="replace")
    toks = TOKEN.findall(text)

    seen, rows, bad, pilots = set(), [], 0, 0
    for t in toks:
        obj = decode(t)
        if not obj:
            bad += 1
            continue
        if obj["uid"] in seen:
            continue
        seen.add(obj["uid"])
        kit_raw = obj.get("kit") or ""
        # 预试模式的 kit 带后缀 P（如 "CP"），不计入正式统计
        pilot = kit_raw not in plan and kit_raw.rstrip("P") in plan
        kit = kit_raw.rstrip("P") if pilot else kit_raw
        if pilot:
            pilots += 1
        p = plan.get(kit) or []
        ans = obj.get("answers") or []
        flags = flags_of(obj, len(p) or 5, p)
        if pilot:
            flags = [x for x in flags if x != "incomplete"] + ["pilot"]
        hits = []
        for i, a in enumerate(ans[:len(p)]):
            hits.append(1 if a.get("pick") == p[i]["target"] else 0)
        rows.append({
            "uid": obj["uid"][:12], "kit": kit, "version": obj.get("version"),
            "n_ans": len(ans), "total_s": round((obj.get("totalMs") or 0) / 1000),
            "flags": "|".join(flags), "hits": sum(hits), "n_scored": len(hits),
            "picks": "".join(a.get("pick", "?") for a in ans),
            "ms": ",".join(str(a.get("ms") or 0) for a in ans),
        })

    out = Path(args.csv)
    out.parent.mkdir(parents=True, exist_ok=True)
    if rows:
        with out.open("w", encoding="utf-8-sig", newline="") as f:
            w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
            w.writeheader()
            w.writerows(rows)

    print(f"扫描到候选串 {len(toks)} 个 → 可解析 {len(toks)-bad}，去重后 {len(rows)} 份")
    if not rows:
        print("没有解析出任何作答，检查文本里是否真的含结果码")
        return 1
    ok = [r for r in rows if not r["flags"]]
    print(f"有效（无剔除标记）{len(ok)}/{len(rows)} = {len(ok)/len(rows):.0%}")
    cnt = Counter(r["flags"] or "clean" for r in rows)
    print("标记分布：" + "；".join(f"{k}={v}" for k, v in cnt.most_common()))
    print("卷别分布：" + "；".join(f"{k}={v}" for k, v in sorted(Counter(r["kit"] for r in rows).items())))
    tot = sum(r["n_scored"] for r in ok)
    hit = sum(r["hits"] for r in ok)
    if tot:
        print(f"\n人类选中 E 臂：{hit}/{tot} = {hit/tot:.1%}（随机 50%）")
        print("（0/1 对照：P0 那两题若人类也选 E，说明正对照同样成立）")
    by_kind = defaultdict(lambda: [0, 0])
    for r in ok:
        p = plan.get(r["kit"]) or []
        for i, a in enumerate((r["picks"] or "")[:len(p)]):
            k = p[i]["kind"]
            by_kind[k][0] += 1 if a == p[i]["target"] else 0
            by_kind[k][1] += 1
    for k, (h, n) in sorted(by_kind.items()):
        print(f"  {k}: {h}/{n} = {h/n:.0%}")
    print(f"\n表已写：{out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
