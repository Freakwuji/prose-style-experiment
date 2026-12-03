# -*- coding: utf-8 -*-
"""当前判据下的统一判决台账：把所有还用得着的样本一次算清，避免口径混用。

背景：本轮先后用过 L 带/H 带、13 轴/14 轴、严格/词级顶针、3.0/3.5 阈值，
散在各份 plans 里的数字口径不一。这里只用**最终候选判据**重算一遍：

- 带：H 带（像不像人），13 根基础轴 P10–P90；
- 第 14 根轴：词级顶针 v3.15-f，阈值 3.5；
- 读数：在带根数 /14、词级顶针值、以及「真人节选百分位」（200 个真人节选基线）；
- 判决：14/14 且顶针 ≤3.5 → 通过；13/14 或 2.5–3.5 顶针 → 警告；其余 → 拒。

覆盖：h6 四组 ×2 侧、h7 四组 ×2 侧、R101/R102/R103 代表样本、真人锚点 s3/s4。

用法：python -X utf8 code/verdict_table.py [--json results/verdict_table.json]
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import gate_axes as G              # noqa: E402
from probe_anad_vf import rate_vf  # noqa: E402

CJK = G.CJK
GATE = json.loads((ROOT / "results" / "gate.json").read_text(encoding="utf-8"))
H = GATE["bands"]["H"]["stats"]
BASE = sorted(r["free"] for r in json.loads(
    (ROOT / "results" / "conditional_band.json").read_text(encoding="utf-8"))["human"])
ANAD_THR = 3.5
WARN_THR = 2.5
HARD_THR = 8.0      # plans/80-81：800 个真人窗口无一例超过 5.35‰，8‰ 为硬失败线


def side_text(side: dict) -> str:
    if "text" in side:
        return side["text"]
    return (ROOT / side["file"]).read_text(encoding="utf-8", errors="replace")


def judge(text: str) -> dict:
    ax = G.axes(text) or {}
    out = [k for k in G.ALL_AXES if k in ax and not (H[k]["p10"] <= ax[k] <= H[k]["p90"])]
    n13 = len(G.ALL_AXES) - len(out)
    anad = round(rate_vf(text), 2)
    n14 = n13 + (1 if anad <= ANAD_THR else 0)
    pct = round(100.0 * sum(1 for x in BASE if x < n13) / len(BASE), 1)
    # 四档（plans/81）：8‰ 硬失败线在真人池 0/480 误伤，故单列「拒」
    if anad > HARD_THR:
        v = "拒"
    elif n14 == 14 and anad <= ANAD_THR:
        v = "通过"
    elif anad > ANAD_THR:
        v = "警告强"
    elif n14 >= 13 or anad <= WARN_THR:
        v = "警告弱"
    else:
        v = "拒"
    return {"n_cjk": len(CJK.findall(text)), "in14": n14, "anad": anad, "pct": pct,
            "out": out[:3], "verdict": v}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--json", default="results/verdict_table.json")
    a = ap.parse_args()

    rows = []
    for tag in ("h6", "h7"):
        spec = json.loads((ROOT / "results" / "eval_specs" / f"{tag}.json").read_text(encoding="utf-8"))
        keys = json.loads((ROOT / "results" / "eval_keys" / f"{tag}.json").read_text(encoding="utf-8"))
        for p in spec["pairs"]:
            for s in ("a", "b"):
                r = judge(side_text(p[s]))
                rows.append(dict(r, src=f"{tag}-{p['id']}{s}", arm=keys[p["id"]][s]))

    for nm, rel in (("R101-s1", "results/samples_r97/s1n12.md"),
                    ("R102-s1", "results/samples_r102/s1n13.md"),
                    ("R102-s2", "results/samples_r102/s2n13.md"),
                    ("R103-s1b", "results/samples_r103/s1n14b.md"),
                    ("R103-s2", "results/samples_r103/s2n14.md"),
                    ("真人-s3", "evals/blind/r6/src/s3.txt"),
                    ("真人-s4", "evals/blind/r6/src/s4.txt")):
        f = ROOT / rel
        if f.exists():
            rows.append(dict(judge(f.read_text(encoding="utf-8", errors="replace")), src=nm, arm=nm))

    print("%-10s %-8s %6s %6s %6s %7s %-4s %s" % ("来源", "臂", "汉字", "在带", "顶针", "百分位", "判决", "出带轴"))
    for r in rows:
        print("%-10s %-8s %6d %4d/14 %6.2f %6.1f%% %-4s %s" % (
            r["src"], r["arm"], r["n_cjk"], r["in14"], r["anad"], r["pct"], r["verdict"],
            "、".join(r["out"]) or "—"))

    cnt = {}
    for r in rows:
        cnt[r["verdict"]] = cnt.get(r["verdict"], 0) + 1
    print("\n判决分布：%s" % "、".join("%s %d" % (k, v) for k, v in sorted(cnt.items())))
    human = [r for r in rows if r["arm"].startswith("人类") or r["arm"] == "真人-s3" or r["arm"] == "真人-s4"]
    if human:
        def fam(v: str) -> str:
            return "警告" if v.startswith("警告") else v
        hc = {}
        for r in human:
            hc[fam(r["verdict"])] = hc.get(fam(r["verdict"]), 0) + 1
        print("真人侧：%d 份，%s" % (len(human), "、".join("%s %d" % (k, v) for k, v in sorted(hc.items()))))
    print("注意：本表用 1000 汉字标定的 H 带判约 670 字物料（见 plans/87）。"
          "「通过/拒」是绝对档位，对长度错配敏感；")
    print("      配对方向（谁更像人）对长度错配不敏感（h6 两带均 3/4）。"
          "报结论时优先报相对方向。")

    (ROOT / a.json).write_text(json.dumps({"rows": rows, "criteria": {
        "band": "H", "axes": 14, "anad": "v3.15-f@3.5", "percentile_base": len(BASE)}},
        ensure_ascii=False, indent=1), encoding="utf-8")
    print("\n→ %s" % a.json)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
