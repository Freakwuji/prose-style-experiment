# -*- coding: utf-8 -*-
"""R363：按不同强度删逗号，看三条指标是不是共用「分句数」这一个分母。

用法：python -X utf8 code/comma_thin.py
输出 results/gen_v9/d{0,6,14,24}/，并打印三维曲线 + 结构门。
删法（写死、可复现）：在每个**不含引号**的句子里，把该句的逗号按"均匀间隔"删除，
使每件总共删除 N 个；不删句号/引号，不跨句，删完单句逗号仍 ≤6。
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import apply_plan as A                      # noqa: E402
import multidim as M                        # noqa: E402
import path_check as P                      # noqa: E402

Q = "“”「」"
LEVELS = (0, 6, 14, 24)


def thin(text: str, want: int) -> str:
    paras = [A.split_keep(x) for x in text.split("\n") if x.strip()]
    if want <= 0:
        return text
    # 候选：(段, 句, 逗号位置)
    cands: list[tuple[int, int, int]] = []
    for pp, ps in enumerate(paras):
        for si, s in enumerate(ps):
            if any(c in s for c in Q):
                continue
            for i, ch in enumerate(s):
                if ch == "，" and 4 < i < len(s) - 4:
                    cands.append((pp, si, i))
    if not cands:
        return text
    step = max(1, len(cands) // want)
    picked = cands[::step][:want]
    drop: dict[tuple[int, int], set[int]] = {}
    for pp, si, i in picked:
        drop.setdefault((pp, si), set()).add(i)
    for (pp, si), idxs in drop.items():
        s = paras[pp][si]
        new = "".join(ch for k, ch in enumerate(s) if k not in idxs)
        if new.count("，") <= 6:
            paras[pp][si] = new
    return "\n\n".join("".join(ps) for ps in paras if ps) + "\n"


def main() -> int:
    src = ROOT / "results" / "gen_v9" / "a34a"
    ent = json.loads((src / "entities.json").read_text(encoding="utf-8"))
    P.g.ENT = ent
    corp = json.loads((ROOT / "results" / "corpus_v2.json").read_text(encoding="utf-8"))
    H = [x for it in corp["human"] for x in M.sent_lens(it["text"])]
    paras_h = [len([x for x in it["text"].split("\n") if x.strip()]) for it in corp["human"]]
    base = M.pooled([it["text"] for it in corp["human"]], H, paras_h)

    KEEP = ["clause_per_1000", "punct_dens", "fw_per_clause", "sent_qvd", "sent_mean"]
    print("人类    " + "  ".join("%s=%.4f" % (k, base[k]) for k in KEEP))
    print("%-6s %10s %10s %10s %9s %s" %
          ("臂", "clause/千", "标点密度", "功能词/句", "句长QVD", "门"))
    for n in LEVELS:
        dst = ROOT / "results" / "gen_v9" / ("d%d" % n)
        dst.mkdir(parents=True, exist_ok=True)
        (dst / "entities.json").write_text(
            json.dumps(ent, ensure_ascii=False, indent=1), encoding="utf-8", newline="")
        texts, ok = [], 0
        for f in sorted(src.glob("sc*.md")):
            t = thin(f.read_text(encoding="utf-8"), n)
            (dst / f.name).write_text(t, encoding="utf-8", newline="")
            texts.append(t)
            P.g.ENT = ent                     # multidim.counts 会清空它，每次重置
            if not P.check_one(f.name, t, "A")["fails"]:
                ok += 1
        r = M.pooled(texts, H, paras_h)
        print("%-6s %10.2f %10.4f %10.4f %9.2f %d/6" %
              ("d%d" % n, r["clause_per_1000"], r["punct_dens"],
               r["fw_per_clause"], r["sent_qvd"], ok))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
