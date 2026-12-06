# -*- coding: utf-8 -*-
"""`plans/393`：`S1` 代价是真是假（加 `n_sents` 的二维匹配）。

首次运行会**升级缓存** `results/qa_p3_docs.json` 到 v2（新增 n_sents / dlg）。

用法：python -X utf8 code/qa_p3_s1_mech.py
"""
from __future__ import annotations

import json
import re
import statistics as st
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import band_twoside as BS         # noqa: E402
import cohesion as K             # noqa: E402
import qa_p3_cvgate as G          # noqa: E402

SEPS = "，、；：,;:"
FLOOR = 0.496
CACHE = ROOT / "results" / "qa_p3_docs.json"
SCENE_RE = re.compile(r"^s(\d+)c\d+\.md$")
AX = ["len", "Bc", "C", "C2", "C3", "O3", "O3c", "S1", "ci"]


def upgrade():
    rows = []
    for d in sorted((ROOT / "results" / "pool_n19").glob("a_*")):
        if not d.is_dir():
            continue
        fs = [f for f in sorted(d.glob("s*c*.md")) if ".skel" not in f.name and ".meta" not in f.name]
        if len(fs) < 60:
            continue
        mp = next(iter(d.glob("*.meta.json")), None)
        fill = ""
        if mp:
            try:
                fill = str(json.loads(mp.read_text(encoding="utf-8-sig")).get("fill", ""))[:120]
            except Exception:
                fill = ""
        for f in fs[:200]:
            t = f.read_text(encoding="utf-8-sig")
            try:
                feat = BS.feat(t)
                r = K.rates(t)
            except Exception:
                continue
            m = SCENE_RE.match(f.name)
            rows.append(dict(arm=d.name, scene=int(m.group(1)) if m else 0, fill=fill,
                             ecv=G.edge_cv(t, SEPS), n_sents=r["n_sents"], dlg=r["dlg"],
                             **{k: feat[k] for k in AX}))
    CACHE.write_text(json.dumps({"schema": "v2", "n": len(rows), "floor": FLOOR, "rows": rows},
                                ensure_ascii=False), encoding="utf-8")
    return rows


def main() -> int:
    if CACHE.exists():
        doc = json.loads(CACHE.read_text(encoding="utf-8"))
        if doc.get("schema") == "v2":
            rows = doc["rows"]
            print("读缓存 v2 %d 篇" % len(rows))
        else:
            print("缓存是 v1，升级中…")
            rows = upgrade()
    else:
        rows = upgrade()
        print("建缓存 v2 %d 篇" % len(rows))

    hi = [r for r in rows if r["ecv"] >= FLOOR]
    lo = [r for r in rows if r["ecv"] < FLOOR]
    print("高 %d ／ 低 %d" % (len(hi), len(lo)))
    print("句数：高 均%.1f 中%.0f ／ 低 均%.1f 中%.0f"
          % (st.mean([r["n_sents"] for r in hi]), st.median([r["n_sents"] for r in hi]),
             st.mean([r["n_sents"] for r in lo]), st.median([r["n_sents"] for r in lo])))
    print("S1：高 均%.2f ／ 低 均%.2f（未匹配）"
          % (st.mean([r["S1"] for r in hi]), st.mean([r["S1"] for r in lo])))

    pairs = []
    for scene in sorted({r["scene"] for r in hi}):
        cand = [r for r in lo if r["scene"] == scene]
        used = set()
        for h in sorted([r for r in hi if r["scene"] == scene], key=lambda r: r["len"]):
            best, bd = None, None
            for i, c in enumerate(cand):
                if id(c) in used:
                    continue
                if abs(c["n_sents"] - h["n_sents"]) > 2:
                    continue
                d = abs(c["len"] - h["len"]) + 3.0 * abs(c["n_sents"] - h["n_sents"])
                if d <= 40 + 6 and (bd is None or d < bd):
                    best, bd = i, d
            if best is not None:
                used.add(id(cand[best]))
                pairs.append((h, cand[best]))
    k = len(pairs)
    if k:
        dl = st.median([abs(h["len"] - l["len"]) for h, l in pairs])
        dn = st.median([abs(h["n_sents"] - l["n_sents"]) for h, l in pairs])
        print("\n二维匹配对 %d；|Δlen| 中位 %.1f，|Δ句数| 中位 %.1f" % (k, dl, dn))
    else:
        print("\n无配对")
        return 0
    if k < 100 or dn > 1:
        print("J2：**匹配失败（对<100 或 |Δ句数|中位>1）⇒ 判据作废**")
    else:
        print("J2：匹配通过")

    for ax in ("S1", "n_sents", "len", "Bc", "ci"):
        d = [h[ax] - l[ax] for h, l in pairs]
        m = st.mean(d)
        se = (st.stdev(d) if k > 1 else 0.0) / k ** 0.5
        z = m / se if se else 0.0
        print("  %-7s 高-低 = %+7.3f  SE %6.3f  z=%5.2f" % (ax, m, se, z))
    d = [h["S1"] - l["S1"] for h, l in pairs]
    m = st.mean(d)
    se = (st.stdev(d) if k > 1 else 0.0) / k ** 0.5
    z = m / se if se else 0.0
    print("\nJ1：%s" % ("真代价成立" if (m < 0 and abs(z) > 2.24) else "未能证明（|z|<=2.24）"))
    if abs(z) <= 2.24:
        print("J3：⇒ `S1` 代价主要来自句子组成，`392` 的\"真代价\"表述须降级")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
