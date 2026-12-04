# -*- coding: utf-8 -*-
"""R371：人类分位带门（arm H）——不用 path_check 的窄带，改用人类 p5-p95。

用法：
  python -X utf8 code/gate_h.py --dir human            # 人类自己（sanity）
  python -X utf8 code/gate_h.py --dir rs5 --arm rs5    # 任一臂
  python -X utf8 code/gate_h.py --all                  # 全部臂 + 人类
判据照 plans/207z19 §一，写死。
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

CJK = re.compile(r"[\u3400-\u4dbf\u4e00-\u9fff]")
BAND = {
    "cjk": (1000, 1700),
    "paras": (10, 45),
    "para_med": (20, 55),
    "dial": (0.00, 0.55),
    "quote": (0, 22),
    "dens": (0, 0.165),
    "max_comma": (0, 9),
    "clause": (0, 128),
}


def judge(text: str) -> list[str]:
    P.g.ENT = {}
    r = P.check_one("x.md", text, "A", no_ent=True)["report"]
    f: list[str] = []
    for key, val in (("cjk", r["cjk"]), ("paras", r["paras"])):
        lo, hi = BAND[key]
        if not (lo <= val <= hi):
            f.append("%s %s ∉ [%s,%s]" % (key, val, lo, hi))
    med = statistics.median(r["para_lens"]) if r["para_lens"] else 0
    if not (BAND["para_med"][0] <= med <= BAND["para_med"][1]):
        f.append("段长中位数 %s ∉ [%d,%d]" % (med, *BAND["para_med"]))
    for key, val in (("dial", r["dial"]), ("quote", r["quote_per1k"]),
                     ("dens", r["punct_dens"]), ("max_comma", r["max_comma"]),
                     ("clause", r["clause_per_1000"])):
        lo, hi = BAND[key]
        if not (lo <= val <= hi):
            f.append("%s %.3f ∉ [%s,%s]" % (key, val, lo, hi))
    return f


def human_pieces() -> list[dict]:
    import gate_validity as GV
    corp = json.loads((ROOT / "results" / "corpus_v2.json").read_text(encoding="utf-8"))
    out = []
    for it in corp["human"]:
        for pc in GV.pieces(it["text"]):
            out.append({"who": it.get("author", "?"), "text": pc})
    return out


def run(name: str, texts: list[str]) -> tuple[int, int, dict]:
    ok, bad = 0, {}
    for t in texts:
        f = judge(t)
        if not f:
            ok += 1
        else:
            for x in f:
                bad[x.split(" ")[0]] = bad.get(x.split(" ")[0], 0) + 1
    print("%-8s %3d/%3d = %5.1f%%   %s" % (name, ok, len(texts), ok / max(1, len(texts)) * 100,
                                            " ".join("%s:%d" % kv for kv in sorted(bad.items(),
                                                                                   key=lambda z: -z[1])[:4])))
    return ok, len(texts), bad


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--all", action="store_true")
    ap.add_argument("--dir")
    a = ap.parse_args()
    base = ROOT / "results" / "gen_v9"
    if a.dir:
        texts = [f.read_text(encoding="utf-8") for f in sorted((base / a.dir).glob("sc*.md"))]
        run(a.dir, texts)
        return 0
    if a.all:
        hp = [p["text"] for p in human_pieces()]
        res = {}
        res["HUMAN"] = run("人类", hp)
        for d in sorted(p for p in base.iterdir() if p.is_dir()):
            fs = sorted(d.glob("sc*.md"))
            if not fs:
                continue
            res[d.name] = run(d.name, [f.read_text(encoding="utf-8") for f in fs])
        out = ROOT / "results" / "gate_h.json"
        out.write_text(json.dumps({k: {"ok": v[0], "n": v[1], "bad": v[2]}
                                   for k, v in res.items()}, ensure_ascii=False, indent=1),
                       encoding="utf-8", newline="")
        print("\n→ " + str(out))
        return 0
    ap.print_help()
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
