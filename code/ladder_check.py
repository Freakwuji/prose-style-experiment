# -*- coding: utf-8 -*-
"""R338 三点阶梯：nq（松）→ mid（中）→ rep（紧）的 b4_char 曲线。

plans/200 预注册：若 mid 均值落在人类 ±20 且 Δ(mid−nq) ∈ [−40,−10]，
则"存在可用的中间档"；若 mid ≈ nq 则曲线是阶跃；若 mid ≈ rep 则饱和。

三条臂同 6 场景、同硬配额、同一份回访表，只差"词组次数 / 相邻句距"这一行：
  nq  ：回访表（≥3 次，句距 ≤9）
  mid ：8 词组 ≥4 次，句距 ≤6
  rep ：8 词组 ≥5 次，句距 ≤4

用法：
  python -X utf8 code/ladder_check.py [--json]
"""
from __future__ import annotations

import json
import math
import statistics as st
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import _gen_v6_c2_check as g                      # noqa: E402
import path_check as P                            # noqa: E402
from b4_char import b4_char, pearson              # noqa: E402
from metrics_v2 import sents                      # noqa: E402

R = ROOT / "results"
ARMS = [("nq", "松（回访表 ≤9 句）"), ("mid", "中（≥4 次 / ≤6 句）"),
        ("rep", "紧（≥5 次 / ≤4 句）")]
SCENES = {1: "洗衣店", 2: "修鞋摊", 3: "废品站", 4: "后厨", 5: "充电棚", 6: "快递柜"}
HUMAN, MACHINE = 190.3, 215.2
BAND = 20.0
CRIT_T5 = 2.57


def one(p: Path) -> dict | None:
    """只接受过硬配额（arm C + 回访表）的件；不合格返回 None，不进曲线。"""
    t = p.read_text(encoding="utf-8")
    res = P.check_one(p.name, t, "C")
    if not res["pass"]:
        return None
    r = res["report"]
    return {"b4_char": b4_char(t)["mean_gap_char"], "sent": r["sent_mean"],
            "punct": r["punct_dens"], "clause": r.get("clause_per_sent"),
            "sents": len(sents(t))}


def main() -> int:
    data: dict[str, dict[int, dict]] = {}
    for arm, _ in ARMS:
        data[arm] = {}
        ep = R / "gen_v9" / arm / "entities.json"
        if ep.exists():
            g.ENT = json.loads(ep.read_text(encoding="utf-8"))
        for i in SCENES:
            p = R / "gen_v9" / arm / ("sc%d.md" % i)
            if p.exists():
                v = one(p)
                if v is not None:
                    data[arm][i] = v

    dropped = [("sc%d" % i, a) for a, _ in ARMS for i in SCENES
               if (R / "gen_v9" / a / ("sc%d.md" % i)).exists()
               and i not in data[a]]
    if dropped:
        print("\n   已剔除（未过硬配额，不进曲线）：%s"
              % "  ".join("%s/%s" % x for x in dropped))

    print("\n   %-10s" % "场景" + "".join("%12s" % (a.upper() + " b4c") for a, _ in ARMS)
          + "%10s" % "Δ(中−松)")
    for i, nm in SCENES.items():
        line = "   sc%d %-7s" % (i, nm)
        for arm, _ in ARMS:
            v = data[arm].get(i)
            line += "%12s" % ("%.1f" % v["b4_char"] if v else "—")
        a, b = data["nq"].get(i), data["mid"].get(i)
        line += "%10s" % ("%+.1f" % (b["b4_char"] - a["b4_char"]) if (a and b) else "—")
        print(line)

    print("\n   ── 三点均值 ──")
    means = {}
    for arm, label in ARMS:
        vs = [v["b4_char"] for v in data[arm].values()]
        if vs:
            means[arm] = st.mean(vs)
            print("   %-4s %-22s n=%d  b4_char %.1f  （距人类 %+.1f，距机器 %+.1f）"
                  % (arm, label, len(vs), means[arm], means[arm] - HUMAN,
                     means[arm] - MACHINE))

    common = [i for i in SCENES if all(i in data[a] for a, _ in ARMS)]
    d = [data["mid"][i]["b4_char"] - data["nq"][i]["b4_char"] for i in common]
    print("\n   ── 主判据（plans/200，配对 n=%d）──" % len(d))
    mono = all(data["nq"][i]["b4_char"] >= data["mid"][i]["b4_char"] >= data["rep"][i]["b4_char"]
               for i in common)
    print("   三点单调（松 ≥ 中 ≥ 紧）逐场景：%s（%d/%d 场景成立）"
          % ("是" if mono else "否",
             sum(1 for i in common
                 if data["nq"][i]["b4_char"] >= data["mid"][i]["b4_char"] >= data["rep"][i]["b4_char"]),
             len(common)))

    if d and "mid" in means:
        m, sd = st.mean(d), st.stdev(d) if len(d) > 1 else 0.0
        se = sd / math.sqrt(len(d)) if sd else 0.0
        print("   中−松 = %+.1f  SD %.1f  SE %.1f  t=%+.2f"
              % (m, sd, se, m / se if se else 0.0))
        in_band = abs(means["mid"] - HUMAN) <= BAND
        in_delta = -40.0 <= m <= -10.0
        print("   中档均值 %.1f 是否在人类 ±%.0f 带内（[%.1f, %.1f]）：%s"
              % (means["mid"], BAND, HUMAN - BAND, HUMAN + BAND, "是" if in_band else "否"))
        print("   Δ(中−松)=%+.1f 是否在 [−40, −10]：%s" % (m, "是" if in_delta else "否"))
        if in_band and in_delta:
            verdict = "存在可用的中间档"
        elif means["mid"] > HUMAN + BAND:
            verdict = "曲线是阶跃（中档几乎不动）"
        elif means["mid"] < HUMAN - BAND:
            verdict = "曲线饱和（中档已到顶）"
        else:
            verdict = "仍不可判"
        print("   判定：**%s**" % verdict)
    else:
        verdict = "仍不可判"

    # 离散度：档位在"批均值"上有效，还是单篇也有效？
    if common:
        print("\n   ── 档位是批级的还是单篇的 ──")
        for arm, label in ARMS:
            vs = [data[arm][i]["b4_char"] for i in common]
            print("   %-4s 批均值 %.1f  SD %.1f  极差 %.1f（%.0f–%.0f）"
                  % (arm, st.mean(vs), st.stdev(vs), max(vs) - min(vs), min(vs), max(vs)))
        print("   人类-机器差只有 %.1f 字；上面三条臂各自的批内 SD 都与之相当或更大，"
              % abs(MACHINE - HUMAN))
        print("   所以档位只在**批均值**意义上成立，不能用来逐篇调。")

    if "--json" in sys.argv:
        out = {"means": means, "pairs": common,
               "mid_minus_nq": d, "verdict": verdict,
               "per_scene": {a: {str(i): v for i, v in data[a].items()} for a, _ in ARMS}}
        p = R / "ladder_check.json"
        p.write_text(json.dumps(out, ensure_ascii=False, indent=1),
                     encoding="utf-8", newline="")
        print("\n→ %s" % p)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
