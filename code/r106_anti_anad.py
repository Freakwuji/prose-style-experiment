# -*- coding: utf-8 -*-
"""R106：加一条「禁复述」规则，顶针这根轴稳不稳得住？

## 从哪来
`plans/65` §3 猜了三个方差来源，第一个是可测的：装置从没说「不要复述上一句的词」。
R103 七份的顶针从 0.00 跳到 9.36（同一 prompt！），若这是「没禁止」造成的，
加一条纯定性规则应当把它压到低位**并且变稳**。

## 装置
`results/prompts_r103/s1n14.txt` 原文，只在末尾追加一节（不动原有任何一句）：

    【禁复述】不要把上一句结尾的词（或它的同义改写）放在下一句开头；
    整篇不要出现「……X。X……」这种首尾接续。宁可换一个主语，也不要重复那个词。

## 判读
- 主指标：顶针/千（4 份的均值、极差）；
- 对照：同一 prompt 无此规则时 7 份的均值 3.27、极差 0.00–9.36（`plans/65`）；
- 副指标：另三类缺陷（助词省略、无主短句占比、喻体）不能被这条规则带坏；
- 附带：H 带在带根数（看有没有拿工期换人味）。

用法：python -X utf8 code/r106_anti_anad.py [--n 4] [--dry-run]
输出：results/samples_r106/*.md、results/r106_anti_anad.json
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import gen_r102 as GEN          # noqa: E402
import gate_axes as G           # noqa: E402
import probe_defects as PD      # noqa: E402

BASE = ROOT / "results" / "prompts_r103" / "s1n14.txt"
OUT = ROOT / "results" / "samples_r106"
PROMPTS = ROOT / "results" / "prompts_r106"

RULE = """
【禁复述】不要把上一句结尾的词（或它的同义改写）放到下一句开头。
整篇不要出现「……X。X……」这种首尾接续。宁可换一个主语，也不要重复那个词。
不要在相邻两句里重复同一个名词或动词。
"""

# 与检测器等宽的强规则：检测器数的是「相邻两句共用任何两字以上的词」（含句内小句之间），
# 上面那条窄规则只禁了「上句尾 → 下句头」。若窄规则无效，必须排除「规则写得比尺子窄」这个解释。
RULE_BROAD = """
【禁重复】相邻两句之间，不要重复出现任何两个字以上的词——人名、地名、专有名词除外。
逗号隔开的小句之间也一样：上一小句用过的动词、名词，下一小句换一个说法。
写完自己检查一遍：任意相邻两句，找不出一个共有的两字词，才算合格。
"""

GATE = json.loads((ROOT / "results" / "gate.json").read_text(encoding="utf-8"))


def h_inband(text: str) -> int:
    ax = G.axes(text) or {}
    st = GATE["bands"]["H"]["stats"]
    return sum(1 for k in G.ALL_AXES if k in ax and st[k]["p10"] <= ax[k] <= st[k]["p90"])


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--n", type=int, default=4)
    ap.add_argument("--vari", default="narrow", choices=["narrow", "broad"],
                    help="narrow=禁顶针窄规则；broad=与检测器等宽的禁重复规则")
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()

    rule = RULE if a.vari == "narrow" else RULE_BROAD
    out_dir = OUT if a.vari == "narrow" else (ROOT / "results" / "samples_r107")
    pname = "s1n16.txt" if a.vari == "narrow" else "s1n17.txt"
    seed0 = 1600 if a.vari == "narrow" else 1700
    prompt = BASE.read_text(encoding="utf-8") + rule
    out_dir.mkdir(parents=True, exist_ok=True)
    PROMPTS.mkdir(parents=True, exist_ok=True)
    (PROMPTS / pname).write_text(prompt, encoding="utf-8")
    print("装置 sha16 = %s（R103 原文 + %s 规则一节）"
          % (hashlib.sha256(prompt.encode("utf-8")).hexdigest()[:16], "窄" if a.vari == "narrow" else "宽"))

    rows, stamp = [], []
    for k in range(a.n):
        seed = seed0 + 1 + k
        name = "s1_r%d.md" % seed
        if a.dry_run:
            print("   %-12s 种子 %d（dry-run）" % (name, seed))
            continue
        txt, secs = GEN.call(prompt, seed)
        (out_dir / name).write_text(txt + "\n", encoding="utf-8")
        m = PD.measure(txt)
        rows.append({"file": name, "n_cjk": m["hanzi"], "anad": round(m["anad_per1k"], 2),
                     "e_per1k": round(m["e_per1k"], 2), "s_ratio": round(m["s_ratio"], 4),
                     "m_per1k": round(m["m_per1k"], 2), "h_inband": h_inband(txt),
                     "seconds": round(secs, 1)})
        stamp.append({"file": name, "model": GEN.MODEL, "temperature": GEN.TEMP, "seed": seed,
                      "device": "results/prompts_r106/%s" % pname,
                      "prompt_sha16": hashlib.sha256(prompt.encode("utf-8")).hexdigest()[:16]})
        print("   %-12s %4d 汉字  顶针 %5.2f  助词 %4.2f  无主 %5.1f%%  H %2d/13  %.1fs" % (
            name, m["hanzi"], m["anad_per1k"], m["e_per1k"], 100 * m["s_ratio"],
            rows[-1]["h_inband"], secs))

    if a.dry_run:
        return 0

    an = [r["anad"] for r in rows]
    tag = "R106（窄规则）" if a.vari == "narrow" else "R107（宽规则）"
    print("\n对照：")
    print("  R103（无此规则，7 份）：均值 3.27  极差 0.00–9.36  超阈(>4.0) 2/7")
    print("  %s（%d 份）：均值 %.2f  极差 %.2f–%.2f  超阈(>4.0) %d/%d" % (
        tag, len(an), sum(an) / len(an), min(an), max(an), sum(1 for x in an if x > 4.0), len(an)))
    print("  副指标：助词省略 %s、无主占比 %.1f%%–%.1f%%、H 带在带 %d–%d/13" % (
        "全 0" if all(r["e_per1k"] == 0 for r in rows) else "有命中",
        100 * min(r["s_ratio"] for r in rows), 100 * max(r["s_ratio"] for r in rows),
        min(r["h_inband"] for r in rows), max(r["h_inband"] for r in rows)))

    ok = max(an) < 4.0 and sum(an) / len(an) < 2.0
    print("\n判定：%s" % (
        "规则有效——顶针被压到低位且不再越界，说明这根轴是「可遵守的规则」而非模型的硬约束"
        if ok else
        "规则**没压住**（仍有样本 >4.0 或均值仍高）——顶针不是「忘记禁止」造成的，换解释"))

    out = {"device": "results/prompts_r106/%s" % pname, "variant": a.vari,
           "rows": rows, "stamp": stamp,
           "baseline_r103": {"mean": 3.27, "min": 0.00, "max": 9.36, "over": "2/7"},
           "this_run": {"mean": round(sum(an) / len(an), 2), "min": min(an), "max": max(an),
                        "over": "%d/%d" % (sum(1 for x in an if x > 4.0), len(an))}}
    jname = "r106_anti_anad.json" if a.vari == "narrow" else "r107_broad_rule.json"
    (ROOT / "results" / jname).write_text(
        json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    (out_dir / "stamp.json").write_text(json.dumps(stamp, ensure_ascii=False, indent=1), encoding="utf-8")
    print("→ results/%s" % jname)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
