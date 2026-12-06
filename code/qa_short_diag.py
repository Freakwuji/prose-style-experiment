# -*- coding: utf-8 -*-
"""场景 4 的 `dense` 短稿：是"句少"还是"句短"？（`plans/358` 预注册的执行脚本，零调用）

判据（写死在 `plans/358` §二，跑完不得改）：
  短稿组 = len<600；带内组 = 600≤len≤900；len>900 排除。
  对 n_sents 与 chars_per_sent 各算 Δ = mean(短) − mean(带内)、MDE = 2.8·√(v/n+v/n)、z = |Δ|/MDE。
  z(句数) > z(句长) ⇒ 主因句少；否则主因句短；两者 z<1 ⇒ 未能证明。

用法：python -X utf8 code/qa_short_diag.py [--scene 4] [--dense]
"""
from __future__ import annotations

import argparse
import json
import math
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import band_twoside as BS  # noqa: E402
import cohesion as K       # noqa: E402


def mean_sd(xs):
    n = len(xs)
    mu = sum(xs) / n
    var = sum((x - mu) ** 2 for x in xs) / (n - 1) if n > 1 else 0.0
    return mu, var, n


def arm_meta(d: Path) -> dict:
    p = next(iter(d.glob("*.meta.json")), None)
    if not p:
        return {}
    try:
        return json.loads(p.read_text(encoding="utf-8-sig"))
    except Exception:
        return {}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--scene", type=int, default=4)
    ap.add_argument("--dense", action="store_true", help="只取 fill 含 dense 的臂")
    ap.add_argument("--nodense", action="store_true", help="只取 fill 不含 dense 的臂")
    ap.add_argument("--min", type=int, default=60)
    a = ap.parse_args()

    base = ROOT / "results" / "pool_n19"
    short, band = [], []
    used = []
    for d in sorted(base.glob("a_*")):
        if not d.is_dir() or re.search(r"v1|v2", d.name):
            continue
        meta = arm_meta(d)
        parts = [p for p in (meta.get("fill") or "").split(",") if p.strip()]
        if a.dense and "dense" not in parts:
            continue
        if a.nodense and "dense" in parts:
            continue
        files = [f for f in sorted(d.glob("s*c*.md")) if ".skel" not in f.name and ".meta" not in f.name]
        m = re.match(r"s(\d+)c", files[0].name) if files else None
        scene = int(m.group(1)) if m else None
        if scene != a.scene or len(files) < a.min:
            continue
        used.append((d.name, len(files)))
        for f in files:
            t = f.read_text(encoding="utf-8-sig")
            feat = BS.feat(t)
            ln = len(BS.hz(t))
            ns = len(K.split_sents(t))
            if ns < 1:
                continue
            rec = dict(len=ln, n_sents=ns, cps=ln / ns,
                       n_paras=len([x for x in t.splitlines() if x.strip()]),
                       S1=feat["S1"], O3c=feat["O3c"], C3=feat["C3"])
            if ln < 600:
                short.append(rec)
            elif ln <= 900:
                band.append(rec)

    print("场景 %d，%s（%d 条臂 n≥%d）" % (a.scene,
          "仅含 dense" if a.dense else ("仅不含 dense" if a.nodense else "全部"),
          len(used), a.min))
    print("短稿组 len<600：%d 篇　带内组 600–900：%d 篇　（>900 已排除）\n"
          % (len(short), len(band)))
    if len(short) < 30 or len(band) < 30:
        print("样本不足，不做判定。")
        return 0

    print("%-18s %9s %9s %9s %9s %9s %8s"
          % ("量", "短稿均值", "带内均值", "Δ", "MDE", "z=|Δ|/MDE", "v(短/带内)"))
    res = {}
    for k in ("n_sents", "cps", "n_paras", "S1", "O3c", "C3"):
        m1, v1, n1 = mean_sd([r[k] for r in short])
        m2, v2, n2 = mean_sd([r[k] for r in band])
        d = m1 - m2
        mde = 2.8 * math.sqrt(v1 / n1 + v2 / n2)
        z = abs(d) / mde if mde > 0 else float("inf")
        res[k] = dict(m1=m1, m2=m2, d=d, mde=mde, z=z, v1=v1, v2=v2)
        print("%-18s %9.2f %9.2f %9.2f %9.2f %9.2f  %6.1f/%6.1f"
              % (k, m1, m2, d, mde, z, v1, v2))

    zs, zc = res["n_sents"]["z"], res["cps"]["z"]
    print("\n主判据：z(句数)=%.2f　z(句长)=%.2f" % (zs, zc))
    if zs < 1 and zc < 1:
        verdict = "未能证明任一为主因（两者 z 都 < 1）"
    elif zs > zc:
        verdict = "主因是**句少**（模型提前收尾）"
    else:
        verdict = "主因是**句短**（句子被压短）"
    print("判决：%s" % verdict)
    print("\n预期对照（`plans/358` §三 预注册的预期是 z(句数) 更大）：%s"
          % ("✅ 预期成立" if zs > zc else "❌ **预期被推翻**，须写进结果"))
    print("注意：短/带内是按结果 len 分的**非随机分组**，本诊断只回答"
          "「短稿长什么样」，不回答「是什么导致变短」（`plans/358` §四）。")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
