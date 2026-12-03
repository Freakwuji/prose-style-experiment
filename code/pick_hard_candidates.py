# -*- coding: utf-8 -*-
"""T18 的离线部分：从 wave3 的 200 份机器稿里挑出「最像人」的 TOP20（难例候选）。

为什么要它：P2 的一致率不可识别（`plans/106`）——人评在现在这批稿子上 20/20 全选人类，
判据零方差。要让代理可验、让装置排序可外推，必须先有人评**会分裂**的稿子。
最直接的办法：用代理把「最像人」的机器稿挑出来，与**场景对应的人侧原文**配成新的两两题。

选择口径（写死，避免事后挑好看）：
  ① H 带内轴数（gate.json bands.H 的 p10–p90，13 轴）：越多越像人 → 正向；
  ② D6 六轴缺陷总量、C2 对话怪、C3 无主句、C6 动词结尾：越少越像人 → 反向；
  ③ S1 承接词密度（cohesion.py）：越多越像人 → 正向。
  每个量先转成池内百分位，再按方向取平均 = `human_likeness`（0–1）。
  配额：**每场景 4 份**（5 场景 ×4 = 20），避免「像人的稿子全在同一个场景」。

输出：
  results/hard_pool_candidates.json —— TOP20 明细 + 人侧配对建议 + 池内中位对照
只读 200 份正文，不改题包、不碰页面（页面与部署归 T18 本体）。

用法：
  python -X utf8 code/pick_hard_candidates.py            # 打印
  python -X utf8 code/pick_hard_candidates.py --json      # 落盘
"""
from __future__ import annotations

import argparse
import json
import random
import re
import statistics as st
import sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import cue_detect as C                # noqa: E402
import defect_axes as D               # noqa: E402
import gate_axes as G                 # noqa: E402
from cohesion import rates as coh     # noqa: E402

PER_SCENE = 4
SEED = 20261203


def pct(vals: list[float], v: float) -> float:
    """v 在 vals 中的百分位（0–1，平票取中）。"""
    if not vals:
        return 0.5
    lo = sum(1 for x in vals if x < v)
    eq = sum(1 for x in vals if x == v)
    return (lo + eq / 2) / len(vals)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--glob", default="", help="改成扫一个目录/通配（如 results/pool_c18a/*.md）")
    ap.add_argument("--top", type=int, default=0, help="glob 模式下取前 N 份（默认全部）")
    a = ap.parse_args()

    idx = json.loads((ROOT / "results" / "pool_index_v3.json").read_text(encoding="utf-8"))["index"]
    gate = json.loads((ROOT / "results" / "gate.json").read_text(encoding="utf-8"))
    hstats = gate["bands"]["H"]["stats"]

    # 人侧原文（按场景），用于给每个候选配一个场景对应的真人对照片段
    humans = defaultdict(list)
    for f in sorted(ROOT.glob("results/eval_specs_v3/pool3_v*.json")):
        spec = json.loads(f.read_text(encoding="utf-8-sig"))
        for pr in spec.get("pairs", []):
            if str(pr.get("id", "")).startswith("h"):
                continue
            a_, b_ = pr.get("a") or {}, pr.get("b") or {}
            ha, hb = a_.get("arm") == "人类", b_.get("arm") == "人类"
            if ha == hb:
                continue
            meta = idx.get(pr["id"], {})
            humans[meta.get("scene", "?")].append(
                {"item": pr["id"], "text": (b_ if hb else a_).get("text", "")})

    rows = []
    if a.glob:
        # 直接扫目录（方案C 的 c18a/c18b 试点稿没有 pool_index，场景未知）
        for f in sorted(ROOT.glob(a.glob)):
            t = f.read_text(encoding="utf-8", errors="replace")
            rows.append({"item": f.stem, "scene": "?", "device": f.parent.name, "file": str(f.relative_to(ROOT)),
                         "AX": t})
        idx = {}
    for it, meta in (idx.items() if not a.glob else []):
        rel = meta.get("file") or ""
        if not rel or meta.get("instrument"):
            continue
        f = ROOT / rel
        if not f.exists():
            continue
        t = f.read_text(encoding="utf-8", errors="replace")
        rows.append({"item": it, "scene": meta.get("scene", "?"), "device": meta.get("device", "?"),
                     "file": rel, "AX": t})

    for r in rows:
        t = r.pop("AX")
        ax = G.axes(t) or {}
        inband = sum(1 for k, v in ax.items()
                     if k in hstats and isinstance(v, (int, float))
                     and hstats[k]["p10"] <= v <= hstats[k]["p90"])
        d = D.rates(t) or {}
        cues = C.score(t) or {}
        r.update({
            "inband": inband, "inband_n": len([k for k in ax if k in hstats]),
            "D6": sum(float(d.get(k, 0) or 0) for k in ("A", "Bs", "Bc", "C", "Ds", "Dc")),
            "C2": float((cues.get("C2") or {}).get("rate", 0) or 0),
            "C3": float((cues.get("C3") or {}).get("rate", 0) or 0),
            "C6": float((cues.get("C6") or {}).get("rate", 0) or 0),
            "S1": float(coh(t).get("S1", 0.0)),
        })

    print("== 池内分布（wave3 机器稿 %d 份）" % len(rows))
    for k in ("inband", "D6", "C2", "C3", "C6", "S1"):
        v = [r[k] for r in rows]
        print("   %-7s 中位 %8.2f  四分位 %7.2f–%7.2f  min/max %7.2f/%7.2f"
              % (k, st.median(v), sorted(v)[len(v) // 4], sorted(v)[3 * len(v) // 4], min(v), max(v)))

    vals = {k: [r[k] for r in rows] for k in ("inband", "D6", "C2", "C3", "C6", "S1")}
    for r in rows:
        r["human_likeness"] = st.mean([
            pct(vals["inband"], r["inband"]),          # 正向
            1 - pct(vals["D6"], r["D6"]),              # 反向
            1 - pct(vals["C2"], r["C2"]),
            1 - pct(vals["C3"], r["C3"]),
            1 - pct(vals["C6"], r["C6"]),
            pct(vals["S1"], r["S1"]),                  # 正向
        ])

    rng = random.Random(SEED)
    if a.glob:
        picked = sorted(rows, key=lambda r: -r["human_likeness"])[: (a.top or len(rows))]
        for r in picked:
            r["human_partner_item"] = None
    else:
        by_scene = defaultdict(list)
        for r in rows:
            by_scene[r["scene"]].append(r)
        picked = []
        for sc, rs in sorted(by_scene.items()):
            hs = humans.get(sc) or []
            rng.shuffle(hs)
            top = sorted(rs, key=lambda r: -r["human_likeness"])[:PER_SCENE]
            for i, r in enumerate(top):
                partner = hs[i % len(hs)] if hs else None
                picked.append(dict(r, human_partner_item=(partner or {}).get("item")))

    print("\n== TOP%d（每场景 %d 份，按 human_likeness）" % (len(picked), PER_SCENE))
    print("%-8s %-6s %-4s %7s %6s %7s %6s %6s %6s %6s %s"
          % ("item", "场景", "装置", "likeness", "带内", "D6", "C2", "C3", "C6", "S1", "人侧配对"))
    for r in picked:
        print("%-8s %-6s %-4s %8.3f %5d/%d %7.2f %6.1f %6.1f %6.2f %6.1f %s"
              % (r["item"], r["scene"][:5], r["device"], r["human_likeness"], r["inband"],
                 r["inband_n"], r["D6"], r["C2"], r["C3"], r["C6"], r["S1"],
                 r["human_partner_item"] or "—"))

    all_l = [r["human_likeness"] for r in rows]
    pick_l = [r["human_likeness"] for r in picked]
    print("\n== 对照：TOP20 的 likeness 中位 %.3f vs 全池 %.3f（差 %.1f 个百分位）"
          % (st.median(pick_l), st.median(all_l), 100 * (st.median(pick_l) - st.median(all_l))))
    print("   装置构成：" + "  ".join("%s %d" % (d, sum(1 for r in picked if r["device"] == d))
                                 for d in sorted({r["device"] for r in picked})))
    print("   说明：这是**候选清单**，不是结论；T18 用它造页面，收票后看人评在这些组上是否分裂。")

    if a.json:
        name = "hard_pool_candidates_c18.json" if a.glob else "hard_pool_candidates.json"
        p = ROOT / "results" / name
        p.write_text(json.dumps({
            "method": "inband(H带p10-p90) + D6/C2/C3/C6 反向 + S1 正向；每场景 4 份",
            "seed": SEED, "per_scene": PER_SCENE, "pool_n": len(rows),
            "pool_median": {k: st.median(v) for k, v in vals.items()},
            "picked": picked,
            "note": "候选清单，供 T18 造难例集页面；不参与判决",
        }, ensure_ascii=False, indent=1), encoding="utf-8")
        print("\n→ results/%s" % name)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
