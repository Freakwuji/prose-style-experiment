# -*- coding: utf-8 -*-
"""R304 总账校验：plans/172 里每个引用数字都必须能在 results/*.json 里找到来源。

做法：从结果文件**重新算**关键数字，再断言它以相同格式出现在文档里。
任一不匹配即 FAIL（退出码 1）。

用法：python -X utf8 code/ledger_verify.py
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
R = ROOT / "results"
DOC = ROOT / "plans" / "172-总账与不可伪造清单-2026-12-04.md"


def j(name):
    return json.loads((R / name).read_text(encoding="utf-8"))


def main() -> int:
    doc = DOC.read_text(encoding="utf-8")
    fp, v3, v4, ce = j("style_fingerprint.json"), j("humanize_v3.json"), j("pipeline_v4.json"), j("content_eval.json")
    ja, jf, jc, jp = j("judge_abs.json"), j("judge_form.json"), j("judge_combo.json"), j("judge_persona.json")
    opn, scn, ra, cov = j("openings.json"), j("scene_concentration.json"), j("rewrite_audit.json"), j("subject_coverage.json")

    checks = [
        ("指纹 句长 人", "%.3f" % fp["summary"]["sent_mean"]["human"]),
        ("指纹 句长 机", "%.3f" % fp["summary"]["sent_mean"]["machine"]),
        ("指纹 句长 AUC", "%.3f" % fp["summary"]["sent_mean"]["auc"]),
        ("指纹 标点 人", "%.3f" % fp["summary"]["punct_dens"]["human"]),
        ("指纹 标点 机", "%.3f" % fp["summary"]["punct_dens"]["machine"]),
        ("指纹 段长 人", "%.3f" % fp["summary"]["para_len"]["human"]),
        ("指纹 段长 机", "%.3f" % fp["summary"]["para_len"]["machine"]),
        ("指纹 复读 人", "%.3f" % fp["summary"]["four_gram"]["human"]),
        ("指纹 复读 机", "%.3f" % fp["summary"]["four_gram"]["machine"]),
        ("v4 句长", "%.3f" % v4["metric"]["sent_mean"]["v4"]),
        ("v4 段长", "%.3f" % v4["metric"]["para_len"]["v4"]),
        ("v4 标点", "%.3f" % v4["metric"]["punct_dens"]["v4"]),
        ("v4 质心距离", "%.2f" % v4["dist"]["v4"]),
        ("人类自距", "%.2f" % v4["dist"]["human"]),
        ("v3 质心距离", "%.2f" % v3["dist"]["after"]),
        ("内容层 质心距离", "%.2f" % v4["dist"]["content"]),
        ("AUC偏离 原", "%.3f" % v4["dev_before"]),
        ("AUC偏离 内容层", "%.3f" % v4["dev_content"]),
        ("AUC偏离 v4", "%.3f" % v4["dev_v4"]),
        ("判官 具名人", "%.2f" % ja["named"]["overall"]["human"]),
        ("判官 具名机", "%.2f" % ja["named"]["overall"]["machine"]),
        ("判官 具名AUC", "%.3f" % ja["named"]["overall"]["auc"]),
        ("判官 匿名人", "%.2f" % ja["anon"]["overall"]["human"]),
        ("判官 匿名机", "%.2f" % ja["anon"]["overall"]["machine"]),
        ("判官 匿名AUC", "%.3f" % ja["anon"]["overall"]["auc"]),
        ("形式轻改", "%d/%d" % (jf["form_total"]["hits"], jf["form_total"]["n"])),
        ("组合配方", "%d/%d" % (jc["hits"], jc["n"])),
        ("人格一致", "%d/%d" % (jp["all_same"], jp["pe1"]["n"])),
        ("开头重复", "%d 个开头" % opn["opening_keys"]),
        ("开头共用", "%d 个被 ≥2 篇共用" % opn["shared_openings"]),
        ("机器含人名", "%d/%d" % (scn["machine"]["any_name"], scn["machine"]["n"])),
        ("人写含人名", "%d/%d" % (scn["human"]["any_name"], scn["human"]["n"])),
        ("纯标点搬运", "%d/%d 篇" % (ra["identical_after_strip"], 12)),
        ("相似度", "%.4f" % ra["sim_mean"]),
        ("句号变化", "%d→%d" % tuple(ra["period"])),
        ("段数变化", "%d→%d" % tuple(ra["para"])),
        ("内容层相似度", "%.3f" % ce["fidelity"]["内容层改写"]["sim"]),
        ("可判定句对 人", "%.2f" % cov["human"]["pairs"]),
        ("可判定句对 机", "%.2f" % cov["machine"]["pairs"]),
    ]
    hu = j("humanize.json")
    checks += [("v2 句长", "%.1f" % hu["metric"]["sent_mean"]["after"]),
               ("v2 标点", "%.3f" % hu["metric"]["punct_dens"]["after"]),
               ("v2 质心距离", "%.2f" % hu["dist"]["after"])]
    bad = []
    print("== R304 总账校验（文档 vs 结果文件）")
    for label, token in checks:
        ok = token in doc
        print("   %-14s %-12s %s" % (label, token, "PASS" if ok else "**FAIL**"))
        if not ok:
            bad.append((label, token))
    print("\n   %d/%d 通过" % (len(checks) - len(bad), len(checks)))
    if bad:
        print("   未找到：%s" % bad)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
