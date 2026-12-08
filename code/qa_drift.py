# -*- coding: utf-8 -*-
"""`plans/627`：**语义漂移审计**（本线第一次量化"改写离源稿多远"）。

对每一对（源臂, 改后臂）里同名稿子算四个**确定性**指标：
  D1 `keep_noun` = |源内容词集 ∩ 改后内容词集| / |源内容词集|      （"说了什么"的保持率）
  D2 `jaccard`   = |∩| / |∪|                                      （双向重合）
  D3 `len_ratio` = 汉字数(改后) / 汉字数(源)
  D4 `sent_ratio`= 句数(改后) / 句数(源)
  D5 `first_keep`= 首句内容词的保持率（开头是否被改写）

**确定性**：所有集合都 `sorted()` 后再取交集/并集，不用 `set` 迭代顺序、不用 `most_common()` 的并列顺序
⇒ 跨 `PYTHONHASHSEED` 可复现（`plans/627` §二 给了三 seed 校验的实测签名）。

用法：
  python -X utf8 code/qa_drift.py --pair a_qwf_w3b_s2:a_qwf_w4b_s2 --pair a_s1_w3c:a_s1_w6
  python -X utf8 code/qa_drift.py --chain          # 本会话记录过的全部工序对
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import cohesion as CO              # noqa: E402
import gen_pool_n19 as G           # noqa: E402

BASE = ROOT / "results" / "pool_n19"
OUT = ROOT / "results" / "qa_drift.json"

CHAIN = [
    ("s2 lenfix", "a_qwf_w3b_s2", "a_qwf_w4b_s2"),
    ("s2 lenfix2", "a_qwf_w4b_s2", "a_s2_f1"),
    ("s2 c3list", "a_s2_f1", "a_s2_f2"),
    ("s2 deweave", "a_s2_f2", "a_s2_f3"),
    ("s2 weave3", "a_s2_f3", "a_s2_f4"),
    ("s2 累计", "a_qwf_w3b_s2", "a_s2_f4"),
    ("s1 weave3", "a_s1_w3c", "a_s1_w5"),
    ("s1 weave3b", "a_s1_w5", "a_s1_w6"),
    ("s1 累计", "a_s1_w3c", "a_s1_w6"),
    ("s1 强制剂量", "a_s1_w3c", "a_s1_dose11"),
    ("s4 weave3", "a_s4_c3l2", "a_s4_w5"),
]


def opt(name: str, default: str) -> str:
    if name in sys.argv:
        return sys.argv[sys.argv.index(name) + 1]
    for a in sys.argv:
        if a.startswith(name + "="):
            return a.split("=", 1)[1]
    return default


def numkey(p: Path) -> tuple[str, int]:
    head = p.stem.rstrip("0123456789")
    return head, int(p.stem[len(head):] or 0)


def content_set(t: str) -> set[str]:
    """内容**二元组**集合（`CO.content` 返回的是内容字串，单字粒度不够 ⇒ 用 `bigrams`）。"""
    return CO.bigrams(t)


def first_sent(t: str) -> str:
    ss = [s.strip() for s in CO.split_sents(t) if s.strip()]
    return ss[0] if ss else ""


def drift(a: str, b: str) -> dict:
    ca, cb = content_set(a), content_set(b)
    inter = len(sorted(ca & cb))
    fa, fb = content_set(first_sent(a)), content_set(first_sent(b))
    return {
        "keep_noun": inter / max(len(ca), 1),
        "jaccard": inter / max(len(ca | cb), 1),
        "len_ratio": G.CJK(b) / max(G.CJK(a), 1),
        "sent_ratio": len([s for s in CO.split_sents(b) if s.strip()]) /
                      max(len([s for s in CO.split_sents(a) if s.strip()]), 1),
        "first_keep": len(sorted(fa & fb)) / max(len(fa), 1),
    }


def median(xs: list[float]) -> float:
    s = sorted(xs)
    n = len(s)
    if not n:
        return 0.0
    return s[n // 2] if n % 2 else (s[n // 2 - 1] + s[n // 2]) / 2


def run_pair(label: str, src_tag: str, dst_tag: str) -> dict:
    sd, dd = BASE / src_tag, BASE / dst_tag
    if not sd.exists() or not dd.exists():
        return {"label": label, "error": "臂缺失"}
    rows = []
    for f in sorted(sd.glob("s*c*.md"), key=numkey):
        g = dd / f.name
        if not g.exists():
            continue
        t1, t2 = f.read_text(encoding="utf-8-sig").strip(), g.read_text(encoding="utf-8-sig").strip()
        if t1 == t2:
            continue                                  # 未改动的稿子不计入漂移
        rows.append({"name": f.stem, **drift(t1, t2)})
    keys = ("keep_noun", "jaccard", "len_ratio", "sent_ratio", "first_keep")
    agg = {k: round(median([r[k] for r in rows]), 4) for k in keys} if rows else {}
    return {"label": label, "src": src_tag, "dst": dst_tag, "changed": len(rows), "median": agg,
            "rows": rows}


def main() -> int:
    pairs = []
    for i, a in enumerate(sys.argv):
        if a == "--pair" and i + 1 < len(sys.argv):
            s, _, d = sys.argv[i + 1].partition(":")
            pairs.append((s, s + "→" + d, d))
    if "--chain" in sys.argv or not pairs:
        pairs = [(s, lab, d) for lab, s, d in CHAIN]
    out = {"pairs": [], "ts": "2026-12-13"}
    print("%-16s %4s %9s %9s %9s %9s %9s" % ("工序", "改动", "keep", "jaccard", "len比", "句比", "首句keep"))
    for lab, s, d in [(p[1], p[0], p[2]) for p in pairs]:
        r = run_pair(lab, s, d)
        out["pairs"].append(r)
        if "error" in r:
            print("%-16s %s" % (lab, r["error"]))
            continue
        m = r["median"]
        print("%-16s %4d %9.3f %9.3f %9.3f %9.3f %9.3f" % (
            lab, r["changed"], m["keep_noun"], m["jaccard"], m["len_ratio"], m["sent_ratio"], m["first_keep"]))
    OUT.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print("\n→ %s" % OUT.relative_to(ROOT))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
