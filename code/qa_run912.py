# -*- coding: utf-8 -*-
"""`plans/914`：**交付包一键入口**（修复盘缺陷 P2）。

一条命令把「题面 → 成品 → 全量读数 → 门控报告」串起来，并强制两件事：
  1) 预注册必须先有 FROZEN 块（`code/qa_frozen.py` 校验），跑完把 ACK 写进报告；
  2) 读数里**套话改善必须与「差异字符占比」成对报**（`A555`）。

用法（离线验证 / 不花调用）：
    python -X utf8 code/qa_run912.py --score-only --from-tag a_mat2_p3 --n 20 --tag a_run912_selftest
真正起批（花调用）：
    python -X utf8 code/qa_run912.py --prereg plans/9xx-预注册-xxx.md --premise 3 --n 20 \
        --tag a_run912_p3 --target 1200 --workers 2
"""
import argparse
import json
import os
import re
import statistics as st
import subprocess
import sys

ROOT = os.getcwd()
sys.path.insert(0, os.path.join(ROOT, "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import qa_adaptive as AD          # noqa: E402
import band_twoside as BS         # noqa: E402
import qa_v5_lexical as LEX       # noqa: E402
from qa_banscrub import scrub, DEL  # noqa: E402

POOL = os.path.join(ROOT, "results", "pool_n19")
WIN = (764, 809)
HUMAN = dict(cliche=3.0113, qe=0.1485, head_share=0.3345, ttr=0.4375, cjk=791.62)


def gates(t):
    n = len(re.sub(r"[^\u4e00-\u9fff]", "", t))
    f = BS.feat(t)
    return dict(cjk=n, c3=f["C3"], o3c=f["O3c"],
                win=WIN[0] <= n <= WIN[1] and f["C3"] == 0 and 39.13 <= f["O3c"] <= 78.26)


def wilson(k, n, z=1.96):
    if n == 0:
        return 0.0, 0.0
    p = k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * ((p * (1 - p) / n + z * z / (4 * n * n)) ** 0.5) / d
    return max(0.0, c - h), min(1.0, c + h)


def score(tag, n):
    d = os.path.join(POOL, tag)
    rows = []
    for k in range(1, n + 1):
        f = os.path.join(d, "m%02d.md" % k)
        f2 = os.path.join(d, "m%02d_r2.md" % k)
        src = f2 if (os.path.exists(f2) and os.path.getsize(f2) > 100) else f
        if not os.path.exists(src):
            continue
        raw = open(src, encoding="utf-8-sig").read().strip()
        if not raw:
            continue
        v7 = AD.pipe(raw)
        v8, kd = scrub(v7)
        g7, g8 = gates(v7), gates(v8)
        use, g = (v7, g7) if (g7["win"] and not g8["win"]) else (v8, g8)
        c7 = LEX.feats(v7)["cliche"]
        c8 = LEX.feats(use)["cliche"]
        import difflib
        sm = difflib.SequenceMatcher(None, v7, use)
        diff = sum(max(i2 - i1, j2 - j1) for tg, i1, i2, j1, j2 in sm.get_opcodes()
                   if tg != "equal")
        rows.append(dict(k=k, revert=(g7["win"] and not g8["win"]), del_=kd,
                         c7=c7, c8=c8, diff=diff, cjk=g["cjk"], win=g["win"],
                         c3=g["c3"], o3c=g["o3c"]))
    if not rows:
        return None
    m = lambda key: st.mean(r[key] for r in rows)
    sw = sum(1 for r in rows if r["win"])
    lo, hi = wilson(sw, len(rows))
    return dict(tag=tag, n=len(rows), cliche_v7=round(m("c7"), 4), cliche_v8=round(m("c8"), 4),
                human_ratio=round(m("c8") / HUMAN["cliche"], 3),
                sw=round(100 * sw / len(rows), 1), sw_ci=[round(100 * lo, 1), round(100 * hi, 1)],
                c3_zero=round(100 * sum(1 for r in rows if r["c3"] == 0) / len(rows), 1),
                o3_band=round(100 * sum(1 for r in rows if 39.13 <= r["o3c"] <= 78.26) / len(rows), 1),
                cjk=round(m("cjk"), 1), del_per_piece=round(m("del_"), 2),
                revert=sum(1 for r in rows if r["revert"]),
                diff_chars=round(m("diff"), 1),
                diff_pct=round(100 * sum(r["diff"] for r in rows) /
                               sum(r["cjk"] for r in rows), 2),
                rows=rows)


def run(cmd):
    print("→ %s" % " ".join(cmd[1:]))
    r = subprocess.run(cmd, cwd=ROOT)
    return r.returncode


ap = argparse.ArgumentParser()
ap.add_argument("--prereg", default="")
ap.add_argument("--premise", type=int, default=0)
ap.add_argument("--n", type=int, default=20)
ap.add_argument("--tag", required=True)
ap.add_argument("--target", type=int, default=1200)
ap.add_argument("--extra", default="")
ap.add_argument("--workers", type=int, default=2)
ap.add_argument("--cap", type=int, default=60)
ap.add_argument("--min-sw", type=float, default=80.0, help="∧ 低于此值则退出码 1")
ap.add_argument("--score-only", action="store_true", help="只评分（不起批、不花调用）")
ap.add_argument("--from-tag", default="", help="score-only 时从哪个既有 tag 取稿")
a = ap.parse_args()

ack = ""
if a.prereg:
    r = subprocess.run([sys.executable, "-X", "utf8", "code/qa_frozen.py", "--prereg", a.prereg,
                        "--emit-ack"], cwd=ROOT, capture_output=True, text=True,
                       encoding="utf-8", errors="replace")
    print(r.stdout.strip().split("\n")[-1] if r.stdout.strip() else "")
    if r.returncode != 0:
        print("✗ 预注册没有合规冻结块（retro 块不算）⇒ 拒绝起批（P1）")
        sys.exit(1)
    m = re.search(r"FROZEN-ACK:\s*([0-9a-f]+)", r.stdout)
    ack = m.group(1) if m else ""
    retro = "retro=true" in r.stdout.replace(" ", "").lower()
    if retro and not a.score_only:
        print("✗ 冻结块标了 retro=true（事后补记）⇒ 不算预注册，拒绝起批（P1）")
        sys.exit(1)

if not a.score_only:
    if not a.premise:
        print("✗ 起批需要 --premise 1|2|3")
        sys.exit(1)
    AD.CAP[0] = a.cap
    rc = run([sys.executable, "-X", "utf8", "code/qa_matvar.py", "--premise", str(a.premise),
              "--n", str(a.n), "--tag", a.tag, "--target", str(a.target),
              "--extra", a.extra, "--workers", str(a.workers)])
    if rc != 0:
        print("（生成阶段非 0 退出：%d，继续尝试扩写与评分）" % rc)
    run([sys.executable, "-X", "utf8", "code/qa_matvar_widen.py", "--tag", a.tag,
         "--n", str(a.n), "--cap", str(a.cap), "--workers", str(a.workers)])

src_tag = a.from_tag or a.tag
res = score(src_tag, a.n)
if not res:
    print("✗ 没有可评分的稿件（%s）" % src_tag)
    sys.exit(1)
res["ack"] = ack
out = os.path.join(ROOT, "results", "qa_run912_%s.json" % a.tag)
json.dump(res, open(out, "w", encoding="utf-8"), ensure_ascii=False, indent=1)

print()
print("=" * 66)
print("门控报告 · %s（n=%d%s）" % (res["tag"], res["n"],
                                "，ACK " + ack if ack else "，无预注册"))
print("=" * 66)
print("套话       %.4f → %.4f（人类 %.2f×）| 删词 %.2f 词/篇、回退 %d 篇" %
      (res["cliche_v7"], res["cliche_v8"], res["human_ratio"],
       res["del_per_piece"], res["revert"]))
print("★文本差异 %.1f 字符/篇（%.2f%% 篇幅）—— 与套话改善成对阅读" %
      (res["diff_chars"], res["diff_pct"]))
print("∧          %.1f%%（Wilson 95%% CI %.1f–%.1f）| C3=0 %.1f%% | O3c 带 %.1f%%" %
      (res["sw"], res["sw_ci"][0], res["sw_ci"][1], res["c3_zero"], res["o3_band"]))
print("汉字       μ %.1f" % res["cjk"])
print("读数       results/qa_run912_%s.json" % a.tag)
sys.exit(0 if res["sw"] >= a.min_sw else 1)
