# -*- coding: utf-8 -*-
"""三把锁校验器（R362 遗留）：把"句数/引号/逗号/强调/密度/汉字"逐件对底本断言。

agent 只负责"改哪一处"，**计数一律由本脚本裁决**，agent 的自报只作参考。

用法：
  python -X utf8 code/lock_check.py --base a34a --dir lk
  python -X utf8 code/lock_check.py --base a34a --dir ga3 --json
判据（默认）：
  句数 == 底本；引号对数 == 底本；汉字逐字相同；标点密度 <= 0.135；单句逗号 <= 6；
  强调标点（！？…—）在 [6,8]/千字；逗号数与底本之差 = --expect-comma-delta（默认不检查）
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import path_check as P                      # noqa: E402

CJK = re.compile(r"[\u3400-\u4dbf\u4e00-\u9fff]")
EMPH = ("！", "？", "…", "—")
TERM = re.compile(r"[^。！？…\n]+[。！？…]*")


def stats(t: str) -> dict:
    cjk = len(CJK.findall(t))
    commas = t.count("，")
    emph = sum(t.count(x) for x in EMPH)
    quotes = t.count("“") + t.count("「")
    sents = len([s for s in TERM.findall(t) if CJK.findall(s)])
    punct = len(re.findall(r"[，。？！；：、“”「」…—]", t))
    longest = max((s.count("，") for s in TERM.findall(t)), default=0)
    return {"cjk": cjk, "commas": commas, "emph": emph, "emph_k": emph / max(1, cjk) * 1000,
            "quotes": quotes, "sents": sents, "dens": punct / max(1, cjk),
            "max_comma": longest,
            "cjk_str": "".join(CJK.findall(t))}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", required=True)
    ap.add_argument("--dir", required=True)
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--expect-comma-delta", type=int, default=None)
    a = ap.parse_args()

    base = ROOT / "results" / "gen_v9" / a.base
    tgt = ROOT / "results" / "gen_v9" / a.dir
    ent = json.loads((base / "entities.json").read_text(encoding="utf-8"))

    rows, fails_all = [], []
    print("%-5s %6s %6s %6s %8s %8s %7s %6s %s" %
          ("件", "句差", "引号差", "逗号差", "强调/千", "密度", "单句逗", "门", "汉字"))
    for f in sorted(tgt.glob("sc*.md")):
        b = base / f.name
        if not b.exists():
            continue
        sb = stats(b.read_text(encoding="utf-8"))
        st = stats(f.read_text(encoding="utf-8"))
        P.g.ENT = ent
        gate = P.check_one(f.name, f.read_text(encoding="utf-8"), "A")
        fails = []
        if st["sents"] != sb["sents"]:
            fails.append("句数 %d≠%d" % (st["sents"], sb["sents"]))
        if st["quotes"] != sb["quotes"]:
            fails.append("引号 %d≠%d" % (st["quotes"], sb["quotes"]))
        if st["cjk_str"] != sb["cjk_str"]:
            fails.append("汉字不同")
        if st["dens"] > 0.135:
            fails.append("密度%.4f>0.135" % st["dens"])
        if st["max_comma"] > 6:
            fails.append("单句逗号%d>6" % st["max_comma"])
        if not (6.0 <= st["emph_k"] <= 8.0):
            fails.append("强调%.2f∉[6,8]" % st["emph_k"])
        if a.expect_comma_delta is not None:
            d = st["commas"] - sb["commas"]
            if d != a.expect_comma_delta:
                fails.append("逗号差%d≠%d" % (d, a.expect_comma_delta))
        if gate["fails"]:
            fails.append("门:" + "；".join(gate["fails"][:2]))
        rows.append({"piece": f.stem, "sents": st["sents"], "sents_base": sb["sents"],
                     "quotes": st["quotes"], "quotes_base": sb["quotes"],
                     "commas_delta": st["commas"] - sb["commas"],
                     "emph_k": round(st["emph_k"], 2), "dens": round(st["dens"], 4),
                     "max_comma": st["max_comma"], "gate_ok": not gate["fails"],
                     "cjk_same": st["cjk_str"] == sb["cjk_str"], "fails": fails})
        print("%-5s %6d %6d %6d %8.2f %8.4f %7d %6s %s%s" %
              (f.stem, st["sents"] - sb["sents"], st["quotes"] - sb["quotes"],
               st["commas"] - sb["commas"], st["emph_k"], st["dens"], st["max_comma"],
               "OK" if not gate["fails"] else "FAIL",
               "同" if st["cjk_str"] == sb["cjk_str"] else "异",
               "" if not fails else "  ✗ " + "｜".join(fails)))
        if fails:
            fails_all.append(f.stem)
    print("\n全过 %d/%d 件%s" % (len(rows) - len(fails_all), len(rows),
                                 "" if not fails_all else "；未过：" + ",".join(fails_all)))
    if a.json:
        out = ROOT / "results" / ("lock_%s.json" % a.dir)
        out.write_text(json.dumps(rows, ensure_ascii=False, indent=1), encoding="utf-8", newline="")
        print("→ " + str(out))
    return 0 if not fails_all else 1


if __name__ == "__main__":
    raise SystemExit(main())
