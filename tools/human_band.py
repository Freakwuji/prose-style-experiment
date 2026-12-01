#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""N0：把"八股标记"的人写带补齐（0 次生成）。

窗口口径 700–1300 字，与既有基线一致；每类语料最多取 800 窗（等距抽样），报均值与四分位。
输出 results/human_band.json，供 B 的目标值使用。
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))

from metrics import book_chapters, metrics, n_chars, paragraphs  # noqa: E402
from corpus_liu import parse_works  # noqa: E402

LO, HI, CAP = 700, 1300, 800
DET = ["neg_assert_per1k", "ending_summary_per1k", "dash_clause_per1k",
       "single_sent_para_per1k", "ai_word_per1k"]


def windows(texts, cap=CAP):
    rows, buf = [], ""
    for t in texts:
        for p in paragraphs(t):
            buf = (buf + "\n" + p) if buf else p
            if n_chars(buf) >= LO:
                if n_chars(buf) <= HI:
                    rows.append(metrics(buf))
                buf = ""
    total = len(rows)
    if total > cap:
        step = total / cap
        rows = [rows[int(i * step)] for i in range(cap)]
    return rows, total


def pct(vals, q):
    s = sorted(vals)
    if not s:
        return float("nan")
    k = (len(s) - 1) * q
    lo, hi = int(k), min(int(k) + 1, len(s) - 1)
    return s[lo] + (s[hi] - s[lo]) * (k - lo)


def summarize(name, rows, total):
    out = {"name": name, "windows_used": len(rows), "windows_total": total}
    for k in DET:
        vals = [r[k] for r in rows]
        out[k] = {"mean": round(sum(vals) / len(vals), 4),
                  "p25": round(pct(vals, 0.25), 4), "p75": round(pct(vals, 0.75), 4),
                  "max": round(max(vals), 4)}
    return out


def main():
    sources = {}
    sources["作者 8 章"] = [t for _n, t in book_chapters()]
    works, _ = parse_works()
    sources["刘慈欣 41 部"] = [w["text"] for w in works]
    wd = ROOT / "data" / "corpora" / "webnovels"
    sources["7 本网文"] = [p.read_text(encoding="utf-8", errors="ignore") for p in sorted(wd.glob("*.txt"))]
    for key, label in (("gi", "原神文本"), ("hsr", "星铁书籍")):
        f = ROOT / "data" / "corpora" / "derived" / f"{key}.txt"
        if f.exists():
            sources[label] = [f.read_text(encoding="utf-8", errors="ignore")]

    ai = []
    for fn in ("results.json", "results_m2.json", "results_m3.json"):
        d = json.loads((ROOT / "results" / fn).read_text(encoding="utf-8"))
        ai += [(ROOT / s["sample_file"]).read_text(encoding="utf-8")
               for s in d["samples"] if s.get("status") == "ok"]
    sources["AI 样本 51 份"] = ai

    out = {"note": f"N0：八股标记的人写带（窗口 {LO}–{HI} 字，最多 {CAP} 窗/类）", "metrics": DET, "sources": {}}
    for name, texts in sources.items():
        rows, total = windows(texts)
        if not rows:
            continue
        out["sources"][name] = summarize(name, rows, total)
        s = out["sources"][name]
        print(f"[{name}] 窗 {s['windows_used']}/{total}")
        for k in DET:
            print(f"    {k:24s} mean {s[k]['mean']:8.3f}  p25 {s[k]['p25']:6.3f}  p75 {s[k]['p75']:6.3f}")

    # AI 相对"人写带的最高值"的位置
    human = {k: [] for k in DET}
    for name, s in out["sources"].items():
        if name.startswith("AI"):
            continue
        for k in DET:
            human[k].append((s[k]["p75"], s[k]["max"], name))
    ai_s = out["sources"].get("AI 样本 51 份")
    if ai_s:
        out["ai_vs_human"] = {}
        for k in DET:
            hi_p75 = max(v[0] for v in human[k])
            hi_max = max(v[1] for v in human[k])
            out["ai_vs_human"][k] = {"ai_mean": ai_s[k]["mean"], "human_p75_max": round(hi_p75, 3),
                                     "human_max": round(hi_max, 3),
                                     "outside_p75": ai_s[k]["mean"] > hi_p75,
                                     "outside_max": ai_s[k]["mean"] > hi_max}
        print("\nAI vs 人写带上限:")
        for k, v in out["ai_vs_human"].items():
            print(f"    {k:24s} AI {v['ai_mean']:7.3f}  > 人写p75上限 {v['human_p75_max']:7.3f}? "
                  f"{v['outside_p75']}   > 最大 {v['human_max']}? {v['outside_max']}")

    dest = ROOT / "results" / "human_band.json"
    dest.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print("写入", dest)


if __name__ == "__main__":
    main()
