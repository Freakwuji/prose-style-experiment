# -*- coding: utf-8 -*-
"""R360 阶段A：把实体最大间隔从 9 收紧到 ≤7（腾余量），只做「句号→逗号」并句。

用法：python -X utf8 code/gap_tighten.py --src results/gen_v9/a34a --dst results/gen_v9/gt7
判据见 plans/207y：G1 maxgap≤7 全件；G2 结构门 6/6；G3 QVD≤2.60；G4 每件合并≤8；G5 汉字数不变。
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import apply_plan as A                      # noqa: E402
import path_check as P                      # noqa: E402

TARGET = 7
Q = "“”「」"


def flat_of(paras: list[list[str]]) -> list[str]:
    return [s for ps in paras for s in ps]


def gaps(flat: list[str], pats: list[str]) -> tuple[int, list[int]]:
    h = [i for i, s in enumerate(flat) if any(p in s for p in pats)]
    if len(h) < 2:
        return 0, h
    return max(b - a for a, b in zip(h, h[1:])), h


def tighten(text: str, ent: dict[str, list[str]], max_merges: int = 8) -> tuple[str, int]:
    paras = [A.split_keep(x) for x in text.split("\n") if x.strip()]
    merged = 0
    for _ in range(max_merges * 3):
        flat = flat_of(paras)
        worst, wpats, wgap = 0, None, None
        for name, aliases in ent.items():
            pats = [name] + list(aliases)
            g, h = gaps(flat, pats)
            if g > worst:
                worst, wpats, wgap = g, pats, h
        if worst <= TARGET or not wgap:
            break
        # 在最大间隔的那一对提及句之间，找最短的可并句对
        pi = pj = -1
        for i, (a, b) in enumerate(zip(wgap, wgap[1:])):
            if b - a == worst:
                pi, pj = a, b
                break
        best = None
        flat_pos = 0
        for pp, ps in enumerate(paras):
            for si in range(len(ps)):
                gidx = flat_pos + si
                if pi <= gidx < pj:                      # 落在间隔内（不含两端提及句）
                    if si + 1 < len(ps):
                        sa, sb = ps[si], ps[si + 1]
                        plain = (not any(c in sa + sb for c in Q)
                                 and sa.rstrip().endswith("。"))
                        both_q = (len(sa) > 1 and len(sb) > 1
                                  and sa.rstrip()[-1] in "」”" and sb[0] in "「“")
                        if plain or both_q:
                            joined = (sa.rstrip()[:-1] + "，" + sb) if plain else \
                                     (sa.rstrip()[:-1] + "，" + sb[1:])
                            if joined.count("，") <= 6 and A.n(joined) <= 80:
                                c = A.n(sa) + A.n(sb)
                                if best is None or c < best[3]:
                                    best = (pp, si, sa, c, sb, plain)
            flat_pos += len(ps)
        if not best:
            break
        pp, si, sa, _c, sb, plain = best
        paras[pp][si:si + 2] = [sa.rstrip()[:-1] + "，" + (sb if plain else sb[1:])]
        merged += 1
    out = "\n\n".join("".join(ps) for ps in paras if ps) + "\n"
    return out, merged


def main() -> int:
    def _p(flag: str, default: str) -> Path:
        if flag not in sys.argv:
            return ROOT / "results" / "gen_v9" / default
        raw = Path(sys.argv[sys.argv.index(flag) + 1])
        return raw if raw.is_absolute() else ROOT / raw

    src = _p("--src", "a34a")
    dst = _p("--dst", "gt7")
    dst.mkdir(parents=True, exist_ok=True)
    ent_all = json.loads((src / "entities.json").read_text(encoding="utf-8"))
    (dst / "entities.json").write_text(
        json.dumps(ent_all, ensure_ascii=False, indent=1), encoding="utf-8", newline="")
    P.g.ENT = ent_all

    print("%-6s %6s %6s %6s %6s %5s %s" % ("件", "汉字", "句数", "前gap", "后gap", "并句", "结构门"))
    for f in sorted(src.glob("sc*.md")):
        t = f.read_text(encoding="utf-8")
        ent = ent_all.get(f.name, {})
        flat0 = [s for p in t.split("\n") if p.strip() for s in A.split_keep(p)]
        g0 = max((gaps(flat0, [k] + list(v))[0] for k, v in ent.items()), default=0)
        out, n_merge = tighten(t, ent)
        flat1 = [s for p in out.split("\n") if p.strip() for s in A.split_keep(p)]
        g1 = max((gaps(flat1, [k] + list(v))[0] for k, v in ent.items()), default=0)
        (dst / f.name).write_text(out, encoding="utf-8", newline="")
        r = P.check_one(f.name, out, "A")
        oks = "PASS" if not r["fails"] else "FAIL:" + "；".join(r["fails"][:2])
        print("%-6s %6d %6d %6d %6d %5d %s" %
              (f.stem, A.n(out), len(flat1), g0, g1, n_merge, oks))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
