# -*- coding: utf-8 -*-
"""R375：门 v2b —— 第 9 条改绝对值（|“−”|/max ≤15%），其余 8 条与 R374 相同。

用法：
  python -X utf8 code/gate_v2b.py --all
  python -X utf8 code/gate_v2b.py --dir pg2
判据写死在 plans/207z27 §一。
"""
from __future__ import annotations

import argparse
import json
import re
import statistics
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import path_check as P                      # noqa: E402

BAND = {
    "cjk": ("汉字数", 1000, 1700),
    "paras": ("段数", 8, 48),
    "para_med": ("段长中位数", 18, 95),
    "dial": ("对话比", 0.00, 0.58),
    "quote": ("引号/千字", 0, 24),
    "dens": ("标点密度", 0, 0.175),
    "max_comma": ("单句最多逗号", 0, 10),
    "clause": ("分句/千字", 70, 132),
    "unpair": ("引号未配率%", 0, 15),
}


def judge(text: str) -> list[str]:
    P.g.ENT = {}
    r = P.check_one("x.md", text, "A", no_ent=True)["report"]
    o = text.count("“")
    c = text.count("”")
    unp = abs(o - c) / max(o, c) * 100 if max(o, c) else 0.0
    vals = {
        "cjk": r["cjk"], "paras": r["paras"],
        "para_med": statistics.median(r["para_lens"]) if r["para_lens"] else 0,
        "dial": r["dial"], "quote": r["quote_per1k"], "dens": r["punct_dens"],
        "max_comma": r["max_comma"], "clause": r["clause_per_1000"], "unpair": unp,
    }
    f = []
    for k, (nm, lo, hi) in BAND.items():
        v = vals[k]
        if not (lo <= v <= hi):
            f.append("%s %.3f ∉ [%s,%s]" % (nm, v, lo, hi))
    return f


def run(name: str, texts: list[str]) -> tuple[int, int, dict]:
    ok, bad = 0, {}
    for t in texts:
        f = judge(t)
        if not f:
            ok += 1
        else:
            for x in f:
                k = x.split(" ")[0]
                bad[k] = bad.get(k, 0) + 1
    n = len(texts)
    print("%-8s %3d/%3d = %5.1f%%   %s" % (name, ok, n, ok / max(1, n) * 100,
                                            " ".join("%s:%d" % kv for kv in sorted(bad.items(),
                                                                                   key=lambda z: -z[1])[:5])))
    return ok, n, bad


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--all", action="store_true")
    ap.add_argument("--dir")
    a = ap.parse_args()
    base = ROOT / "results" / "gen_v9"
    if a.dir:
        run(a.dir, [f.read_text(encoding="utf-8") for f in sorted((base / a.dir).glob("sc*.md"))])
        return 0
    import gate_validity as GV
    corp = json.loads((ROOT / "results" / "corpus_v2.json").read_text(encoding="utf-8"))
    hp = [pc for it in corp["human"] for pc in GV.pieces(it["text"])]
    res = {"HUMAN": run("人类", hp)}
    for d in sorted(p for p in base.iterdir() if p.is_dir()):
        fs = sorted(d.glob("sc*.md"))
        if fs:
            res[d.name] = run(d.name, [f.read_text(encoding="utf-8") for f in fs])
    out = ROOT / "results" / "gate_v2b.json"
    out.write_text(json.dumps({k: {"ok": v[0], "n": v[1], "bad": v[2]} for k, v in res.items()},
                              ensure_ascii=False, indent=1), encoding="utf-8", newline="")
    print("\n→ " + str(out))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
