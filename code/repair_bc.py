# -*- coding: utf-8 -*-
"""两遍法：检测 Bc 命中 → 只重写**那一小句** → 复测。

第一遍用 r26/r36 配置产出的稿子（不改正文其余任何字）。
问题：提示词层面加规则推不动 Bc（见 plans/116 §1），所以改成「定位 + 定点修」。

  python -X utf8 code/repair_bc.py --src r36 --out bc_fix --limit 30
"""
from __future__ import annotations

import argparse
import json
import re
import statistics as st
import sys
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import defect_axes as D          # noqa: E402
import cohesion as K             # noqa: E402
import cue_detect as C           # noqa: E402
import gen_pool_n19 as N19       # noqa: E402

P = N19.P

TMPL = """下面是一段中文小说片段里挑出来的几处小句。它们在原文里**没有主语**（读者不知道是谁在做这个动作）。

%s

请为每一处给出一个**最小改法**：给这一小句补上主语（只能补人称代词或人名：他／她／它／他们／林砚／周德海／沈岚／郑铎／苗青／方兰／女儿），
其余的字一律不动，也不要解释、不要给上下文。

输出格式（一行一条，只给改后的小句）：
1. 改后的小句
2. 改后的小句"""


def call(prompt: str, seed: int = 0, retries: int = 3) -> str:
    body = {"model": N19.MODEL, "temperature": 0.3, "max_tokens": 900,
            "reasoning_effort": "none",
            "messages": [{"role": "user", "content": prompt}]}
    data = json.dumps(body, ensure_ascii=False).encode("utf-8")
    last = ""
    for k in range(retries):
        try:
            req = urllib.request.Request(
                P.API, data=data,
                headers={"Authorization": "Bearer " + P.KEY,
                         "Content-Type": "application/json; charset=utf-8"})
            with urllib.request.urlopen(req, timeout=300) as r:
                d = json.loads(r.read().decode("utf-8"))
            return (d["choices"][0]["message"]["content"] or "").strip()
        except Exception as e:            # noqa: BLE001
            last = "%s: %s" % (type(e).__name__, e)
            time.sleep(1.2 * (k + 1))
    print("  !! 调用失败：%s" % last)
    return ""


def bc_hits(text: str) -> list[str]:
    seen, out = set(), []
    for c in D.detect(text)["hit"]["Bc"]:
        if c not in seen:
            seen.add(c)
            out.append(c)
    return out


def parse(out: str, n: int) -> list[str]:
    got = {}
    for line in out.split("\n"):
        m = re.match(r"^\s*(\d+)\s*[\.、)]\s*(.+?)\s*$", line)
        if m:
            k = int(m.group(1))
            if 1 <= k <= n:
                got[k] = m.group(2).strip().strip("「」“”\"'")
    return [got.get(i + 1, "") for i in range(n)]


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--src", default="r36")
    ap.add_argument("--out", default="bc_fix")
    ap.add_argument("--limit", type=int, default=30)
    a = ap.parse_args()

    files = sorted((ROOT / "results" / "pool_n19" / a.src).glob("s*c*.md"))[: a.limit]
    od = ROOT / "results" / "pool_n19" / a.out
    od.mkdir(parents=True, exist_ok=True)

    before, after, changed_items = [], [], []
    for f in files:
        text = f.read_text(encoding="utf-8-sig")
        b0 = D.rates(text)["Bc"]
        hits = bc_hits(text)[:6]
        if hits:
            listing = "\n".join("%d. %s" % (i + 1, h) for i, h in enumerate(hits))
            out = call(TMPL % listing)
            news = parse(out, len(hits))
            fixed = 0
            for old, new in zip(hits, news):
                if new and new != old and old in text and len(new) <= len(old) + 12:
                    text = text.replace(old, new, 1)
                    fixed += 1
            changed_items.append(fixed)
        (od / f.name).write_text(text, encoding="utf-8")
        b1 = D.rates(text)["Bc"]
        before.append(b0)
        after.append(b1)
        print("  %-12s Bc %5.2f → %5.2f（修 %d 处）" % (f.name, b0, b1, changed_items[-1] if changed_items else 0))

    def med(x):
        return st.median(x) if x else 0.0

    o3c_b = st.median([K.char_overlap(t)["O3c"] for t in
                       (f.read_text(encoding="utf-8-sig") for f in files)])
    o3c_a = st.median([K.char_overlap(t)["O3c"] for t in
                       (f.read_text(encoding="utf-8-sig") for f in sorted(od.glob("s*c*.md")))])
    c3_b = st.median([float(((C.score(t) or {}).get("C3") or {}).get("rate", 0) or 0) for t in
                      (f.read_text(encoding="utf-8-sig") for f in files)])
    c3_a = st.median([float(((C.score(t) or {}).get("C3") or {}).get("rate", 0) or 0) for t in
                      (f.read_text(encoding="utf-8-sig") for f in sorted(od.glob("s*c*.md")))])
    print("\n合计 %d 份：Bc 中位 %.2f → %.2f ｜ O3c %.1f → %.1f ｜ C3 %.1f → %.1f ｜ 共修 %d 处"
          % (len(files), med(before), med(after), o3c_b, o3c_a, c3_b, c3_a, sum(changed_items)))
    json.dump({"src": a.src, "n": len(files), "bc_before": med(before), "bc_after": med(after),
               "o3c_before": o3c_b, "o3c_after": o3c_a, "c3_before": c3_b, "c3_after": c3_a,
               "fixed": sum(changed_items)},
              open(ROOT / "results" / "bc_repair.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
