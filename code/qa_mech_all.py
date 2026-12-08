# -*- coding: utf-8 -*-
"""`plans/636`：**零成本组合拳**——清 `C3`（插「那」）+ 修超长（删末段句），不碰 `O3c`（0 calls）。

M1 插「那」断顶针（≤8 处/篇）｜M2 汉字>900 时从末段逐句删到 ≤900（删减 ≤15%）｜M3 短稿不修｜M4 `O3c` 不碰
接受条件：句数 ≥5、`keep ≥ 0.85`。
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
from qa_mech_dedup import dedup, gates, split_clauses   # noqa: E402


def trim_long(t: str):
    """M2：从末段逐句删，直到汉字 ≤900 或句数将 <5。返回 (新文本, 删掉汉字数)。"""
    if G.CJK(t) <= 900:
        return t, 0
    paras = [p for p in t.split("\n")]
    removed = 0
    while G.CJK("\n".join(paras)) > 900:
        # 找最后一个有 ≥2 句的段
        idx, sents = -1, []
        for i in range(len(paras) - 1, -1, -1):
            ss = [s for s in CO.split_sents(paras[i]) if s.strip()]
            if len(ss) >= 2:
                idx, sents = i, ss
                break
        if idx < 0:
            break
        total = len([s for s in CO.split_sents("\n".join(paras)) if s.strip()])
        if total - 1 < 5:
            break
        sents = sents[:-1]
        removed += G.CJK("".join([]))  # 占位，实际在下方统计
        paras[idx] = "".join(sents)
    out = "\n".join(paras)
    return out, max(G.CJK(t) - G.CJK(out), 0)


def run(tag: str) -> dict:
    d = ROOT / "results" / "pool_n19" / tag
    rows = []
    for f in sorted(d.glob("s*c*.md"), key=lambda p: int(p.stem[3:])):
        src = f.read_text(encoding="utf-8-sig").strip()
        g0 = gates(src)
        t1, used, _ = dedup(src)
        t2, cut = trim_long(t1)
        g1 = gates(t2)
        keep = len(CO.bigrams(src) & CO.bigrams(t2)) / max(len(CO.bigrams(src)), 1)
        nsent = len([s for s in CO.split_sents(t2) if s.strip()])
        ok = (nsent >= 5) and keep >= 0.85 and G.CJK(src) - G.CJK(t2) <= 0.15 * max(G.CJK(src), 1)
        rows.append({"name": f.stem, "before": g0, "after": g1 if ok else g0,
                     "inserts": used, "cut": cut, "keep": round(keep, 4), "ok": ok})
    n = len(rows)
    s0 = sum(1 for r in rows if r["before"]["strict"])
    s1 = sum(1 for r in rows if r["after"]["strict"])
    out = sum(1 for r in rows if r["before"]["strict"] and not r["after"]["strict"])
    inn = sum(1 for r in rows if r["after"]["strict"] and not r["before"]["strict"])
    cuts = sorted(r["cut"] for r in rows if r["cut"])
    med = cuts[len(cuts) // 2] if cuts else 0
    print("%-18s n=%3d ｜严格 %3d(%.1f%%) → %3d(%.1f%%) ｜出 %d 进 %d ｜删字 中位 %d 最大 %d ｜修长篇 %d"
          % (tag, n, s0, 100 * s0 / n, s1, 100 * s1 / n, out, inn, med, (max(cuts) if cuts else 0), len(cuts)))
    return {"tag": tag, "n": n, "strict0": s0, "strict1": s1, "out": out, "in": inn,
            "cut_median": med, "cut_max": (max(cuts) if cuts else 0), "rows": rows}


def main() -> int:
    tags = sys.argv[1:] or ["a_s2_f4", "a_qwf_w3b_s2", "a_s1_w6"]
    res = [run(t) for t in tags]
    out = ROOT / "results" / "qa_mech_all.json"
    out.write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
    print("\n→ %s" % out.relative_to(ROOT))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
