# -*- coding: utf-8 -*-
"""C2 复现批的配额 + 回访表自检（口径完全复用 _gen_v6_c2_check.fn_report）。

与 `_gen_v6_c2_check.py` 的区别：实体表不再硬编码，改从目录下的
`entities.json` 读取（生成方在动笔前先列，即"显式回访表"本身）：

  {"s1.md": {"沈岚": ["沈岚"], "保温杯": ["保温杯", "杯盖"], ...}, ...}

检查项（对应 gen_v6/c2 的条件）：
  段数 4-6 ｜ 每段 180-320 汉字 ｜ 对话 0.25-0.30 ｜ 引号 10-12 对/千字
  标点 ≤0.140 ｜ 单句逗号 ≤6 ｜ 禁用喻词 0 ｜ 每实体 ≥3 次、最大间隔 ≤9 句、末次到尾 ≤9 句

用法：
  python -X utf8 code/c2_repl_check.py results/gen_v7/c2b
  python -X utf8 code/c2_repl_check.py results/gen_v7/c2b --json
退出码：0 = 全 PASS，1 = 有未达标项（供生成方自检循环使用）。
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import _gen_v6_c2_check as g   # noqa: E402  口径唯一来源

QUOTA = {
    "cjk": (1200, 1400),
    "paras": (4, 6),
    "para_len": (180, 320),
    "dial": (0.25, 0.30),
    "quote_per1k": (10.0, 12.0),
    "punct_dens_max": 0.140,
    "sent_intra_gt6_max": 0,
    "ent_hits_min": 3,
    "ent_max_gap": 9,
    "ent_tail": 9,
}


def check_one(name: str, text: str) -> dict:
    r = g.fn_report(name, text)
    fails: list[str] = []

    clo, chi = QUOTA["cjk"]
    if not (clo <= r["cjk"] <= chi):
        fails.append("汉字 %d ∉ [%d,%d]" % (r["cjk"], clo, chi))

    lo, hi = QUOTA["paras"]
    if not (lo <= r["paras"] <= hi):
        fails.append("段数 %d ∉ [%d,%d]" % (r["paras"], lo, hi))

    plo, phi = QUOTA["para_len"]
    bad = [x for x in r["para_lens"] if not (plo <= x <= phi)]
    if bad:
        fails.append("段长越界 %s ∉ [%d,%d]" % (bad, plo, phi))

    dlo, dhi = QUOTA["dial"]
    if not (dlo <= r["dial"] <= dhi):
        fails.append("对话 %.4f ∉ [%.2f,%.2f]" % (r["dial"], dlo, dhi))

    qlo, qhi = QUOTA["quote_per1k"]
    if not (qlo <= r["quote_per1k"] <= qhi):
        fails.append("引号 %.2f/千字 ∉ [%.0f,%.0f]" % (r["quote_per1k"], qlo, qhi))

    if r["punct_dens"] > QUOTA["punct_dens_max"]:
        fails.append("标点密度 %.4f > %.3f" % (r["punct_dens"], QUOTA["punct_dens_max"]))

    if r["sent_intra_gt6"] > QUOTA["sent_intra_gt6_max"]:
        fails.append("句内标点 >6 的句子 %d 个" % r["sent_intra_gt6"])

    if r["forbidden"]:
        fails.append("禁用喻词 %s" % "、".join(r["forbidden"]))

    if not r["entities"]:
        fails.append("entities.json 里没有这篇的实体表")

    ent_fail = []
    for ename, v in r["entities"].items():
        hits = len(v["sents"])
        if hits < QUOTA["ent_hits_min"]:
            ent_fail.append("%s 只出现 %d 次(<%d)" % (ename, hits, QUOTA["ent_hits_min"]))
            continue
        if v["max_gap"] is not None and v["max_gap"] > QUOTA["ent_max_gap"]:
            ent_fail.append("%s 最大间隔 %d>%d" % (ename, v["max_gap"], QUOTA["ent_max_gap"]))
        if v["tail"] is not None and v["tail"] > QUOTA["ent_tail"]:
            ent_fail.append("%s 末次到结尾 %d>%d" % (ename, v["tail"], QUOTA["ent_tail"]))
    fails.extend(ent_fail)

    return {"file": name, "report": r, "fails": fails, "pass": not fails}


def main() -> int:
    ap = __import__("argparse").ArgumentParser()
    ap.add_argument("dir")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--loose-punct", action="store_true",
                    help="不判标点密度上限（只报不判）——用于复现 c2 时不带标点配额的那批")
    a = ap.parse_args()
    if a.loose_punct:
        QUOTA["punct_dens_max"] = 9.9
    d = Path(a.dir)
    ent_path = d / "entities.json"
    if not ent_path.exists():
        print("缺 entities.json（回访表）：%s" % ent_path)
        return 1
    ent = json.loads(ent_path.read_text(encoding="utf-8"))
    g.ENT = ent                      # 注入本批实体表

    files = sorted(p for p in d.glob("s*.md") if p.is_file())
    if not files:
        print("没找到 s*.md：%s" % d)
        return 1

    rows, npass = [], 0
    for p in files:
        res = check_one(p.name, p.read_text(encoding="utf-8"))
        rows.append(res)
        r = res["report"]
        print("\n===== %s  %s =====" % (p.name, "PASS" if res["pass"] else "FAIL"))
        print("汉字 %d ｜ 段 %d ｜ 段长 %s" % (r["cjk"], r["paras"], r["para_lens"]))
        print("句长 %.2f ｜ 分句/句 %.2f ｜ 虚词/分句 %.3f"%(r["sent_mean"],r["clause_per_sent"],r["fw_per_clause"]))
        print("标点 %.4f ｜ 对话 %.4f ｜ 引号 %d 对(%.2f/千字) ｜ 单句最多逗号 %d"
              % (r["punct_dens"], r["dial"], r["quotes"], r["quote_per1k"], r["max_comma"]))
        for k, v in r["entities"].items():
            print("  %-8s 句 %s ｜ 间隔 %s ｜ 最大 %s ｜ 末次到尾 %s"
                  % (k, v["sents"], v["gaps"], v["max_gap"], v["tail"]))
        if res["pass"]:
            npass += 1
        else:
            for f in res["fails"]:
                print("  ✗ %s" % f)

    print("\n%d/%d PASS" % (npass, len(files)))
    if a.json:
        out = {"per_file": {r["file"]: {"pass": r["pass"], "fails": r["fails"],
                                        "report": r["report"]} for r in rows},
               "n_pass": npass, "n_files": len(files), "quota": QUOTA}
        (d / "check.json").write_text(json.dumps(out, ensure_ascii=False, indent=1),
                                      encoding="utf-8", newline="")
        print("→ %s" % (d / "check.json"))
    return 0 if npass == len(files) else 1


if __name__ == "__main__":
    raise SystemExit(main())
