# -*- coding: utf-8 -*-
"""回访间隔的两种口径：**句距**（现行门）vs **字距**。

动机（`plans/207f` §五、§5.1）：现行 `path_check` 用"相邻两次提到相隔 ≤9 句"。
但"几句话"本身是标点决策——同一段正文只把句号变多（48→54 句），
门就从全达标变成全超限（实测 `results/mech_disp` 1/6 PASS）。
所以必须回答：**历史上被判 FAIL 的件，在字距口径下还 FAIL 吗？**

本脚本对每个臂逐件算两种口径的最大间隔，并给出在"9 句 ≈ 225 字"等价阈值下的翻转清单。
**只读，不改任何门。**

用法：
  python -X utf8 code/gap_mode.py
  python -X utf8 code/gap_mode.py --arm gen_v9/q --json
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

from metrics_v2 import sents                     # noqa: E402

R = ROOT / "results"
SENT_MAX = 9
CHAR_MAX = 225          # 9 句 × 25.6 字/句（人类均长）
CJK = re.compile(r"[\u4e00-\u9fff]")


def flat_with_spans(text: str) -> tuple[str, list[tuple[int, int]]]:
    flat = text.replace("\n", "")
    spans, pos = [], 0
    for s in sents(text):
        idx = flat.find(s, pos)
        if idx < 0:
            idx = pos
        spans.append((idx, idx + len(s)))
        pos = idx + len(s)
    return flat, spans


def measure(text: str, ent: dict) -> dict:
    flat, spans = flat_with_spans(text)
    out = {}
    for name, pats in ent.items():
        sent_hits, char_hits = [], []
        for p in pats:
            for m in re.finditer(re.escape(p), flat):
                si = next((i for i, (a, b) in enumerate(spans) if a <= m.start() < b), None)
                if si is not None and si not in sent_hits:
                    sent_hits.append(si)
                char_hits.append(m.start())
        sent_hits.sort()
        char_hits.sort()
        if not sent_hits:
            continue
        sg = [b - a for a, b in zip(sent_hits, sent_hits[1:])]
        cg = [b - a for a, b in zip(char_hits, char_hits[1:])]
        out[name] = {
            "hits": len(sent_hits),
            "sent_max": max(sg) if sg else 1,
            "char_max": max(cg) if cg else 1,
            "sent_tail": len(spans) - 1 - sent_hits[-1],
            "char_tail": len(flat) - char_hits[-1],
        }
    return out


def verdict(m: dict) -> tuple[bool, bool]:
    """返回 (句距口径过不过, 字距口径过不过)"""
    ok_s = all(v["hits"] >= 3 and v["sent_max"] <= SENT_MAX and v["sent_tail"] <= SENT_MAX
               for v in m.values())
    ok_c = all(v["hits"] >= 3 and v["char_max"] <= CHAR_MAX and v["char_tail"] <= 6 * CHAR_MAX
               for v in m.values())
    return ok_s, ok_c


def main() -> int:
    only = sys.argv[sys.argv.index("--arm") + 1] if "--arm" in sys.argv else None
    dirs = []
    if only:
        dirs = [(only, R / only)]
    else:
        for base in ("gen_v6", "gen_v7", "gen_v8", "gen_v9"):
            d0 = R / base
            if not d0.exists():
                continue
            for d in sorted(d0.iterdir()):
                if d.is_dir() and (d / "entities.json").exists():
                    dirs.append(("%s/%s" % (base, d.name), d))

    print("%-18s %5s %9s %9s %7s %7s %6s" %
          ("臂", "件", "句距max", "字距max", "句距过", "字距过", "翻转"))
    rows = []
    for name, d in dirs:
        ent = json.loads((d / "entities.json").read_text(encoding="utf-8"))
        smax, cmax, nso, nco = [], [], 0, 0
        flips = []
        files = [p for p in sorted(d.glob("*.md"))]
        for p in files:
            m = measure(p.read_text(encoding="utf-8"), ent)
            if not m:
                continue
            smax.append(max(v["sent_max"] for v in m.values()))
            cmax.append(max(v["char_max"] for v in m.values()))
            a, b = verdict(m)
            nso += a
            nco += b
            if a != b:
                flips.append("%s(%s)" % (p.stem, "句FAIL→字PASS" if b else "句PASS→字FAIL"))
        if not smax:
            continue
        rows.append((name, len(files), st.mean(smax), st.mean(cmax), nso, nco, flips))
        print("%-18s %5d %9.1f %9.0f %7d %7d %6d  %s"
              % (name, len(files), st.mean(smax), st.mean(cmax), nso, nco,
                 len(flips), " ".join(flips[:4])))

    tot_flip = sum(len(r[6]) for r in rows)
    print("\n合计翻转 %d 件（句距口径 vs 字距口径，阈值 9 句 / %d 字）"
          % (tot_flip, CHAR_MAX))
    print("字距口径下仍不过的臂：%s"
          % ", ".join(r[0] for r in rows if r[5] < r[1]) or "无")

    if "--json" in sys.argv:
        p = R / "gap_mode.json"
        p.write_text(json.dumps([
            {"arm": r[0], "n": r[1], "sent_max": r[2], "char_max": r[3],
             "pass_sent": r[4], "pass_char": r[5], "flips": r[6]} for r in rows],
            ensure_ascii=False, indent=1), encoding="utf-8", newline="")
        print("→ %s" % p)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
