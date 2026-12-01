#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""引号口径审计：旧口径 quote_per1k 只数 “”，若样本用「」或 ASCII " 就会算成 0。

对已有 51 份样本、作者 8 章、刘慈欣、网文重算 quote_any_per1k，报差异。
输出 results/quote_audit.json
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
from metrics import book_chapters, metrics, n_chars  # noqa: E402

R = ROOT / "results"
rows = []


def audit(name, text, recorded=None):
    m = metrics(text)
    q1, qa = m["quote_per1k"], m["quote_any_per1k"]
    rows.append({"source": name, "chars": m["chars"], "quote_per1k": q1,
                 "quote_any_per1k": qa, "differs": abs(q1 - qa) > 1e-9,
                 "recorded_quote_per1k": recorded})
    return q1, qa


def main():
    # 旧样本
    for fn in ("results.json", "results_m2.json", "results_m3.json"):
        d = json.loads((R / fn).read_text(encoding="utf-8"))
        for s in d["samples"]:
            if s.get("status") != "ok":
                continue
            f = ROOT / s["sample_file"]
            if not f.exists():
                continue
            audit(f"{fn}:{s['id']}", f.read_text(encoding="utf-8"),
                  s["metrics"].get("quote_per1k"))
    # 作者整章
    for n, t in book_chapters():
        audit(f"作者第{n}章", t)
    # 刘慈欣（抽 20 部）
    liu = json.loads((R / "corpus_liu.json").read_text(encoding="utf-8"))
    src = ROOT / "data" / "corpora" / "liu.txt"
    rows.append({"note": "刘慈欣与网文只做整体口径说明，不逐篇重算",
                 "liu_files": liu.get("n_works"), "liu_quote": liu["baselines"]["works"]["mu"]["quote_per1k"]})
    # 网文（每本前 200k 字抽样）
    for p in sorted((ROOT / "data" / "corpora" / "webnovels").glob("*.txt")):
        t = p.read_text(encoding="utf-8", errors="ignore")[:200000]
        audit(f"网文:{p.stem}(前20万字)", t)

    old = [r for r in rows if r.get("source", "").startswith("results")]
    bad = [r for r in old if r["differs"]]
    out = {"note": "quote_per1k 只数 “”，quote_any_per1k 数 “”「」ASCII\" 四种开引号",
           "rows": rows,
           "summary": {"old_samples_checked": len(old), "old_samples_affected": len(bad),
                       "affected_ids": [r["source"] for r in bad]}}
    (R / "quote_audit.json").write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")

    print(f"旧样本 {len(old)} 份，引号口径有差异 {len(bad)} 份")
    for r in bad:
        print(f"  {r['source']:28s} quote {r['quote_per1k']:6.2f} → any {r['quote_any_per1k']:6.2f}")
    print("\n作者 8 章：")
    for r in rows:
        if r.get("source", "").startswith("作者"):
            print(f"  {r['source']:10s} quote {r['quote_per1k']:6.2f}  any {r['quote_any_per1k']:6.2f}"
                  f"  {'差异' if r['differs'] else '一致'}")
    print("\n网文抽样：")
    for r in rows:
        if r.get("source", "").startswith("网文"):
            print(f"  {r['source'][:26]:28s} quote {r['quote_per1k']:6.2f}  any {r['quote_any_per1k']:6.2f}")
    print("写入", R / "quote_audit.json")


if __name__ == "__main__":
    main()
