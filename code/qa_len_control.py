# -*- coding: utf-8 -*-
"""长度由句数还是句长控制？（`plans/359` 预注册的执行脚本，零调用）

判据（写死在 `plans/359` §二）：
  8 格 = (场景 1–4) × (含 dense / 不含 dense)，每臂 n≥60。
  share_sents = cov(log len, log 句数)/var(log len)；share_cps 同理。
  全部 8 格 share_sents > 0.7 ⇒ 「长度由句数控制」；任一格 <0.5 ⇒ 「存在例外」；否则「未能证明」。

用法：python -X utf8 code/qa_len_control.py [--min 60]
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


def mean(xs):
    return sum(xs) / len(xs)


def var(xs):
    m = mean(xs)
    return sum((x - m) ** 2 for x in xs) / (len(xs) - 1)


def cov(xs, ys):
    mx, my = mean(xs), mean(ys)
    return sum((x - mx) * (y - my) for x, y in zip(xs, ys)) / (len(xs) - 1)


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
    ap.add_argument("--min", type=int, default=60)
    a = ap.parse_args()

    base = ROOT / "results" / "pool_n19"
    cells: dict[tuple, list] = {}
    for d in sorted(base.glob("a_*")):
        if not d.is_dir() or re.search(r"v1|v2", d.name):
            continue
        meta = arm_meta(d)
        parts = [p for p in (meta.get("fill") or "").split(",") if p.strip()]
        files = [f for f in sorted(d.glob("s*c*.md")) if ".skel" not in f.name and ".meta" not in f.name]
        if len(files) < a.min:
            continue
        m = re.match(r"s(\d+)c", files[0].name) if files else None
        if not m:
            continue
        key = (int(m.group(1)), "dense" in parts)
        for f in files:
            t = f.read_text(encoding="utf-8-sig")
            ln = len(BS.hz(t))
            ns = len(K.split_sents(t))
            if ns < 2 or ln < 1:
                continue
            cells.setdefault(key, []).append((ln, ns, ln / ns))

    rows = []
    for key in sorted(cells):
        recs = cells[key]
        if len(recs) < 100:
            continue
        lns = [r[0] for r in recs]
        nss = [r[1] for r in recs]
        cps = [r[2] for r in recs]
        ll = [math.log(x) for x in lns]
        ls = [math.log(x) for x in nss]
        lc = [math.log(x) for x in cps]
        vl = var(ll)
        sh_s = cov(ll, ls) / vl
        sh_c = cov(ll, lc) / vl
        rows.append(dict(scene=key[0], dense="含dense" if key[1] else "去dense",
                         n=len(recs), cps=mean(cps), cps_sd=var(cps) ** 0.5,
                         ns=mean(nss), ns_sd=var(nss) ** 0.5,
                         r_s=pearson(lns, nss),
                         r_c=pearson(lns, cps),
                         sh_s=sh_s, sh_c=sh_c))

    print("%-4s %-8s %5s %8s %7s %8s %7s %8s %8s %8s"
          % ("场景", "配方", "篇数", "均句长", "句长SD", "均句数", "句数SD", "r(len,句数)", "r(len,句长)", "句数占比"))
    for r in rows:
        print("%-4d %-8s %5d %8.2f %7.2f %8.2f %7.2f %11.3f %11.3f %8.3f"
              % (r["scene"], r["dense"], r["n"], r["cps"], r["cps_sd"],
                 r["ns"], r["ns_sd"], r["r_s"], r["r_c"], r["sh_s"]))

    if not rows:
        print("样本不足。")
        return 0

    cps_vals = [r["cps"] for r in rows]
    print("\n平均句长的 8 格（实际 %d 格）极差：%.2f → %.2f 字（极差 %.2f 字）"
          % (len(rows), min(cps_vals), max(cps_vals), max(cps_vals) - min(cps_vals)))
    print("r(len, 句数) 范围：%.3f ~ %.3f" % (min(r["r_s"] for r in rows), max(r["r_s"] for r in rows)))
    print("r(len, 句长) 范围：%.3f ~ %.3f" % (min(r["r_c"] for r in rows), max(r["r_c"] for r in rows)))

    n_all = sum(1 for r in rows if r["sh_s"] > 0.7)
    n_low = [r for r in rows if r["sh_s"] < 0.5]
    print("\n主判据：share_sents 范围 %.3f ~ %.3f；>0.7 的格 %d/%d"
          % (min(r["sh_s"] for r in rows), max(r["sh_s"] for r in rows), n_all, len(rows)))
    if n_all == len(rows):
        verdict = "✅ **长度由句数控制**（全部格 share_sents>0.7）"
    elif n_low:
        verdict = "❌ **存在例外**：" + "、".join("场景%d%s(%.2f)" % (r["scene"], r["dense"], r["sh_s"]) for r in n_low)
    else:
        verdict = "未能证明（不满足全>0.7，也无<0.5 的例外）"
    print("判决：%s" % verdict)
    print("\n预期对照（`plans/359` §三：share_sents 0.75–0.9 且 8 格一致、句长极差<3 字）：%s"
          % ("✅ 预期成立" if n_all == len(rows) and (max(cps_vals) - min(cps_vals)) < 3 else "❌ **预期被推翻**，须写进结果"))
    print("\n注意：share 是协方差分解，两项之和为 1 但**不可读作贡献百分比**，"
          "只能说'哪一项与长度同向变动更强'（`plans/359` §四）。")
    return 0


def pearson(xs, ys):
    mx, my = mean(xs), mean(ys)
    sx = sum((x - mx) ** 2 for x in xs) ** 0.5
    sy = sum((y - my) ** 2 for y in ys) ** 0.5
    if sx == 0 or sy == 0:
        return 0.0
    return sum((x - mx) * (y - my) for x, y in zip(xs, ys)) / (sx * sy)


if __name__ == "__main__":
    raise SystemExit(main())

