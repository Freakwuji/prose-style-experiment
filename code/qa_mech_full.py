# -*- coding: utf-8 -*-
"""`plans/639`：**零成本全组合拳的上界**——清 `C3` + 修长度 + `O3c` 标点手术（0 calls）。

顺序：M1 插「那」断顶针 → M2 汉字>900 删末段（≤15%）→ M3 短稿不修 → **M5** `O3c` 标点手术（合并/拆分，≤6 次）。
三道门全部只用「插字 / 删句 / 改标点」，不写新内容；`O3c` 一律按闸门口径（句数 ≥20 取前 20 句）。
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
from qa_mech_all import trim_long                        # noqa: E402
from qa_mech_dedup import dedup                          # noqa: E402
from qa_mech_o3c import LO, HI, lower_o3c, o3c, raise_o3c  # noqa: E402


def strict(t: str) -> bool:
    n = G.CJK(t)
    return (600 <= n <= 900) and CD.cue_c3(t)[0] == 0 and (LO <= o3c(t) <= HI)


def combo(src: str):
    t1, ins, _ = dedup(src)
    t2, cut = trim_long(t1)
    t3, pun = (t2, 0)
    v = o3c(t2)
    if v < LO:
        t3, pun = raise_o3c(t2)
    elif v > HI:
        t3, pun = lower_o3c(t2)
    keep = len(CO.bigrams(src) & CO.bigrams(t3)) / max(len(CO.bigrams(src)), 1)
    nsent = len([s for s in CO.split_sents(t3) if s.strip()])
    ok = (nsent >= 5) and keep >= 0.85 and (G.CJK(src) - G.CJK(t3) <= 0.15 * max(G.CJK(src), 1))
    return (t3 if ok else src), ins, cut, pun, keep


def run(tag: str) -> dict:
    d = ROOT / "results" / "pool_n19" / tag
    rows = []
    for f in sorted(d.glob("s*c*.md"), key=lambda p: int(p.stem[3:])):
        src = f.read_text(encoding="utf-8-sig").strip()
        out, ins, cut, pun, keep = combo(src)
        rows.append({"name": f.stem, "s0": strict(src), "s1": strict(out),
                     "ins": ins, "cut": cut, "pun": pun, "keep": round(keep, 4)})
    n = len(rows)
    s0 = sum(r["s0"] for r in rows)
    s1 = sum(r["s1"] for r in rows)
    out = sum(1 for r in rows if r["s0"] and not r["s1"])
    inn = sum(1 for r in rows if r["s1"] and not r["s0"])
    pun = sum(1 for r in rows if r["pun"])
    print("%-18s n=%3d ｜严格 %3d(%.1f%%) → %3d(%.1f%%) ｜出 %d 进 %d ｜用 O3c 标点 %d 篇"
          % (tag, n, s0, 100 * s0 / n, s1, 100 * s1 / n, out, inn, pun))
    return {"tag": tag, "n": n, "strict0": s0, "strict1": s1, "out": out, "in": inn, "pun_used": pun, "rows": rows}


def main() -> int:
    tags = sys.argv[1:] or ["a_s2_f4", "a_qwf_w3b_s2", "a_s1_w6"]
    res = [run(t) for t in tags]
    p = ROOT / "results" / "qa_mech_full.json"
    p.write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
    print("\n→ %s" % p.relative_to(ROOT))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
