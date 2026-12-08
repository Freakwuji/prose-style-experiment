# -*- coding: utf-8 -*-
"""`plans/634`：**机械拆顶针**——零成本把 `C3`（词语顶针）清掉能给严格率买多少（0 calls）。

规则 D1（写死）：对每对相邻小句 `(a,b)`，若 `cue_c3` 的顶针判定成立且 `b` 不以
「那/这/它/其/此」开头 ⇒ 在 `b` 前插入「那」。最多 8 处/篇。
接受条件：补后 600≤汉字≤900、句数不变、与源稿内容二元组 `keep ≥ 0.90`。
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
DET = "那这它其此"
DELIM = "。！？，；：、…"


def gates(t: str):
    n = G.CJK(t)
    o = BS.feat(t)["O3c"]
    c = CD.cue_c3(t)[0]
    return {"len": n, "o3c": round(o, 2), "c3": c,
            "len_ok": 600 <= n <= 900, "o3c_ok": LO <= o <= HI,
            "strict": (600 <= n <= 900) and c == 0 and (LO <= o <= HI)}


def split_clauses(t: str):
    """切成 (前导分隔串, 小句) 序列，保证"拼回去 = 原文"。"""
    out, buf = [], ""
    for ch in t:
        if ch in DELIM:
            out.append((buf, ch))
            buf = ""
        elif ch == "\n":
            out.append((buf, ch))
            buf = ""
        else:
            buf += ch
    if buf:
        out.append((buf, ""))
    return out


def dedup(t: str, budget: int = 8):
    """按 D1 拆顶针；返回 (新文本, 改动次数, 改动清单)。"""
    segs = split_clauses(t)
    edits = []
    used = 0
    for i in range(1, len(segs)):
        if used >= budget:
            break
        a = segs[i - 1][0].strip()
        b = segs[i][0].lstrip()
        if not a or not b:
            continue
        k = CD.overlap(a, b, 1)
        if not k:
            continue
        if k == 1 and (a[-1] in CD.STOP or b[0] in CD.STOP):
            continue
        if b[0] in DET:
            continue
        lead = segs[i][0][:len(segs[i][0]) - len(b)]
        segs[i] = (lead + "那" + b, segs[i][1])
        edits.append("%s ‖%d‖ %s" % (a[-4:], k, b[:4]))
        used += 1
    return "".join(x + d for x, d in segs), used, edits


def run(tag: str) -> dict:
    d = ROOT / "results" / "pool_n19" / tag
    rows = []
    for f in sorted(d.glob("s*c*.md"), key=lambda p: int(p.stem[3:])):
        t = f.read_text(encoding="utf-8-sig").strip()
        g0 = gates(t)
        t2, used, edits = dedup(t)
        if used == 0 or t2 == t:
            rows.append({"name": f.stem, "before": g0, "after": g0, "edits": 0, "kept": True})
            continue
        g1 = gates(t2)
        ca, cb = CO.bigrams(t), CO.bigrams(t2)
        keep = len(ca & cb) / max(len(ca), 1)
        ok = g1["len_ok"] and len([s for s in CO.split_sents(t2) if s.strip()]) == \
            len([s for s in CO.split_sents(t) if s.strip()]) and keep >= 0.90
        rows.append({"name": f.stem, "before": g0, "after": g1 if ok else g0,
                     "edits": used, "kept": ok, "keep": round(keep, 4)})
    n = len(rows)
    s0 = sum(1 for r in rows if r["before"]["strict"])
    s1 = sum(1 for r in rows if r["after"]["strict"])
    c3_need = [r for r in rows if r["before"]["c3"] >= 1]
    c3_zero = [r for r in c3_need if r["after"]["c3"] == 0]
    out = sum(1 for r in rows if r["before"]["strict"] and not r["after"]["strict"])
    inn = sum(1 for r in rows if r["after"]["strict"] and not r["before"]["strict"])
    use = [r["edits"] for r in rows if r["edits"]]
    keeps = sorted(r["keep"] for r in rows if "keep" in r)
    med = keeps[len(keeps) // 2] if keeps else 1.0
    print("%-18s n=%3d ｜严格 %3d(%.1f%%) → %3d(%.1f%%) ｜出 %d 进 %d ｜C3清 %d/%d(%.0f%%) ｜改动篇 %d 次中位 %.0f ｜keep 中位 %.3f"
          % (tag, n, s0, 100 * s0 / n, s1, 100 * s1 / n, out, inn,
             len(c3_zero), len(c3_need), 100 * len(c3_zero) / max(len(c3_need), 1),
             len(use), (sorted(use)[len(use) // 2] if use else 0), med))
    return {"tag": tag, "n": n, "strict0": s0, "strict1": s1, "out": out, "in": inn,
            "c3_need": len(c3_need), "c3_cleared": len(c3_zero), "keep_median": med, "rows": rows}


def main() -> int:
    tags = sys.argv[1:] or ["a_s2_f4", "a_s1_w6", "a_qwf_w3b_s2"]
    res = [run(t) for t in tags]
    out = ROOT / "results" / "qa_mech_dedup.json"
    out.write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
    print("\n→ %s" % out.relative_to(ROOT))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
