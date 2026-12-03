# -*- coding: utf-8 -*-
"""R301 总账：把本系列 195+ 轮的关键数字从**结果文件**里读出来，不手抄。

只读 results/*.json，输出 results/ledger.json + 控制台一页纸表格。
缺文件的条目记为 null 并在 missing 里列出，绝不填猜的数。

用法：python -X utf8 code/ledger.py --json
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
R = ROOT / "results"


def j(name: str):
    p = R / name
    if not p.exists():
        return None
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except Exception:
        return None


def get(d, *path, default=None):
    for k in path:
        if not isinstance(d, dict) or k not in d:
            return default
        d = d[k]
    return d


def main() -> int:
    ap = __import__("argparse").ArgumentParser()
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()

    fp = j("style_fingerprint.json")
    v3 = j("humanize_v3.json")
    v4 = j("pipeline_v4.json")
    ce = j("content_eval.json")
    re_ = j("rewrite_eval.json")
    ra = j("rewrite_audit.json")
    ja = j("judge_abs.json")
    jf = j("judge_form.json")
    jd = j("judge_dose.json")
    jc = j("judge_combo.json")
    jp = j("judge_persona.json")
    dup = j("c18b_dup.json")
    mtd = j("mt_dup.json")
    opn = j("openings.json")
    scn = j("scene_concentration.json")
    sub = j("subject_stats.json")
    cov = j("subject_coverage.json")
    hu = j("humanize.json")

    ledger: dict = {"fingerprint": {}, "pipelines": {}, "judge": {}, "forensics": {},
                    "subjects": {}, "missing": []}

    def need(name, val):
        if val is None:
            ledger["missing"].append(name)
        return val

    # 指纹基线（R266）
    for k in ("sent_mean", "punct_dens", "para_len", "four_gram", "mattr", "dial_ratio", "burstiness"):
        row = get(fp, "summary", k)
        if row is None:
            row = get(fp, k)
        if isinstance(row, dict):
            ledger["fingerprint"][k] = {kk: row.get(kk) for kk in ("human", "machine", "auc") if kk in row}
        elif row is not None:
            ledger["fingerprint"][k] = row
    need("style_fingerprint", fp)

    # 三条管线
    for tag, doc, key in (("v3", v3, "metric"), ("v4", v4, "metric"), ("content", ce, None)):
        if doc is None:
            ledger["missing"].append(tag)
            continue
        m = doc.get(key) if key else doc
        entry = {}
        for k, v in (m or {}).items():
            if isinstance(v, dict) and "human" in v:
                entry[k] = {kk: v.get(kk) for kk in ("human", "before", "content", "after", "after_0",
                                                    "auc_before", "auc_after", "auc_v4", "auc_content")
                            if v.get(kk) is not None}
        ledger["pipelines"][tag] = {"metrics": entry,
                                    "dist": doc.get("dist"), "dev": {k: v for k, v in doc.items()
                                                                     if k.startswith("dev_")}}
    # 判官
    for tag, doc in (("abs", ja), ("form", jf), ("dose", jd), ("combo", jc), ("persona", jp)):
        if doc is None:
            ledger["missing"].append("judge_" + tag)
            continue
        ledger["judge"][tag] = doc if isinstance(doc, (int, float, str)) else {
            k: v for k, v in doc.items() if not isinstance(v, list)} if isinstance(doc, dict) else doc
    # 取证
    for tag, doc in (("c18b_dup", dup), ("mt_dup", mtd), ("openings", opn), ("scene", scn)):
        if doc is None:
            ledger["missing"].append(tag)
            continue
        ledger["forensics"][tag] = doc if not isinstance(doc, dict) else {
            k: v for k, v in doc.items() if not isinstance(v, list)}
    # 主语
    for tag, doc in (("stats", sub), ("coverage", cov)):
        if doc is None:
            ledger["missing"].append("subject_" + tag)
            continue
        ledger["subjects"][tag] = doc.get("summary", doc)
    if hu is not None:
        ledger["pipelines"]["v2"] = hu if not isinstance(hu, dict) else {
            k: v for k, v in hu.items() if not isinstance(v, list)}

    print("== R301 总账（来源：results/*.json）")
    print("\n[指纹基线 R266]")
    for k, v in ledger["fingerprint"].items():
        print("   %-12s %s" % (k, v))
    print("\n[管线：到人类质心距离]")
    for tag, v in ledger["pipelines"].items():
        if isinstance(v, dict) and "dist" in v:
            print("   %-8s %s" % (tag, v.get("dist")))
    print("\n[判官结果]")
    for tag, v in ledger["judge"].items():
        keys = list(v)[:6] if isinstance(v, dict) else v
        print("   %-8s %s" % (tag, keys))
    print("\n[取证]")
    for tag, v in ledger["forensics"].items():
        print("   %-10s %s" % (tag, list(v)[:6] if isinstance(v, dict) else v))
    print("\n[主语]")
    for tag, v in ledger["subjects"].items():
        print("   %-9s %s" % (tag, v))
    print("\n缺文件：%s" % (ledger["missing"] or "无"))

    if a.json:
        (R / "ledger.json").write_text(json.dumps(ledger, ensure_ascii=False, indent=1),
                                       encoding="utf-8", newline="")
        print("→ results/ledger.json")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
