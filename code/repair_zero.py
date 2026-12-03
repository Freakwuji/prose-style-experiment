# -*- coding: utf-8 -*-
"""零形式修复：删掉同一主语在相邻分句里重复出现的「他／她／它」。

背景（plans/124、126）：
  - 修 Bc（补主语）必付 ci +13~24 点；反向没有试过。
  - v3 均衡候选的 Bc 1.62（人锚 1.99，**低于**人锚）、ci 63.3（人锚 58.3，高于人锚）——
    正好有空间把 ci 压下去而让 Bc 升上来，两条同时贴住带心。

规则（纯机械，不调模型）：
  1. 只在「前一个分句里已经出现过同一个代词」时删：读者能顺着看下去；
  2. 删完剩余 ≥4 汉字，且不以「的／了／是」起头（避免出现残句）；
  3. 「他」作为宾语/介词宾语不动（「给他」「对他」「跟他」）；
  4. 每篇最多删 N 处（默认 8），避免一口气删成电报体。

  python -X utf8 code/repair_zero.py --src_dir results/band_pool/v3_balanced --out_dir results/band_pool/v3_zero
"""
from __future__ import annotations

import argparse
import re
import statistics as st
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import cohesion as K            # noqa: E402
import cue_detect as C          # noqa: E402
import defect_axes as D         # noqa: E402
from check_rounds import ci_rate   # noqa: E402

PRON = "他她它"
SPLIT = re.compile(r"([，、；：。！？])")
BAD_HEAD = ("的", "了", "是", "把", "被", "在", "给")


def clauses(text: str) -> list[str]:
    """按标点切分句，保留标点位置（用于原样拼回）。"""
    return SPLIT.split(text)


def repair(text: str, cap: int) -> tuple[str, int]:
    parts = clauses(text)
    removed = 0
    prev_has: dict[str, bool] = {p: False for p in PRON}
    for i, seg in enumerate(parts):
        if i % 2 == 1:                      # 标点段
            continue
        body = seg
        lead = body.lstrip("　 ")
        if lead[:1] and lead[0] in PRON and prev_has[lead[0]] and removed < cap:
            rest = lead[1:].lstrip("　 ")
            if (len(D.hz(rest)) >= 4 and rest[:1] not in BAD_HEAD
                    and not re.match(r"^(们|自己|俩|的)", rest)):
                parts[i] = body[: len(body) - len(lead)] + rest
                removed += 1
                body = parts[i]
        # 更新「本分句是否出现该代词」（含作为宾语出现）
        for p in PRON:
            if p in body:
                prev_has[p] = True
    return "".join(parts), removed


def feats(t: str) -> dict:
    g = lambda k: float(((C.score(t) or {}).get(k) or {}).get("rate", 0) or 0)  # noqa: E731
    ss = K.split_sents(t)
    return {"O3c": K.char_overlap("".join(ss[:20]))["O3c"] if len(ss) >= 20 else K.char_overlap(t)["O3c"],
            "O3": K.rates(t)["O3"], "S1": K.rates(t)["S1"], "C2": g("C2"), "C3": g("C3"),
            "C": D.rates(t)["C"], "Bc": D.rates(t)["Bc"], "ci": ci_rate(t)}


def need(text: str, target: float) -> int:
    """算出这份稿子要删几处句首代词，才能把 ci 拉回 target（闭环，按篇算）。"""
    parts = [s for s in clauses(text) if s.strip()]
    cl = [c for c in parts if D.hz(c)]
    n = len(cl)
    have = sum(1 for c in cl if c.strip()[:1] in PRON)
    want = target / 1000.0 * n
    return max(0, int(round(have - want)))


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--src_dir", default="results/band_pool/v3_balanced")
    ap.add_argument("--out_dir", default="results/band_pool/v3_zero")
    ap.add_argument("--cap", type=int, default=8)
    ap.add_argument("--target", type=float, default=58.3,
                    help="ci 目标（人锚 58.3）；给定后按篇算该删几处，cap 仍作上限")
    a = ap.parse_args()

    src = ROOT / a.src_dir
    out = ROOT / a.out_dir
    out.mkdir(parents=True, exist_ok=True)
    for old in out.glob("*.md"):
        old.unlink()

    before, after, nrem = [], [], 0
    for p in sorted(src.glob("*.md")):
        t = p.read_text(encoding="utf-8-sig")
        k = min(a.cap, max(0, need(t, a.target))) if a.target > 0 else a.cap
        t2, got = repair(t, k)
        nrem += got
        (out / p.name).write_text(t2, encoding="utf-8")
        before.append(feats(t))
        after.append(feats(t2))

    def show(label: str, rows: list[dict]) -> None:
        m = lambda k: st.median([r[k] for r in rows])  # noqa: E731
        print("%-10s O3c %5.1f  O3 %5.0f  S1 %4.1f  C2 %5.0f  C %4.2f  Bc %4.2f  ci %5.1f  C3阳性 %3.0f%%"
              % (label, m("O3c"), m("O3"), m("S1"), m("C2"), m("C"), m("Bc"), m("ci"),
                 100 * sum(1 for r in rows if r["C3"] > 0) / len(rows)))

    print("人锚       O3c  55.9  O3   636  S1 40.0  C2   128  C 1.39  Bc 1.99  ci  58.3  C3阳性  25%")
    show("修前", before)
    show("修后", after)
    print("删掉的句首代词：%d 处（%d 份，平均 %.1f）" % (nrem, len(before), nrem / max(len(before), 1)))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
