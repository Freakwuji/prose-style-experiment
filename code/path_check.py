# -*- coding: utf-8 -*-
"""A/B 路径之争的配额自检（口径完全复用 _gen_v6_c2_check.fn_report）。

两臂唯一差异是"怎么达到标点 ≤.140"：
  A 臂（--arm A）：只查目标（= 上轮 c2b/c2c 的条件）
  B 臂（--arm B）：目标 + 分句数 ≤110/千字（压句内断开，逼它走长句）

句长是**结果变量**，不进 PASS/FAIL（见 plans/187 §一），但会打出来。

用法：
  python -X utf8 code/path_check.py results/gen_v8/pathA --arm A
  python -X utf8 code/path_check.py results/gen_v8/pathB --arm B --json
退出码：0 = 全 PASS，1 = 有未达标项。
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import _gen_v6_c2_check as g     # noqa: E402  句长/标点/引号等口径唯一来源
from clause_density import per_text   # noqa: E402  分句口径的唯一来源

COMMON = {
    "cjk": (1200, 1400),
    "paras": (13, 16),
    "para_len": (60, 110),
    "dial": (0.25, 0.30),
    "quote_per1k": (10.0, 12.0),
    "punct_dens_max": 0.140,
    "comma_max": 6,
    "ent_hits_min": 3,
    "ent_max_gap": 9,
    "ent_tail": 9,
}
ARM_EXTRA = {"A": {}, "B": {"clause_per_1000_max": 110.0}, "C": {}, "D": {"clause_per_1000_max": 110.0}}
# C 臂（plans/189）：pA 的条件删掉标点/分句配额 —— 这两项只记录、不判定。
NO_PUNCT_ARMS = {"C"}
# D 臂（plans/189 §五-1）：长段格式（c2 的 4–6 段 / 180–320 字）＋标点/分句配额。
ARM_PARA = {"D": (4, 6, 180, 320)}
ARM_PUNCT_SKIP = set()


def _n_over_45(text: str) -> int:
    """45 个汉字以上的句子数（只读显示，不进 PASS/FAIL）。"""
    import re
    return sum(1 for seg in re.split(r"[。！？!?…]+", text)
               if len(re.findall(r"[\u4e00-\u9fff]", seg)) >= 45)


def check_one(name: str, text: str, arm: str, no_ent: bool = False) -> dict:
    r = g.fn_report(name, text)
    fails: list[str] = []

    clo, chi = COMMON["cjk"]
    if not (clo <= r["cjk"] <= chi):
        fails.append("汉字 %d ∉ [%d,%d]" % (r["cjk"], clo, chi))

    lo, hi = ARM_PARA.get(arm, (COMMON["paras"][0], COMMON["paras"][1]))[:2]
    if not (lo <= r["paras"] <= hi):
        fails.append("段数 %d ∉ [%d,%d]" % (r["paras"], lo, hi))

    plo, phi = ARM_PARA.get(arm, (0, 0, COMMON["para_len"][0], COMMON["para_len"][1]))[2:]
    bad = [x for x in r["para_lens"] if not (plo <= x <= phi)]
    if bad:
        fails.append("段长越界 %s ∉ [%d,%d]" % (bad, plo, phi))

    dlo, dhi = COMMON["dial"]
    if not (dlo <= r["dial"] <= dhi):
        fails.append("对话 %.4f ∉ [%.2f,%.2f]" % (r["dial"], dlo, dhi))

    qlo, qhi = COMMON["quote_per1k"]
    if not (qlo <= r["quote_per1k"] <= qhi):
        fails.append("引号 %.2f/千字 ∉ [%.0f,%.0f]" % (r["quote_per1k"], qlo, qhi))

    if arm in NO_PUNCT_ARMS:
        r["punct_report_only"] = True
    elif r["punct_dens"] > COMMON["punct_dens_max"]:
        fails.append("标点密度 %.4f > %.3f" % (r["punct_dens"], COMMON["punct_dens_max"]))

    if r["max_comma"] > COMMON["comma_max"]:
        fails.append("单句最多逗号 %d > %d" % (r["max_comma"], COMMON["comma_max"]))

    if r["forbidden"]:
        fails.append("禁用喻词 %s" % "、".join(r["forbidden"]))

    cpmax = ARM_EXTRA[arm].get("clause_per_1000_max")
    # 分句口径与人类基线（101.3）同源：clause_density.per_text，不用 fn_report 的近似
    cd = per_text(text) or {}
    r["clause_per_1000"] = round(cd.get("clause_per_1000", 0.0), 1)
    r["clause_per_sent"] = round(cd.get("clause_per_sent", 0.0), 2)
    if cpmax is not None and r["clause_per_1000"] > cpmax:
        fails.append("分句 %.1f/千字 > %.0f" % (r["clause_per_1000"], cpmax))

    if not no_ent and not r["entities"]:
        fails.append("entities.json 里没有这篇的实体表")

    for ename, v in ({} if no_ent else r["entities"]).items():
        hits = len(v["sents"])
        if hits < COMMON["ent_hits_min"]:
            fails.append("%s 只出现 %d 次(<%d)" % (ename, hits, COMMON["ent_hits_min"]))
            continue
        if v["max_gap"] is not None and v["max_gap"] > COMMON["ent_max_gap"]:
            fails.append("%s 最大间隔 %d>%d" % (ename, v["max_gap"], COMMON["ent_max_gap"]))
        if v["tail"] is not None and v["tail"] > COMMON["ent_tail"]:
            fails.append("%s 末次到结尾 %d>%d" % (ename, v["tail"], COMMON["ent_tail"]))

    return {"file": name, "report": r, "fails": fails, "pass": not fails}


def main() -> int:
    ap = __import__("argparse").ArgumentParser()
    ap.add_argument("dir")
    ap.add_argument("--arm", choices=["A", "B", "C", "D"], required=True)
    ap.add_argument("--no-ent", action="store_true", help="跳过回访表判定（无回访表对照臂）")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    d = Path(a.dir)
    ent_path = d / "entities.json"
    if not a.no_ent and not ent_path.exists():
        print("缺 entities.json（回访表）：%s" % ent_path)
        return 1
    g.ENT = json.loads(ent_path.read_text(encoding="utf-8")) if not a.no_ent else {}

    files = sorted(p for p in d.glob("s*.md") if p.is_file())
    if not files:
        print("没找到 s*.md：%s" % d)
        return 1

    rows, npass = [], 0
    print("臂 %s ｜ 额外配额 %s" % (a.arm, ARM_EXTRA[a.arm] or "无（只查目标）"))
    for p in files:
        res = check_one(p.name, p.read_text(encoding="utf-8"), a.arm, a.no_ent)
        rows.append(res)
        r = res["report"]
        print("\n===== %s  %s =====" % (p.name, "PASS" if res["pass"] else "FAIL"))
        print("汉字 %d ｜ 段 %d ｜ 段长 %s" % (r["cjk"], r["paras"], r["para_lens"]))
        print("句长 %.2f ｜ 分句 %d ｜ 分句/千字 %.1f ｜ 分句/句 %.2f ｜ 虚词/分句 %.3f"
              % (r["sent_mean"], r["clauses"], r["clause_per_1000"],
                 r["clause_per_sent"], r["fw_per_clause"]))
        print("标点 %.4f ｜ 对话 %.4f ｜ 引号 %d 对(%.2f/千字) ｜ 单句最多逗号 %d"
              % (r["punct_dens"], r["dial"], r["quotes"], r["quote_per1k"], r["max_comma"]))
        # 只读显示（不进 PASS/FAIL）：句长配额类实验需要现场核对 45–55 字句数与 45+ 句数，
        # 没有这两个数，agent 会自己写脚本去数，直接把上下文烧光（R344 的教训）。
        print("句数 %d ｜ 45-55字句 %d ｜ 45+字句 %d ｜ 最长句 %d"
              % (r["sents"], r["long45_55"], _n_over_45(p.read_text(encoding="utf-8")), r["longest"]))
        if res["pass"]:
            npass += 1
        else:
            for f in res["fails"]:
                print("  ✗ %s" % f)

    print("\n%d/%d PASS" % (npass, len(files)))
    if a.json:
        out = {"arm": a.arm, "extra": ARM_EXTRA[a.arm], "common": COMMON,
               "per_file": {r["file"]: {"pass": r["pass"], "fails": r["fails"],
                                        "report": r["report"]} for r in rows},
               "n_pass": npass, "n_files": len(files)}
        (d / "check.json").write_text(json.dumps(out, ensure_ascii=False, indent=1),
                                      encoding="utf-8", newline="")
        print("→ %s" % (d / "check.json"))
    return 0 if npass == len(files) else 1


if __name__ == "__main__":
    raise SystemExit(main())
