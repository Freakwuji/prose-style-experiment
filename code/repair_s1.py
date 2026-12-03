# -*- coding: utf-8 -*-
"""承接词修复：删掉句首多余的「于是／所以／但是／然后／后来／因此／不过」。

背景：`conn2` 骨架（两个开头词）把 O3c 送到 54.9、C 送到 1.3，但 S1 64.5（人锚 40）；
  而 `openfew`（限制开头词的填句规则）会连带把 O3c 削到 41.8（plans/126）。
  所以承接词也只能后处理：直接删除句首那个词，句子本身仍然通顺（中文里承接词多为冗余）。

闭环：像 repair_zero.py 一样按篇算该删几处——S1 是「每千句的承接词数」，
  给定目标 40.0，`need = round(have - target/1000*n_sent)`。

  python -X utf8 code/repair_s1.py --src_dir results/pool_n19/zero60b --out_dir results/pool_n19/s1_60b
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

CONN = K.CONNECT
QUOTE = "「“\"'"


PAD = re.compile(r"^[「“\"'\s]*")


def sentences_with_spans(text: str) -> list[tuple[int, int]]:
    return [(m.start(), m.end()) for m in re.finditer(r"[^。！？]*[。！？]", text)]


def repair(text: str, cap: int) -> tuple[str, int]:
    spans = sentences_with_spans(text)
    removed = 0
    out, cursor = [], 0
    for s, e in spans:
        seg = text[s:e]
        m = PAD.match(seg)
        pad, core = seg[: m.end()], seg[m.end():]
        if removed < cap:
            for c in CONN:
                if core.startswith(c) and len(D.hz(core[len(c):])) >= 8:
                    core = core[len(c):]
                    removed += 1
                    break
        out.append(text[cursor:s] + pad + core)
        cursor = e
    out.append(text[cursor:])
    return "".join(out), removed


def need(text: str, target: float) -> int:
    ss = [s for s in K.split_sents(text) if D.hz(s)]
    have = sum(1 for s in ss if s.strip().lstrip(QUOTE).startswith(CONN))
    mark = K.rates(text).get("S1", 0.0)
    n = len(ss)
    # S1 的量纲是「每千句」，用当前实测反推缺口
    want = target / 1000.0 * n
    return max(0, int(round(have - want))) if mark else 0


def feats(t: str) -> dict:
    g = lambda k: float(((C.score(t) or {}).get(k) or {}).get("rate", 0) or 0)  # noqa: E731
    ss = K.split_sents(t)
    return {"O3c": K.char_overlap("".join(ss[:20]))["O3c"] if len(ss) >= 20 else K.char_overlap(t)["O3c"],
            "O3": K.rates(t)["O3"], "S1": K.rates(t)["S1"], "C2": g("C2"), "C3": g("C3"),
            "C": D.rates(t)["C"], "Bc": D.rates(t)["Bc"], "ci": ci_rate(t)}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--src_dir", required=True)
    ap.add_argument("--out_dir", required=True)
    ap.add_argument("--target", type=float, default=40.0)
    ap.add_argument("--cap", type=int, default=8)
    a = ap.parse_args()

    src = ROOT / a.src_dir
    out = ROOT / a.out_dir
    out.mkdir(parents=True, exist_ok=True)
    for old in out.glob("*.md"):
        old.unlink()

    before, after, nrem = [], [], 0
    for p in sorted(src.glob("*.md")):
        t = p.read_text(encoding="utf-8-sig")
        k = min(a.cap, need(t, a.target))
        t2, got = repair(t, k)
        nrem += got
        (out / p.name).write_text(t2, encoding="utf-8")
        before.append(feats(t))
        after.append(feats(t2))

    def show(label: str, rows: list[dict]) -> None:
        m = lambda k: st.median([r[k] for r in rows])  # noqa: E731
        print("%-8s O3c %5.1f  O3 %5.0f  S1 %5.1f  C2 %5.0f  C %4.2f  Bc %4.2f  ci %5.1f  C3阳性 %3.0f%%"
              % (label, m("O3c"), m("O3"), m("S1"), m("C2"), m("C"), m("Bc"), m("ci"),
                 100 * sum(1 for r in rows if r["C3"] > 0) / len(rows)))

    print("人锚     O3c  55.9  O3   636  S1  40.0  C2   128  C 1.39  Bc 1.99  ci  58.3  C3阳性  25%")
    show("修前", before)
    show("修后", after)
    print("删掉的句首承接词：%d 处（%d 份，平均 %.1f）" % (nrem, len(before), nrem / max(len(before), 1)))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
