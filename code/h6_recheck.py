# -*- coding: utf-8 -*-
"""h6 的 28 条人评，用「更正后的口径」重判一遍。

## 为什么
h6 是唯一一次既有人评、又有仪器读数的对决（7 人 / 28 条判断）：
- 配对一/二：R101 vs 人类 → 人判 **2:12（人类胜，p=0.013）**；
- 配对三/四：R101 vs N4 → 人判 6:8（无差异）；
- 而当时仪器（L 带、13 轴）说 R101 **13/13 全在带**，判者线说 R101 **16/16 胜**。

`plans/64` 查明当时用错了带（该用 H 带），`plans/71–72` 又把读数换成「真人节选百分位」。
问题：**换成更正后的口径，仪器这次同意人评了吗？**

## 做法
读 `results/eval_specs/h6.json` 的四组文本，按 H 带算：
- 13 轴在带根数、14 轴（+严格顶针 ≤3.0）在带根数；
- 折算成「真人节选百分位」（基线来自 `results/conditional_band.json` 的 200 个真人节选）；
- 每组比较甲/乙，给出仪器的偏好，再与 28 条人评的多数结果并排。

用法：python -X utf8 code/h6_recheck.py
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import gate_axes as G                        # noqa: E402
from probe_anad_strict import rate_strict    # noqa: E402

SPEC = ROOT / "results" / "eval_specs" / "h6.json"
KEYS = ROOT / "results" / "eval_keys" / "h6.json"
BASELINE = ROOT / "results" / "conditional_band.json"
GATE = json.loads((ROOT / "results" / "gate.json").read_text(encoding="utf-8"))
H = GATE["bands"]["H"]["stats"]
CJK = G.CJK

# h6 的 28 条人评（plans/60 §1）：每对「选甲/选乙/未选」的合计
HUMAN = {"p1": {"R101": 1, "人类": 5}, "p2": {"R101": 1, "人类": 5},
         "p3": {"R101": 3, "N4": 3}, "p4": {"R101": 3, "N4": 3}}


def measure(text: str, base: list[int]) -> dict:
    ax = G.axes(text) or {}
    out13 = [k for k in G.ALL_AXES if k in ax and not (H[k]["p10"] <= ax[k] <= H[k]["p90"])]
    n13 = len(G.ALL_AXES) - len(out13)
    st = rate_strict(text)
    n14 = n13 + (1 if st <= 3.0 else 0)
    # 百分位：用 200 个真人节选的 13 轴在带分布
    pct = 100.0 * sum(1 for x in base if x < n13) / len(base)
    return {"n_cjk": len(CJK.findall(text)), "in13": n13, "in14": n14,
            "out13": out13, "strict": round(st, 2), "pct": round(pct, 1)}


def side_text(side: dict) -> str:
    """h6 的 spec 用 file，h7 用 text——两种都支持。"""
    if "text" in side:
        return side["text"]
    f = ROOT / side["file"]
    return f.read_text(encoding="utf-8", errors="replace")


def main() -> int:
    spec = json.loads(SPEC.read_text(encoding="utf-8"))
    keys = json.loads(KEYS.read_text(encoding="utf-8"))
    base = sorted(r["free"] for r in json.loads(BASELINE.read_text(encoding="utf-8"))["human"])

    print("h6 四组，按 H 带（像不像人）重判，并与 28 条人评并排\n")
    print("%-3s %-6s %6s %7s %6s %6s %6s" % ("组", "臂", "汉字", "严顶针", "13轴", "14轴", "真人%"))
    rows = {}
    for p in spec["pairs"]:
        pid = p["id"]
        rows[pid] = {}
        for s in ("a", "b"):
            arm = keys[pid][s]
            m = measure(side_text(p[s]), base)
            rows[pid][s] = dict(m, arm=arm)
            print("%-3s %-6s %6d %7.2f %5d/13 %5d/14 %5.1f%%" % (
                pid, arm, m["n_cjk"], m["strict"], m["in13"], m["in14"], m["pct"]))

    print("\n仪器偏好 vs 人评多数：")
    print("%-3s %-28s %-22s %s" % ("组", "仪器（14 轴，高者更像人）", "人评 28 条", "一致?"))
    agree = 0
    for pid in keys:
        A, B = rows[pid]["a"], rows[pid]["b"]
        pick = A["arm"] if A["in14"] > B["in14"] else (B["arm"] if B["in14"] > A["in14"] else "平")
        hum = HUMAN[pid]
        hwin = max(hum, key=hum.get)
        hstr = " ".join("%s:%d" % (k, v) for k, v in hum.items())
        tie = len(set(hum.values())) == 1
        if pick == "平" or tie:
            ok = "两边都无差异"
        else:
            ok = "✅" if pick == hwin else "❌"
            agree += 1 if ok == "✅" else 0
        print("%-3s %-28s %-22s %s" % (pid, pick, hstr, ok))

    print("\n汇总：")
    print("  配对一/二（R101 vs 人类）：人判 2:12 人类胜（p=0.013）")
    print("  仪器（14 轴）：p1 选 %s，p2 选 %s" % (
        rows["p1"]["a"]["arm"] if rows["p1"]["a"]["in14"] > rows["p1"]["b"]["in14"] else rows["p1"]["b"]["arm"],
        rows["p2"]["a"]["arm"] if rows["p2"]["a"]["in14"] > rows["p2"]["b"]["in14"] else rows["p2"]["b"]["arm"]))
    print("  配对三/四（R101 vs N4）：人判 6:8 无差异；仪器 p3 选 %s、p4 选 %s" % (
        rows["p3"]["a"]["arm"] if rows["p3"]["a"]["in14"] > rows["p3"]["b"]["in14"] else rows["p3"]["b"]["arm"],
        rows["p4"]["a"]["arm"] if rows["p4"]["a"]["in14"] > rows["p4"]["b"]["in14"] else rows["p4"]["b"]["arm"]))

    out = {"band": "H", "rows": rows, "human": HUMAN}
    (ROOT / "results" / "h6_recheck.json").write_text(
        json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print("\n→ results/h6_recheck.json")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
