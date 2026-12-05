# -*- coding: utf-8 -*-
"""qa_arm_runner —— 同窗交错多臂生成器（含强制"空转臂"，A 线基础设施）。

背景（`plans/268`/`plans/270` 实测）：
  · 轴类指标（O3c/ci）的**批次漂移小**（+0.20 / +0.99），跨窗比较勉强可用；
  · **率类指标（长度门/干净稿）的窗口漂移达 8～15pp**，与历史"率类效应"同量级 ⇒
    跨窗比较的率类结论**一律不可引用**（P7 的 +20pp 就是这么没的）。
⇒ 今后凡涉及**率**的实验，必须：
   1) 各臂**同窗交错**（分块轮转，不是一个臂跑完再跑下一个）；
   2) 同批必须跑一个**空转臂**（`null`，配方与对照完全相同）**当场量漂移**。

本脚本把这两件事固定下来，并强制经 `qa_gen_activity` 的活动路由守卫。

用法：
  python -X utf8 code/qa_arm_runner.py --n 120 --scenes 4 --rounds 4 \
      --arm null=base --arm long2=base,long2 --arm nobare=base,nobare
  · `--arm 名字=fill片段[,片段...]`，可给多个；`null` 这个名字**必须是 base（或与对照同配方）**；
  · 各臂按 round 递增 `n` 轮转（`n//rounds` 一批），`gen()` 跳过已存在文件，故可断点续跑；
  · 每个臂默认 `--head v1`，可用 `名字=fill@v2` 单独指定。

只写 `results/pool_n19/<tag>/`，不改任何别人的文件。
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import gen_pool_n19 as G          # noqa: E402
import qa_gen_activity as GUARD   # noqa: E402


def parse_arm(spec: str) -> tuple[str, str, str]:
    """`tag=fill[,fill...][@v1|@v2]` -> (tag, fill, head)"""
    if "=" not in spec:
        raise SystemExit("!! --arm 需要写成 tag=fill 形式：%r" % spec)
    tag, rest = spec.split("=", 1)
    head = "v1"
    if "@" in rest:
        rest, head = rest.rsplit("@", 1)
    tag, rest = tag.strip(), rest.strip()
    if not tag or not rest:
        raise SystemExit("!! --arm 解析失败：%r" % spec)
    if head not in ("v1", "v2"):
        raise SystemExit("!! head 只能是 v1/v2：%r" % head)
    return tag, rest, head


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--arm", action="append", required=True,
                    help="tag=fill[,fill...][@v2]，可重复；必须至少有一个空转臂（与对照同配方）")
    ap.add_argument("--n", type=int, default=120)
    ap.add_argument("--scenes", default="1")
    ap.add_argument("--rounds", type=int, default=4)
    ap.add_argument("--skel", default="state")
    ap.add_argument("--workers", type=int, default=2)
    ap.add_argument("--tag-prefix", default="a_")
    ap.add_argument("--allow-no-null", action="store_true",
                    help="允许缺少空转臂（只应在纯探索时用，且结果不得跨窗引用）")
    a = ap.parse_args()

    arms = [parse_arm(s) for s in a.arm]
    tags = [t for t, _, _ in arms]
    if len(set(tags)) != len(tags):
        raise SystemExit("!! 臂名重复：%s" % tags)
    for t in tags:
        if not t.startswith(a.tag_prefix):
            raise SystemExit("!! 臂 tag 必须以 %r 开头（写范围约束）：%s" % (a.tag_prefix, t))
    if not a.allow_no_null:
        fills = {t: f for t, f, _ in arms}
        heads = {t: h for t, _, h in arms}
        nulls = [t for t in tags if "null" in t]
        if not nulls:
            raise SystemExit("!! 缺少空转臂：请加 --arm <tag_null>=<与对照同配方>，"
                             "否则本次率的漂移无法估计（plans/270 §六.3）")
        # 空转臂必须与某个非空转臂同配方，否则它什么也没"量"
        base_sigs = {(f, heads[t]) for t in tags if "null" not in t for f in [fills[t]]}
        if not any((fills[nt], heads[nt]) in base_sigs for nt in nulls):
            raise SystemExit("!! 空转臂的配方(%s)与任何对照臂都不同 ⇒ 量不到漂移"
                             % ", ".join("%s=%s@%s" % (nt, fills[nt], heads[nt]) for nt in nulls))

    GUARD._lock_activity()
    print("[guard] 路由=%s 官方 key 可用=%s" % (GUARD.P.route(), GUARD.P._have("official")))
    scenes = [int(s) for s in a.scenes.split(",") if s.strip()]
    step = max(1, a.n // max(1, a.rounds))
    targets = list(range(step, a.n + 1, step)) or [a.n]
    if targets[-1] != a.n:
        targets.append(a.n)

    print("[runner] 臂=%s  n=%d  scenes=%s  轮转=%s  并发=%d"
          % (",".join("%s(%s@%s)" % (t, f, h) for t, f, h in arms), a.n, scenes, targets, a.workers))
    for k in targets:
        for tag, fill, head in arms:
            have = sum(1 for sc in scenes for j in range(1, k + 1)
                       if (G.BASE / tag / ("s%dc%02d.md" % (sc, j))).exists())
            want = k * len(scenes)
            if have >= want:
                continue
            print("--- %s -> n=%d（已有 %d/%d）" % (tag, k, have, want), flush=True)
            G.set_head(head)
            G.gen(tag, a.skel, fill, scenes, k, a.workers, 0)
    print("[runner] 完成")
    for tag, _, _ in arms:
        for sc in scenes:
            d = G.BASE / tag
            got = sum(1 for p in d.glob("s%dc*.md" % sc) if ".skel" not in p.name) if d.exists() else 0
            print("  %-24s s%d = %d 份" % (tag, sc, got))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
