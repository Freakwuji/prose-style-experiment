# -*- coding: utf-8 -*-
"""第十五轮五轮（R71–R75）：段落级救 O3long——c18b 的 50% 是不是管线上限。

`plans/124` 说三件套天花板由 O3long 75% 决定（3/12 篇 >824，句对级改不动）。
本批把干预粒度提到**整段**，看这 3 篇是不是段落级的病：

  R71 3 篇高分稿的段落级定位（哪几段最断）
  R72 段落级替换上界（把最断段换成同场景人写段）→ O3long 能否进带
  R73 需要替换几段（每稿）
  R74 全 12 篇的段落级替换上界：四条验收最多能到多少
  R75 交付 plans/125 + 结论（若上界也不高 ⇒ 50% 是管线上限，不再调参）

用法：python -X utf8 code/para_rewrite.py --round all --json
"""
from __future__ import annotations

import json
import random
import re
import statistics as st
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import hard_pack as HP               # noqa: E402
import rewrite_spec as RS            # noqa: E402
import short_merge as SM             # noqa: E402
from cohesion import hz, split_sents  # noqa: E402

SEED = 20261203
OUT = ROOT / "results" / "para_rewrite.json"
ACC = RS.ACC


def quant(v: list[float], p: float) -> float:
    v = sorted(v)
    return v[int(p * (len(v) - 1))]


def check(t: str) -> dict:
    return RS.check(t)


def paras(t: str) -> list[str]:
    return [p.strip() for p in re.split(r"\n\s*\n|\n", t) if len(hz(p)) >= 10]


def para_breaks(t: str) -> list[tuple[int, int]]:
    """每段的断点数（长句对无共同二元组）。"""
    out = []
    for i, p in enumerate(paras(t)):
        ss = split_sents(p)
        n = 0
        for a, b in zip(ss, ss[1:]):
            from cohesion import content as _c, bigrams as _b
            if len(hz(a)) >= 10 and len(hz(b)) >= 10 and not (_b(_c(a)) & _b(_c(b))):
                n += 1
        out.append((i, n))
    return out


def human_paras(n: int = 200) -> list[str]:
    pool = []
    for s in HP.specs()[:60]:
        pool.extend(paras(s["human"]))
    rng = random.Random(SEED)
    rng.shuffle(pool)
    return [p for p in pool if 40 <= len(hz(p)) <= 200][:n]


def swap_worst(t: str, n_swap: int, pool: list[str]) -> str:
    ps = paras(t)
    ranked = sorted(para_breaks(t), key=lambda x: -x[1])
    for j, (pi, _n) in enumerate(ranked[:n_swap]):
        if pi < len(ps) and j < len(pool):
            ps[pi] = pool[j]
    return "\n".join(ps)


def r71(drafts: list[str]) -> dict:
    print("== R71 找不到 O3long 进带的稿：段落级定位")
    rows = [check(t) for t in drafts]
    bad = [i for i, r in enumerate(rows) if not r["o3"]]
    res = {"n_bad": len(bad), "drafts": {}}
    for i in bad:
        pb = para_breaks(drafts[i])
        ranked = sorted(pb, key=lambda x: -x[1])[:3]
        res["drafts"]["稿%02d" % (i + 1)] = {"O3long": rows[i]["O3long"], "n_para": len(pb),
                                            "top_breaks": ranked}
        print("   稿%02d：O3long %d（阈值 %d）｜%d 段｜断点最多的段 %s"
              % (i + 1, rows[i]["O3long"], ACC["o3"], len(pb),
                 "、".join("第%d段(%d)" % (p, n) for p, n in ranked)))
    return res


def r72(drafts: list[str], r71res: dict) -> dict:
    print("\n== R72 段落级替换上界：把最断的段换成同场景人写段")
    pool = human_paras()
    rows = [check(t) for t in drafts]
    bad = [i for i, r in enumerate(rows) if not r["o3"]]
    res = {}
    for i in bad:
        line = "   稿%02d：O3long %d" % (i + 1, rows[i]["O3long"])
        ok = False
        for k in (1, 2, 3):
            t2 = swap_worst(drafts[i], k, pool)
            c = check(t2)
            line += " →换%d段 %d" % (k, c["O3long"])
            res.setdefault("稿%02d" % (i + 1), {})[str(k)] = {"O3long": c["O3long"], "o3_pass": c["o3"]}
            if c["o3"]:
                ok = True
                break
        line += "（%s）" % ("进带" if ok else "仍不进带")
        print(line)
    return res


def r73(drafts: list[str], r72res: dict) -> dict:
    print("\n== R73 需要替换几段")
    needs = {}
    for k, v in r72res.items():
        for n in sorted(v, key=int):
            if v[n]["o3_pass"]:
                needs[k] = int(n)
                break
        else:
            needs[k] = None
    print("   %s" % "、".join("%s=%s" % (k, v) for k, v in needs.items()))
    ok = [v for v in needs.values() if v]
    print("   → %d/%d 篇靠换段能进带；需要换 %s 段"
          % (len(ok), len(needs), sorted(set(ok)) if ok else "—"))
    return {"needs": needs}


def r74(drafts: list[str]) -> dict:
    print("\n== R74 全 12 篇段落级替换上界（k=1/2/3 段）")
    pool = human_paras()
    res = {}
    for k in (1, 2, 3):
        texts = [swap_worst(t, k, pool) for t in drafts]
        rows = [check(t) for t in texts]
        pct = {q: round(100.0 * sum(1 for r in rows if r[q]) / len(rows), 1)
               for q in ("o3", "sp", "delta", "s1", "all")}
        res[str(k)] = pct
        print("   换 %d 段：O3long %.0f%%｜句长 %.0f%%｜Δ %.0f%%｜S1 %.0f%%｜全过 %.0f%%"
              % (k, pct["o3"], pct["sp"], pct["delta"], pct["s1"], pct["all"]))
    return res


def r75(r71res, r72res, r73res, r74res) -> dict:
    print("\n== R75 交付")
    best = max(r74res, key=lambda k: r74res[k]["all"])
    print("   段落级替换上界：最佳换 %s 段，全过 %.0f%%（对照：三件套 50%%）"
          % (best, r74res[best]["all"]))
    ceil = r74res[best]["all"]
    print("   → 结论：%s" % ("段落级也救不动 O3long，c18b 50%% 是当前管线上限" if ceil <= 60
                          else "段落级重写还有空间"))
    return {"best_k": best, "all_pct": ceil, "ceiling": ceil}


def main() -> int:
    ap = __import__("argparse").ArgumentParser()
    ap.add_argument("--round", default="all")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    drafts = HP.c18().get("pool_c18b", [])[:12]
    print("c18b %d 篇\n" % len(drafts))
    cur = json.loads(OUT.read_text(encoding="utf-8")) if OUT.exists() else {}
    r71res = r71(drafts)
    r72res = r72(drafts, r71res)
    r73res = r73(drafts, r72res)
    r74res = r74(drafts)
    r75res = r75(r71res, r72res, r73res, r74res)
    cur.update({"r71": r71res, "r72": r72res, "r73": r73res, "r74": r74res, "r75": r75res,
                "meta": {"seed": SEED, "n_drafts": len(drafts), "acc": ACC}})
    if a.json:
        OUT.write_text(json.dumps(cur, ensure_ascii=False, indent=1), encoding="utf-8", newline="")
        print("\n→ results/para_rewrite.json")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
