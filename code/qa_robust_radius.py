# -*- coding: utf-8 -*-
"""`plans/628`：**「严格」判据的鲁棒半径**——四种平凡扰动下严格还剩多少（0 calls）。

P1 删第 3 个「的」（无则删第 1 个「了」）｜P2 第 2 个「。」→「，」（合句）
P3 第 1 个「了」→「着」｜P4 交换第 2、3 句
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import band_twoside as BS    # noqa: E402
import cohesion as CO        # noqa: E402
import cue_detect as CD      # noqa: E402
import gen_pool_n19 as G     # noqa: E402

LO, HI = 39.13, 78.26
TAG = sys.argv[1] if len(sys.argv) > 1 else "a_s2_f4"
N = int(sys.argv[2]) if len(sys.argv) > 2 else 20


def strict(t: str) -> tuple[bool, dict]:
    n = G.CJK(t)
    o = BS.feat(t)["O3c"]
    c = CD.cue_c3(t)[0]
    ok = (600 <= n <= 900) and c == 0 and (LO <= o <= HI)
    return ok, {"len": n, "o3c": round(o, 2), "c3": c, "len_ok": 600 <= n <= 900, "o3c_ok": LO <= o <= HI}


def p1(t: str) -> str:
    idx = [i for i, ch in enumerate(t) if ch == "的"]
    if len(idx) >= 3:
        i = idx[2]
        return t[:i] + t[i + 1:]
    idx = [i for i, ch in enumerate(t) if ch == "了"]
    if idx:
        i = idx[0]
        return t[:i] + t[i + 1:]
    return t


def p2(t: str) -> str:
    idx = [i for i, ch in enumerate(t) if ch in "。！？"]
    if len(idx) >= 2:
        i = idx[1]
        return t[:i] + "，" + t[i + 1:]
    return t


def p3(t: str) -> str:
    i = t.find("了")
    return t[:i] + "着" + t[i + 1:] if i >= 0 else t


def p4(t: str) -> str:
    ss = [s for s in CO.split_sents(t)]
    if len(ss) >= 3:
        ss[1], ss[2] = ss[2], ss[1]
        return "".join(ss)
    return t


PERT = [("P1删虚词", p1), ("P2破句", p2), ("P3换了→着", p3), ("P4换句序", p4)]

d = ROOT / "results" / "pool_n19" / TAG
files = sorted(d.glob("s*c*.md"), key=lambda p: int(p.stem[3:]))
picked = []
for f in files:
    t = f.read_text(encoding="utf-8-sig").strip()
    ok, _ = strict(t)
    if ok:
        picked.append((f.stem, t))
    if len(picked) >= N:
        break
print("源臂 %s：取到 %d 篇严格稿做扰动" % (TAG, len(picked)))

rows = []
for lab, fn in PERT:
    keep = c3flip = o3cout = lenout = 0
    for name, t in picked:
        t2 = fn(t)
        if t2 == t:
            continue
        ok, m = strict(t2)
        keep += 1 if ok else 0
        c3flip += 1 if m["c3"] != 0 else 0
        o3cout += 0 if m["o3c_ok"] else 1
        lenout += 0 if m["len_ok"] else 1
        rows.append({"pert": lab, "name": name, "keep": ok, **m})
    deg = len([r for r in rows if r["pert"] == lab])
    print("%-10s 评估 %2d ｜仍严格 %2d（%3.0f%%）｜C3 翻转 %2d ｜O3c 越界 %2d ｜长度越界 %2d"
          % (lab, deg, keep, 100 * keep / max(deg, 1), c3flip, o3cout, lenout))

tot = len(rows)
allkeep = sum(1 for r in rows if r["keep"])
print("\n合计 %d 次评估：仍严格 %d（%.1f%%）；C3 翻转 %d（%.0f%%）；O3c 越界 %d；长度越界 %d"
      % (tot, allkeep, 100 * allkeep / tot,
         sum(1 for r in rows if r["c3"] != 0), 100 * sum(1 for r in rows if r["c3"] != 0) / tot,
         sum(1 for r in rows if not r["o3c_ok"]), sum(1 for r in rows if not r["len_ok"])))
out = ROOT / "results" / "qa_robust_radius.json"
out.write_text(json.dumps({"tag": TAG, "n_drafts": len(picked), "rows": rows}, ensure_ascii=False, indent=1),
               encoding="utf-8")
print("→ %s" % out.relative_to(ROOT))
