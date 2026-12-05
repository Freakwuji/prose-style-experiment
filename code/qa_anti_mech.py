"""顶针机制分解：区分「交界处碰撞」与「整体重复量」。

`plans/310` / `plans/312` 的 `noantiA` 让 `P0`（零顶针率）从 48.6% 升到 64.1%，
但有两种截然不同的解释：

  A. **目标命中**：总重复量不变，只是不再把重复摆在句界上（`seam`/`seam2` 想要而没做到的事）
  B. **整体减重复**：整篇重复变少，交界处自然也就少了（可能是副作用，会拉低 `O3c`）

本脚本对每篇算三个量：

  · `hits`   —— 相邻句对里，共享实字的**句对数**（任意位置）
  · `bound`  —— 其中「上一句末尾字 == 下一句开头字」的句对数（即 `C3` 的口径，粗版）
  · `share`  —— `bound / hits`（交界占比）：**A 情形 share 明显下降而 hits 不变；B 情形 hits 也降**

零调用，只读已有 md。

用法：
    python -X utf8 code/qa_anti_mech.py --tag a_p26_s3_null --tag a_p26_s3_na
"""

from __future__ import annotations

import argparse
import glob
import os
import statistics as st
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import cohesion  # noqa: E402
import qa_metrics as Q  # noqa: E402


def per_doc(text: str) -> dict:
    sents = [s for s in cohesion.split_sents(text) if cohesion.content(s)]
    hits = bound = 0
    for a, b in zip(sents, sents[1:]):
        ca = set(cohesion.content(a))
        cb = set(cohesion.content(b))
        if ca & cb:
            hits += 1
            if ca & set(b[:2]) or (a[-1:] and a[-1] in cb):
                bound += 1
    return {"hits": hits, "bound": bound, "share": (bound / hits if hits else float("nan")),
            "nsent": len(sents)}


def arm(tag: str, docs: int) -> dict | None:
    files = sorted(glob.glob(os.path.join(Q.BASE, tag, "s*c*.md")))[:docs]
    if not files:
        return None
    rows = []
    for f in files:
        try:
            rows.append(per_doc(open(f, encoding="utf-8").read()))
        except Exception:
            continue
    if not rows:
        return None
    m = Q.load(tag)
    return {
        "tag": tag, "n": len(rows),
        "hits": st.mean([r["hits"] for r in rows]),
        "bound": st.mean([r["bound"] for r in rows]),
        "share": st.mean([r["share"] for r in rows if r["share"] == r["share"]]),
        "nsent": st.mean([r["nsent"] for r in rows]),
        "P0": (100 * sum(1 for x in m if x["C3"] == 0) / len(m)) if m else float("nan"),
    }


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--tag", action="append", required=True)
    ap.add_argument("--docs", type=int, default=400)
    a = ap.parse_args()
    print("%-18s %5s %7s %7s %8s %8s %8s" % ("臂", "n", "句对数", "交界对数", "交界占比", "句数", "P0"))
    for t in a.tag:
        r = arm(t, a.docs)
        if not r:
            print("%-18s  (无文件)" % t)
            continue
        print("%-18s %5d %7.1f %7.1f %7.1f%% %8.1f %7.1f%%" % (
            r["tag"], r["n"], r["hits"], r["bound"], 100 * r["share"], r["nsent"], r["P0"]))
    print("\n读法：A 命中目标 = 交界占比降、句对数不变；B 整体减重复 = 句对数一起降。")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
