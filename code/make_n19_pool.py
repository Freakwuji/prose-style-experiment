# -*- coding: utf-8 -*-
"""T29 第一步：把 N19 的 40 份稿子入库（+ 逐份分数），并把两段「没被人评读过的」人锚落地。

来源：流水线成品（bc_sent43 / bc_sent44 里 C3=0 的稿子，共 38 份）+ 补 2 份 bc_sent46（同样 C3=0）。
成品率标注在 scores 里（80 份进、40 份出）。

人锚：从 h_band 三位作者（何夕/王晋康/韩松）抽两段，与 h6/h7 用过的 s1–s4（刘慈欣）不重叠。

输出：
  results/n19_pool/n19_XX.md        40 份
  results/n19_pool_scores.json      逐份八项 + 流水线元信息
  evals/blind/r7/src/h1.txt h2.txt  两段人锚（给 make_h7_spec 用）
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

import cohesion as K          # noqa: E402
import cue_detect as C        # noqa: E402
import defect_axes as D       # noqa: E402
import h_band as HB           # noqa: E402
from make_h7_spec import clip, n_cjk   # noqa: E402
from build_pool_specs import human_anchors  # noqa: E402

OUT = ROOT / "results" / "n19_pool"
ANCH = ROOT / "evals" / "blind" / "r7" / "src"


def feats(t: str) -> dict:
    ss = K.split_sents(t)
    o3c = K.char_overlap("".join(ss[:20]))["O3c"] if len(ss) >= 20 else K.char_overlap(t)["O3c"]
    r = K.rates(t)
    g = lambda k: float((C.score(t) or {}).get(k, {}).get("rate", 0) or 0)
    dr = D.rates(t)
    return {"n_cjk": len(re.findall(r"[\u4e00-\u9fff]", t)), "O3c": round(o3c, 1),
            "O3": round(r["O3"], 1), "S1": round(r["S1"], 2),
            "C3": round(g("C3"), 1), "C2": round(g("C2"), 1),
            "C6": round(g("C6"), 1), "C": round(dr["C"], 2), "Bc": round(dr["Bc"], 2)}


def clean(t: str) -> str:
    t = re.sub(r"^\s*#.*$", "", t, flags=re.M)
    return "\n\n".join(p.strip() for p in t.split("\n\n") if p.strip())


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    ANCH.mkdir(parents=True, exist_ok=True)

    picked: list[tuple[str, str]] = []
    for tag in ("bc_sent43", "bc_sent44", "bc_sent46"):
        lim = 40 if tag == "bc_sent46" else 40
        for f in sorted((ROOT / "results" / "pool_n19" / tag).glob("s*c*.md")):
            if len(picked) >= 40:
                break
            t = clean(f.read_text(encoding="utf-8-sig"))
            if feats(t)["C3"] > 0:
                continue
            if tag == "bc_sent46" and len(picked) < 38:
                continue                      # bc_sent46 只补最后 2 份，优先用 43/44
            picked.append((tag + "/" + f.name, t))

    rows, texts = [], []
    for i, (src, t) in enumerate(picked, 1):
        name = "n19_%02d.md" % i
        (OUT / name).write_text(t, encoding="utf-8")
        rows.append({"file": name, "src": src, **feats(t)})
        texts.append(t)

    med = {k: round(st.median([r[k] for r in rows]), 2)
           for k in ("O3c", "O3", "S1", "C3", "C2", "C6", "C", "Bc")}
    meta = {"n": len(rows), "pipeline": "holdobj 配置 → 整句两遍法修 Bc → 丢 C3≠0",
            "from_pool": 80, "yield": round(len(rows) / 80.0, 3),
            "median": med, "rows": rows}
    (ROOT / "results" / "n19_pool_scores.json").write_text(
        json.dumps(meta, ensure_ascii=False, indent=1), encoding="utf-8")

    anchors = [a for a in human_anchors(60) if n_cjk(a) >= 600]
    for i, a in enumerate(anchors[2:4], 1):      # 跳过前两段，降低与旧题撞车概率
        (ANCH / ("h%d.txt" % i)).write_text(clip(a, 680), encoding="utf-8")

    print("入库 %d 份 → %s" % (len(rows), OUT.relative_to(ROOT)))
    print("中位：" + "  ".join("%s %s" % (k, v) for k, v in med.items()))
    print("成品率 %.1f%%（%d/80）" % (100 * meta["yield"], len(rows)))
    print("人锚 → evals/blind/r7/src/h1.txt h2.txt（%d / %d 汉字）"
          % (n_cjk((ANCH / "h1.txt").read_text(encoding="utf-8")),
             n_cjk((ANCH / "h2.txt").read_text(encoding="utf-8"))))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
