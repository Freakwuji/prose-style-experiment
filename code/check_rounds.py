# -*- coding: utf-8 -*-
"""任一轮次的完整校验：九项指标 + 对 N13 与对人锚的 AUC（等长校正口径）。

  python -X utf8 code/check_rounds.py r12 r13 r15
"""
from __future__ import annotations

import argparse
import json
import re
import statistics as st
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import cohesion as K          # noqa: E402
import cue_detect as C        # noqa: E402
import defect_axes as D       # noqa: E402
from build_pool_specs import human_anchors   # noqa: E402

N_HEAD = 20


def read(p: Path) -> str:
    return p.read_text(encoding="utf-8-sig")


def head_o3c(t: str) -> float | None:
    ss = K.split_sents(t)
    return K.char_overlap("".join(ss[:N_HEAD]))["O3c"] if len(ss) >= N_HEAD else None


CLAUSE = re.compile(r"[，、；：。！？]")


def ci_rate(text: str) -> float:
    """分句首代词率（每千分句）。人锚 58.3 —— Bc 的修法必然抬高它（plans/124），
    所以任何 Bc 读数都必须带着这一列，否则等于报了一个作弊项。"""
    cl = [c for c in CLAUSE.split(text) if D.hz(c)]
    return 1000.0 * sum(1 for c in cl if c.strip().startswith(("他", "她", "它"))) / max(len(cl), 1)


def metrics(texts: list[str]) -> dict:
    o3c = [x for x in (head_o3c(t) for t in texts) if x is not None]
    g = lambda t, k: float(((C.score(t) or {}).get(k) or {}).get("rate", 0) or 0)  # noqa: E731
    c3v = [g(t, "C3") for t in texts]
    rows = {
        "o3c_head": st.median(o3c) if o3c else None,
        "o3c_all": st.median([K.char_overlap(t)["O3c"] for t in texts]),
        "O3": st.median([K.rates(t)["O3"] for t in texts]),
        "S1": st.median([K.rates(t)["S1"] for t in texts]),
        "C3": st.median(c3v),
        # C3 是双峰（要么 0 要么 ~18），中位会骗人：并列给出「阳性率」
        "C3pos": 100.0 * sum(1 for x in c3v if x > 0) / max(len(c3v), 1),
        "C2": st.median([g(t, "C2") for t in texts]),
        "C6": st.median([g(t, "C6") for t in texts]),
        "C": st.median([D.rates(t)["C"] for t in texts]),
        "Bc": st.median([D.rates(t)["Bc"] for t in texts]),
        "ci": st.median([ci_rate(t) for t in texts]),
        "n": len(texts), "n_head": len(o3c),
    }
    return rows


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("tags", nargs="+")
    ap.add_argument("--scenes", default="1,2,3,4,5",
                    help="只统计这些场景（N13 与各轮都按此过滤）")
    a = ap.parse_args()
    scenes = tuple(int(x) for x in a.scenes.split(",") if x.strip())
    keep = lambda p: p.name[1] in tuple(str(x) for x in scenes)  # noqa: E731

    hum = [t if isinstance(t, str) else t[1] for t in human_anchors()]
    n13 = [read(f) for f in sorted((ROOT / "results" / "pool_200").glob("s*n13_*.md")) if keep(f)]
    base_o3c = [x for x in (head_o3c(t) for t in n13) if x is not None]
    hum_o3c = [x for x in (head_o3c(t) for t in hum) if x is not None]

    cols = ("o3c_head", "o3c_all", "O3", "S1", "C3", "C3pos", "C2", "C6", "C", "Bc", "ci")
    print("场景 %s" % (scenes,))
    print("%-8s %4s" % ("组", "n") + "".join("%9s" % c for c in cols))
    out = {}
    for name, texts in [("人锚", hum), ("N13", n13)] + [
            (t, [read(f) for f in sorted((ROOT / "results" / "pool_n19" / t).glob("s*c*.md")) if keep(f)])
            for t in a.tags]:
        if not texts:
            print("%-8s %4d  （该场景集下无稿）" % (name, 0))
            continue
        m = metrics(texts)
        out[name] = {k: (round(v, 1) if isinstance(v, float) else v) for k, v in m.items()}
        print("%-8s %4d" % (name, m["n"]) + "".join(
            "%9s" % ("%.1f" % m[c] if isinstance(m[c], float) else "—") for c in cols))

    print("\n等长校正 O3c 的判别力（%d 句口径）" % N_HEAD)
    for t in a.tags:
        g = [x for x in (head_o3c(read(f)) for f in sorted((ROOT / "results" / "pool_n19" / t).glob("s*c*.md"))
                         if keep(f))
             if x is not None]
        if len(g) < 4:
            continue
        auc_n = C.auc(g, base_o3c)
        lo, hi = C.boot_ci(g, base_o3c)
        auc_h = C.auc(hum_o3c, g)
        out[t]["auc_vs_n13"] = round(auc_n, 3)
        out[t]["auc_human_vs_it"] = round(auc_h, 3)
        print("  %-4s vs N13：AUC %.3f（CI %.3f–%.3f，p=%.4g）｜人锚 vs 它：AUC %.3f（人还差多少就这个数）"
              % (t, auc_n, lo, hi, C.perm_p(g, base_o3c), auc_h))

    (ROOT / "results" / "n19_check.json").write_text(json.dumps(out, ensure_ascii=False, indent=1),
                                                     encoding="utf-8")
    print("→ results/n19_check.json")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
