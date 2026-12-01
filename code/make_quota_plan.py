# -*- coding: utf-8 -*-
"""按作者的**经验分布**抽样，决定每份样本的「量化语域」。

为什么不直接在段落内部随机撒数字：
  实测作者相邻窗口的数字密度相关 r = +0.459，篇内波动是篇间波动的 1.70 倍。
  即密度跟着题材连续起伏，不是逐段独立跳动。段内随机撒数字会把它打成白噪声：
  整体分布可能对，局部结构全错，读起来像「随机加噪」。

为什么随机仍然是对的层级：
  本项目样本是 1200 字单场景片段，一个样本内部没有空间容纳起伏。
  要匹配的是**跨样本的分布**，不是段内跳动。
  于是随机抽取的是「这一份属于哪种量化语域」，不是「这一段放几个数字」。

**分档与权重一律从语料分位算出，不手抄任何数字。**
分档边界取 num_unit_per1k 的经验分位 [p20, p50, p75, p95]，
各档权重 = 该档窗口占比，各档代表值 = 该档窗口均值。
这样加权均值严格等于全语料均值，不会出现「拍的权重把期望拉高 36%」那种错。
"""
import json
import statistics as st
import sys
from pathlib import Path

ROOT = Path(r"D:\My World\Study\项目\文风")
sys.path.insert(0, str(ROOT / "code"))

import corpus_pools as cp                                   # noqa: E402
from split_liucixin import SRC, split_works                  # noqa: E402
from metrics import n_chars, paragraphs                      # noqa: E402
from narrative_dims import narr_dims                         # noqa: E402

RES = ROOT / "results"
OUT = RES / "quota_plan.json"
LO, HI = 700, 1300
CUTS = [0.20, 0.50, 0.75, 0.95]        # 分位切点

BRIEFS = {
    0: "这一段几乎不出现具体数字。靠动作、感官、人物的反应推进；需要说明的地方用"
       "「很快」「好几个」「比上次短」这类不给量值的说法带过。",
    1: "这一段的数字是零星的：一两处读数、一个尺寸或一个时间，多数地方不给量值。",
    2: "这一段里对设备、参数、数值的交代较多，会有好几处读数或换算，"
       "人物的判断落在具体数字上。",
    3: "这一段里数字出现得更密：读数、规格、换算接连出现，"
       "但仍服务于人物正在做的判断，不是罗列。",
    4: "这一段接近工程记录：读数、规格、换算成串出现，数字本身就是内容，"
       "人物的反应被压在数字后面。",
}


def windows(text):
    buf = ""
    for p in paragraphs(text):
        buf = (buf + "\n" + p) if buf else p
        if n_chars(buf) >= LO:
            if n_chars(buf) <= HI:
                yield buf
            buf = ""


def main() -> int:
    n_per_scene = int(sys.argv[1]) if len(sys.argv) > 1 else 8
    pools = json.loads((RES / "corpus_pools.json").read_text(encoding="utf-8"))["pools"]
    _, works, _ = split_works(SRC.read_text(encoding="utf-8-sig", errors="replace"))
    by = {w["num"]: w for w in works}

    vals = []
    for n in pools["reference"]["nums"]:
        body, _ = cp.clean(by[n]["body"], n)
        vals.extend(narr_dims(w)["num_unit_per1k"] for w in windows(body))
    vals.sort()
    print(f"参照窗口 n={len(vals)}，均值 {sum(vals)/len(vals):.2f}")

    bounds = [0.0] + [vals[min(len(vals) - 1, int(len(vals) * c))] for c in CUTS] + [float("inf")]
    regs = []
    for i in range(len(bounds) - 1):
        seg = [v for v in vals if bounds[i] <= v < bounds[i + 1]]
        if not seg:
            continue
        regs.append({"name": f"L{i}", "lo": round(bounds[i], 2),
                     "hi": (None if bounds[i + 1] == float("inf") else round(bounds[i + 1], 2)),
                     "weight": round(len(seg) / len(vals), 4),
                     "mean": round(sum(seg) / len(seg), 3),
                     "n": len(seg), "brief": BRIEFS[i]})

    print(f"\n{'档':<4}{'密度区间/千字':>18}{'窗口占比':>10}{'档内均值':>10}")
    for r in regs:
        hi = "∞" if r["hi"] is None else f"{r['hi']}"
        rng = f"{r['lo']}–{hi}"
        print(f"{r['name']:<4}{rng:>18}{r['weight']:>9.1%}{r['mean']:>10.2f}")

    exp = sum(r["weight"] * r["mean"] for r in regs)
    print(f"\n加权期望均值 = {exp:.2f}（全语料 {sum(vals)/len(vals):.2f}）—— 由分位构造，必然相等")

    import random
    rnd = random.Random(20261130)
    names = [r["name"] for r in regs]
    w = [r["weight"] for r in regs]
    plan = {"n_per_scene": n_per_scene, "registers": regs, "scenes": {},
            "source": "分档与权重均由参照池 20 篇窗口的经验分位算出，未手抄",
            "note": "每份样本抽一个语域，样本内部保持连贯；随机的是场面性质，不是数字个数"}
    print()
    for sc in ("a", "b", "c"):
        picks = rnd.choices(names, weights=w, k=n_per_scene)
        plan["scenes"][sc] = picks
        cnt = {k: picks.count(k) for k in names}
        print(f"场景 {sc}: " + "  ".join(f"{k}×{v}" for k, v in cnt.items() if v))

    OUT.write_text(json.dumps(plan, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\n-> {OUT}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
