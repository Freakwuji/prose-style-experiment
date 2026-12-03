# -*- coding: utf-8 -*-
"""R104：同一装置、只改篇幅——顶针到底是「压缩的痕迹」还是「模型的癖好」？

## 为什么做这个
`plans/61` §6.2 发现：600–900 汉字这一带宽顶针超阈率 **65.1%**（均值 8.75/千），
而 900+ 只有 38.4%（均值 3.29）。我据此写了一句「顶针是为凑长度而压缩的痕迹」。
那句话是**观察推出来的假设，没测过**。本文件测它。

## 怎么测
装置（`results/prompts_r102/s1n13.txt`，N4 + 三条缺陷规则）**一个字不动**，
只把三处篇幅数字按比例缩放：总字数、句数、段数。

    小：约 450 字 / 十二到十四句 / 四到五个自然段
    中：约 900 字 / 二十到二十三句 / 七到八个自然段（≈ 原装置折半）
    大：约 1800 字 / 四十到四十四句 / 十四到十六个自然段

每档 2 份，同一模型同一温度，只有种子不同。若「压缩痕迹」成立：
**小篇幅的顶针率应显著高于大篇幅**；若不成立（三档差不多），那 600–900 的脏就是别的原因
（比如那一带的臂恰好是某几代装置），假设要撤回。

用法：python -X utf8 code/r104_length.py [--n 2] [--dry-run]
输出：results/samples_r104/*.md、results/r104_length.json
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import gen_r102 as GEN          # noqa: E402  同一套生成通道（官方 deepseek-flash / temp 0.85）
from probe_defects import rate_of_text   # noqa: E402

SRC = ROOT / "results" / "prompts_r102" / "s1n13.txt"
OUT = ROOT / "results" / "samples_r104"

# (档名, 总字数, 句数, 段数)
SCALES = [
    ("S450", 450, "十二到十四", "四到五"),
    ("S900", 900, "二十到二十三", "七到八"),
    ("S1800", 1800, "四十到四十四", "十四到十六"),
]

NUM = "一二三四五六七八九十百"
SUBS = [
    (r"约 \d+ 字", "约 {n} 字"),
    (r"[%s]+到[%s]+句" % (NUM, NUM), "{s}句"),
    (r"全段分[%s]+到[%s]+个自然段" % (NUM, NUM), "全段分{d}个自然段"),
]


def scale_prompt(base: str, n: int, sents: str, paras: str) -> str:
    """只改三处篇幅数字，其余一字不动。"""
    t = base
    t = re.sub(SUBS[0][0], SUBS[0][1].format(n=n), t, count=1)
    t = re.sub(SUBS[1][0], SUBS[1][1].format(s=sents), t, count=1)
    t = re.sub(SUBS[2][0], SUBS[2][1].format(d=paras), t, count=1)
    return t


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--n", type=int, default=2, help="每档份数")
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()

    base = SRC.read_text(encoding="utf-8")
    OUT.mkdir(parents=True, exist_ok=True)
    rows, stamp = [], []
    seed = 4100
    for label, n, sents, paras in SCALES:
        prompt = scale_prompt(base, n, sents, paras)
        changed = sum(1 for x, y in zip(base.split("\n"), prompt.split("\n")) if x != y)
        print("[%s] 目标 %d 字，改写行数 %d" % (label, n, changed))
        for k in range(a.n):
            seed += 1
            name = "%s_%d.md" % (label, k + 1)
            if a.dry_run:
                print("   %-12s 种子 %d（dry-run）" % (name, seed))
                continue
            txt, secs = GEN.call(prompt, seed)
            (OUT / name).write_text(txt + "\n", encoding="utf-8")
            cjk = sum(1 for ch in txt if "\u4e00" <= ch <= "\u9fff")
            r = rate_of_text(txt)
            n_sent = len([x for x in re.split(r"[。！？]", txt) if len(x.strip()) > 1])
            rpw = {} if True else {}
            rows.append({"file": name, "scale": label, "n_cjk": cjk,
                         "anad_per1k": round(r, 2), "sentences": n_sent,
                         "cjk_per_sent": round(cjk / max(n_sent, 1), 1), "seconds": round(secs, 1)})
            stamp.append({"file": name, "model": GEN.MODEL, "temperature": GEN.TEMP,
                          "seed": seed, "prompt_sha16": __import__("hashlib").sha256(
                              prompt.encode("utf-8")).hexdigest()[:16], "scale": label})
            print("   %-12s %5d 汉字  %4d 句  顶针 %.2f/千  %.1fs" % (name, cjk, n_sent, r, secs))

    if a.dry_run:
        return 0

    # 汇总：三档的顶针率
    print("\n按篇幅汇总：")
    print("%-6s %5s %8s %8s %10s %10s" % ("档", "份数", "汉字均值", "句数均值", "顶针/千均值", "字/句均值"))
    summ = {}
    for label, _, _, _ in SCALES:
        sub = [r for r in rows if r["scale"] == label]
        if not sub:
            continue
        m = lambda k: sum(x[k] for x in sub) / len(sub)      # noqa: E731
        summ[label] = {"n": len(sub), "n_cjk": m("n_cjk"), "sentences": m("sentences"),
                       "anad_per1k": m("anad_per1k"), "cjk_per_sent": m("cjk_per_sent")}
        print("%-6s %5d %8.0f %8.1f %10.2f %10.1f" % (
            label, len(sub), m("n_cjk"), m("sentences"), m("anad_per1k"), m("cjk_per_sent")))

    px = [summ[k]["anad_per1k"] for k in summ]
    print("\n判定：%s" % (
        "小篇幅明显更高 → 压缩痕迹假设得到支持"
        if len(px) == 3 and px[0] > px[2] * 1.5 else
        "三档看不出单调关系 → 压缩痕迹假设**不成立**，600–900 那带的脏另有来源（撤回 plans/61 §6.2 的说法）"))

    out = {"scales": summ, "rows": rows, "stamp": stamp,
           "device": "results/prompts_r102/s1n13.txt（只改篇幅数字）"}
    (ROOT / "results" / "r104_length.json").write_text(
        json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    (OUT / "stamp.json").write_text(json.dumps(stamp, ensure_ascii=False, indent=1), encoding="utf-8")
    print("→ results/r104_length.json、results/samples_r104/stamp.json")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
