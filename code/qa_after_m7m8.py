# -*- coding: utf-8 -*-
"""`plans/666`：把 `a_w1_fin` 的 `sent_cv` 手术到人类水平后，人-机判别力掉不掉。

术前/术后各算 6 个特征的 分离度（= max(AUC, 1-AUC)）+ bootstrap 95% CI。只报读数，不打印正文。
"""
import json
import os
import random
import re
import statistics as st
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import band_twoside as BS                  # noqa: E402
import cohesion as CO                      # noqa: E402
import gen_pool_n19 as G                   # noqa: E402
from cue_detect import cue_c3              # noqa: E402
import qa_humanregion2 as HR2              # noqa: E402

SEED = 20261213


def feats(t):
    n = G.CJK(t)
    ss = [s for s in CO.split_sents(t) if s.strip()]
    L = [G.CJK(s) for s in ss] or [0]
    m = sum(L) / len(L) or 1.0
    cv = (st.pstdev(L) if len(L) > 1 else 0.0) / m
    nz = len(t) or 1
    return dict(
        sent_cv=cv,
        len=float(n),
        punct=1000.0 * sum(1 for ch in t if ch in "，。！？；：、") / nz,
        ascii=1000.0 * sum(1 for ch in t if ord(ch) < 128) / nz,
        c3=float(cue_c3(t)[0]),
        o3c=float(BS.feat(t)["O3c"]),
    )


def auc(mach, hum):
    """AUC = P(machine > human) + 0.5·P(tie)"""
    if not mach or not hum:
        return 0.5
    tot = 0.0
    for a in mach:
        for b in hum:
            tot += 1.0 if a > b else (0.5 if a == b else 0.0)
    return tot / (len(mach) * len(hum))


def boot(mach, hum, rng, reps=1000):
    out = []
    for _ in range(reps):
        m = [rng.choice(mach) for _ in mach]
        h = [rng.choice(hum) for _ in hum]
        out.append(auc(m, h))
    out.sort()
    return out[int(.025 * reps)], out[int(.975 * reps) - 1]


def load(tag, pat="s*c*.md"):
    d = os.path.join(ROOT, "results", "pool_n19", tag)
    return [open(os.path.join(d, f), encoding="utf-8-sig").read().strip()
            for f in sorted(os.listdir(d)) if f.endswith(".md") and re.match(r"s.*c.*\.md", f)]


def main() -> int:
    human = [feats(t) for t in load("a_human_pub_3a")]
    mach0_txt = load("a_w1_fin")
    before = [feats(t) for t in mach0_txt]
    after_txt, hits, strict_ok = [], 0, 0
    for t in mach0_txt:
        t2, used, hit, cv2, ok, blocks = HR2.run(t, ["M7", "M8"], HR2.HUMAN_CV)
        after_txt.append(t2)
        hits += hit
        strict_ok += ok
    after = [feats(t) for t in after_txt]
    print("人类 n=%d ｜机器 n=%d ｜术后达标 %d/%d=%.1f%% ｜术后严格率 %.1f%%"
          % (len(human), len(before), hits, len(before), 100 * hits / len(before), 100 * strict_ok / len(before)))
    rng = random.Random(SEED)
    keys = ["sent_cv", "len", "punct", "ascii", "c3", "o3c"]
    res = {}
    print("%-8s %10s %10s %10s   %s" % ("特征", "术前分离度", "术后分离度", "变化", "术后 CI"))
    for k in keys:
        h = [f[k] for f in human]
        m0 = [f[k] for f in before]
        m1 = [f[k] for f in after]
        a0 = max(auc(m0, h), 1 - auc(m0, h))
        a1raw = auc(m1, h)
        a1 = max(a1raw, 1 - a1raw)
        lo, hi = boot(m1, h, rng)
        lo2, hi2 = min(lo, 1 - hi), max(hi, 1 - lo)
        res[k] = dict(before=round(a0, 3), after=round(a1, 3), delta=round(a1 - a0, 3),
                      ci=[round(lo2, 3), round(hi2, 3)])
        print("%-8s %10.3f %10.3f %+10.3f   [%.3f, %.3f]"
              % (k, a0, a1, a1 - a0, lo2, hi2))
    p = os.path.join(ROOT, "results", "qa_after_m7m8.json")
    with open(p, "w", encoding="utf-8") as fh:
        json.dump(dict(hits=hits, n=len(before), strict=strict_ok / len(before), feats=res),
                  fh, ensure_ascii=False, indent=1)
    print("→ %s" % os.path.relpath(p, ROOT))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
