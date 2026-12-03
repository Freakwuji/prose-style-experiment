# -*- coding: utf-8 -*-
"""池内「雷同度」：同一场景的生成稿彼此有多像？（用户 2026-12-03：素材全是同一个场景、完全雷同）

做法：字符 3-gram 集合的 Jaccard 相似度，两两配对；
  - 同场景同装置（20 份里两两）
  - 同场景跨装置
  - 跨场景
  - 真人锚段（40 段）两两
读数：中位相似度 + 最近邻（每份与同组最像那份的相似度）中位。
判定：同场景机器对 > 真人对的 2 倍 ⇒ 「雷同」是生成侧的，不是场景共有的。

用法：python -X utf8 code/probe_pool_redundancy.py
"""
from __future__ import annotations

import itertools
import statistics as st
import sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import gate_axes as G                    # noqa: E402
from make_h7_spec import clip            # noqa: E402

POOL = ROOT / (sys.argv[sys.argv.index("--pool") + 1] if "--pool" in sys.argv
               else "results/pool_200")


def grams(t: str, k: int = 3) -> set:
    t = "".join(G.CJK.findall(t))
    return {t[i:i + k] for i in range(len(t) - k + 1)}


def jac(a: set, b: set) -> float:
    if not a or not b:
        return 0.0
    return len(a & b) / len(a | b)


def pair_stats(sets: list[set]) -> tuple[float, float]:
    vals = [jac(a, b) for a, b in itertools.combinations(sets, 2)]
    if not vals:
        return 0.0, 0.0
    nn = []
    for i, s in enumerate(sets):
        others = [jac(s, o) for j, o in enumerate(sets) if j != i]
        nn.append(max(others) if others else 0.0)
    return st.median(vals), st.median(nn)


def main() -> int:
    by = defaultdict(list)
    for f in sorted(POOL.glob("s*n1[34]_*.md")):
        sc = f.stem.split("_")[0][1]
        dev = f.stem.split("_")[0][2:]
        by[(sc, dev)].append(grams(clip(f.read_text(encoding="utf-8", errors="replace"), 680)))

    print("字符 3-gram Jaccard：同场景同装置（20 份两两）")
    print("%-8s %-4s %10s %12s" % ("场景", "装置", "中位", "最近邻中位"))
    all_sets = []
    for (sc, dev), sets in sorted(by.items()):
        m, nn = pair_stats(sets)
        all_sets += sets
        print("%-8s %-5s %9.3f %11.3f" % (sc, dev.upper(), m, nn))

    print("\n跨装置（同场景 N13×N14）与跨场景：")
    for sc in sorted({s for s, _ in by}):
        a, b = by[(sc, "n13")], by[(sc, "n14")]
        vals = [jac(x, y) for x in a[:10] for y in b[:10]]
        print("  场景 %s 跨装置 中位 %.3f" % (sc, st.median(vals)))
    pairs = list(itertools.combinations(sorted(by), 2))[:12]
    cross = [jac(by[x][0], by[y][0]) for x, y in pairs]
    print("  跨场景 中位 %.3f（%d 对）" % (st.median(cross), len(cross)))

    from split_liucixin import SRC
    import re
    txt = SRC.read_text(encoding="utf-8", errors="ignore")
    stream = "".join(p for p in re.split(r"\n+", txt) if p.strip())
    hs = []
    for i in range(0, 24000, 680):
        seg = stream[i:i + 680]
        if len(G.CJK.findall(seg)) >= 600:
            hs.append(grams(seg))
    hm, hnn = pair_stats(hs[:40])
    print("\n真人锚段（刘慈欣 40 段两两）：中位 %.3f，最近邻中位 %.3f" % (hm, hnn))
    mm, mnn = pair_stats(all_sets[:40])
    print("机器稿（同 40 份规模）：中位 %.3f，最近邻中位 %.3f" % (mm, mnn))

    # 同口径对比：人锚 40 段是**跨场景**滑动切窗，机器的「同场景」对里共享同一个场景前提，
    # 两者不是同一把尺。公平的读法是拿「机器跨场景」与人锚比，同场景只作为上界参考。
    print("\n同口径（都跨场景）：人锚 %.3f  vs  机器跨场景 %.3f  vs  机器同场景 %.3f–%.3f"
          % (hm, st.median(cross), min(v[0] for v in [pair_stats(s) for s in by.values()]),
             max(v[0] for v in [pair_stats(s) for s in by.values()])))

    if "--json" in sys.argv:
        import json as _j
        scene_med = {("%s/%s" % (sc, dev.upper())): round(pair_stats(sets)[0], 4)
                     for (sc, dev), sets in sorted(by.items())}
        p = ROOT / "results" / "pool_sensitivity.json"
        cur = _j.loads(p.read_text(encoding="utf-8")) if p.exists() else {}
        cur["ngram"] = {"human_anchor_median": round(hm, 4),
                        "machine_same_scene_median": round(st.median(list(scene_med.values())), 4),
                        "machine_cross_scene_median": round(st.median(cross), 4),
                        "by_scene_device": scene_med,
                        "caveat": "人锚无场景标签；同场景口径不可直接比，跨场景才是同尺"}
        p.write_text(_j.dumps(cur, ensure_ascii=False, indent=1), encoding="utf-8")
        print("→ results/pool_sensitivity.json（ngram 段）")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
