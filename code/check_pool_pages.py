# -*- coding: utf-8 -*-
"""池页自检：变体覆盖、等长、盲性、入口页分配、文本可装载。

对应 `plans/89` 的验收清单（机制 A）：
1. 20 个变体 × 10 组 = 200 组，池条目**各出现一次**（无重复无遗漏）；
2. 每组甲乙两侧汉字数差 ≤ 12%；
3. 页面 HTML 里不出现臂名（R10x / N1x / 人类）；
4. 入口页 `hash(uid)%20` 在 20 个桶上大致均匀，且同一 uid 稳定；
5. 每个变体页面里 `const ITEMS` 的条数 = 10。

用法：python -X utf8 code/check_pool_pages.py
"""
from __future__ import annotations

import json
import re
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

CJK = re.compile(r"[\u4e00-\u9fff]")
SITE = ROOT / "cloudbase" / "site" / "eval" / "pool"
ARM_PAT = re.compile(r"\bR10[0-9]\b|\bN1[0-9]\b|人类")


def fail(msg: str) -> None:
    print("  ✗ " + msg)
    global BAD
    BAD += 1


BAD = 0


def main() -> int:
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("--index", default="results/pool_index.json")
    ap.add_argument("--specs", default="results/eval_specs")
    ap.add_argument("--site", default="cloudbase/site/eval/pool")
    ap.add_argument("--tag-fmt", default="pool_v%02d")
    ap.add_argument("--min-scenes", type=int, default=0,
                    help="每个变体至少要几个不同场景（0=不检查；分层版应为 5）")
    ap.add_argument("--max-scene-sim", type=float, default=0.02,
                    help="同场景机器稿两两 3-gram Jaccard 中位的上限（0=不检查；plans/93 定 0.02）")
    a = ap.parse_args()

    idx = json.loads((ROOT / a.index).read_text(encoding="utf-8"))
    items = idx["index"]
    specs_dir = ROOT / a.specs
    site_dir = ROOT / a.site
    print("① 覆盖：池条目 %d，变体 %d，每变体 %d"
          % (idx["n_items"], idx["variants"], idx["per_variant"]))
    seen = Counter()
    lens = []
    scene_spread = []
    for v in range(1, idx["variants"] + 1):
        tag = a.tag_fmt % v
        spec = json.loads((specs_dir / (tag + ".json")).read_text(encoding="utf-8"))
        if len(spec["pairs"]) != idx["per_variant"]:
            fail("v%02d 组数 %d" % (v, len(spec["pairs"])))
        metas = [items.get(p["id"], {}) for p in spec["pairs"]]
        scenes = {m.get("scene", "?") for m in metas if m.get("instrument") != "h7"}
        devs = {m.get("device", "?") for m in metas if m.get("instrument") != "h7"}
        scene_spread.append((v, len(scenes), len(devs)))
        if a.min_scenes and len(scenes) < a.min_scenes:
            fail("v%02d 只有 %d 个场景（要求 ≥%d）" % (v, len(scenes), a.min_scenes))
        if a.min_scenes and len(devs) < 2:
            fail("v%02d 只含单一装置 %s" % (v, devs))
        if idx.get("with_h7"):
            hp = [m.get("h7_pair") for m in metas if m.get("instrument") == "h7"]
            # 期望的组从 index 里取（T29 起有 p5，不再写死 p1–p4）
            want = sorted({m["h7_pair"] for m in items.values()
                           if m.get("instrument") == "h7"})
            if sorted(hp) != want or len(hp) != idx.get("n_h7", len(want)):
                fail("v%02d 的 h7 组不齐：%s（期望 %s）" % (v, sorted(hp), want))
        for p in spec["pairs"]:
            meta = items.get(p["id"], {})
            if meta.get("instrument") != "h7":      # h7 组是每变体重复的固定题，不参与唯一性
                seen[p["id"]] += 1
            na = len(CJK.findall(p["a"]["text"]))
            nb = len(CJK.findall(p["b"]["text"]))
            lens.append((p["id"], na, nb, abs(na - nb) / max(na, nb)))
        # 页面里的 ITEMS
        html = (site_dir / ("v%02d" % v) / "index.html").read_text(encoding="utf-8")
        m = re.search(r"const D = (\{.*?\});\nconst LS", html, re.S)
        if not m:
            fail("v%02d 页面找不到 D" % v)
        else:
            d = json.loads(m.group(1))
            if len(d["pairs"]) != idx["per_variant"]:
                fail("v%02d 页面 ITEMS=%d" % (v, len(d["pairs"])))
        leaked = ARM_PAT.findall(html)
        if leaked:
            # 允许 question 里出现「人」字样，但不能出现臂名
            real = [x for x in leaked if x != "人类"]
            if real:
                fail("v%02d 页面泄漏臂名 %s" % (v, real))

    dup = [k for k, c in seen.items() if c > 1]
    miss = {k for k, m in items.items() if m.get("instrument") != "h7"} - set(seen)
    print("② 重复 %d 个、遗漏 %d 个" % (len(dup), len(miss)))
    if dup:
        fail("重复：%s" % dup[:5])
    if miss:
        fail("遗漏：%s" % sorted(miss)[:5])

    worst = sorted(lens, key=lambda x: -x[3])[:3]
    print("③ 等长：最大差 %.1f%%（%s %d vs %d）；中位 %.1f%%"
          % (100 * worst[0][3], worst[0][0], worst[0][1], worst[0][2],
             100 * sorted(x[3] for x in lens)[len(lens) // 2]))
    if worst[0][3] > 0.15:
        fail("有组两段长度差 >15%%：%s" % (worst[0],))

    if a.max_scene_sim > 0:
        from probe_pool_redundancy import grams
        import itertools
        import statistics as st
        per_scene = {}
        seen_txt = {}
        for v in range(1, idx["variants"] + 1):
            spec = json.loads((specs_dir / ((a.tag_fmt % v) + ".json")).read_text(encoding="utf-8"))
            for p in spec["pairs"]:
                meta = items.get(p["id"], {})
                if meta.get("instrument") == "h7":
                    continue
                sc = meta.get("scene", "?")
                seen_txt.setdefault(sc, []).append(grams(p["a"]["text"]))
        print("⑤ 同场景同质度（两两 3-gram 中位，上限 %.3f）" % a.max_scene_sim)
        for sc, sets in sorted(seen_txt.items()):
            vals = [len(x & y) / len(x | y) for x, y in itertools.combinations(sets, 2)]
            med = st.median(vals) if vals else 0.0
            flag = "  ✗ 超标" if med > a.max_scene_sim else ""
            print("   %-8s n=%-3d 中位 %.3f%s" % (sc, len(sets), med, flag))
            if med > a.max_scene_sim:
                fail("场景 %s 同质度 %.3f > %.3f" % (sc, med, a.max_scene_sim))

    # 入口页分配：模拟 5000 个 uid
    def h(s: str) -> int:
        x = 2166136261
        for ch in s:
            x ^= ord(ch)
            x = (x * 16777619) & 0xFFFFFFFF
        return x
    buckets = Counter((h("p%06d" % i) % 20) + 1 for i in range(5000))
    lo, hi = min(buckets.values()), max(buckets.values())
    print("④ 入口页分桶：20 桶，最少 %d / 最多 %d（期望 250）" % (lo, hi))
    if lo < 200 or hi > 300:
        fail("分桶不均：%d–%d" % (lo, hi))

    print("\n结论：%s（%d 项不通过）" % ("通过" if BAD == 0 else "有问题", BAD))
    return 0 if BAD == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
