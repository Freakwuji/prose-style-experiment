# -*- coding: utf-8 -*-
"""b4 的句长耦合诊断：b4 的间隔单位是"句"，句一碎，b4 就被机械抬高。

动机：C2 复现（c2b/c2c）没复现出 8.14，但那两批的句长同时从 25.5 掉到 19–20。
b4 数的是"同一内容 2-gram 相邻两次出现的**句距**"，句长本身就是它的分母来源之一。
这里做四件事：

1. `b4_char`：把间隔单位从"句"换成"汉字"（同一套 2-gram 筛选规则）；
2. 在全部生成批 + 人类/机器语料上算 Pearson(b4, 句长) 给耦合强度，并做残差化；
3. 用 A5 中性改写量两个口径各自的噪声；
4. 用**无混杂的 b4_char** 重判 C2（回访表批 vs 未用回访表的 b2/b3）。

用法：
  python -X utf8 code/b4_char.py
  python -X utf8 code/b4_char.py --json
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

from metrics_v2 import STOP, b4, hz, sents   # noqa: E402
import score_texts as S                      # noqa: E402

R = ROOT / "results"
CJK = re.compile(r"[\u4e00-\u9fff]")
BATCHES = [("b2", R / "gen_v6" / "b2"), ("b3", R / "gen_v6" / "b3"),
           ("c2", R / "gen_v6" / "c2"), ("c2b", R / "gen_v7" / "c2b"),
           ("c2c", R / "gen_v7" / "c2c"), ("c2d", R / "gen_v7" / "c2d"),
           ("c5", R / "gen_v7" / "c5"),
           ("pA", R / "gen_v8" / "pathA"), ("pB", R / "gen_v8" / "pathB")]


def b4_char(t: str) -> dict:
    """同一筛选（内容 2-gram、出现 >=3 次），但间隔按**汉字偏移**计。"""
    ss = sents(t)
    offs, pos = [], 0
    for s in ss:
        idx = t.find(s, pos)
        idx = pos if idx < 0 else idx
        offs.append(hz(t[:idx]))
        pos = idx + len(s)

    grams: dict[str, list] = {}
    for si, s in enumerate(ss):
        seen = set()
        for i in range(len(s) - 1):
            g = s[i:i + 2]
            if len(CJK.findall(g)) < 2 or g in STOP or g in seen:
                continue
            seen.add(g)
            grams.setdefault(g, []).append(offs[si])

    content = {g: v for g, v in grams.items() if len(v) >= 3}
    if not content:
        return {"mean_gap_char": 0.0, "n_tokens": 0}
    gaps = []
    for v in content.values():
        gaps += [v[i + 1] - v[i] for i in range(len(v) - 1)]
    return {"mean_gap_char": st.mean(gaps), "n_tokens": len(content)}


def pearson(xs, ys):
    n = len(xs)
    mx, my = st.mean(xs), st.mean(ys)
    num = sum((x - mx) * (y - my) for x, y in zip(xs, ys))
    dx = sum((x - mx) ** 2 for x in xs) ** 0.5
    dy = sum((y - my) ** 2 for y in ys) ** 0.5
    return num / (dx * dy) if dx and dy else 0.0


def slope(xs, ys):
    mx, my = st.mean(xs), st.mean(ys)
    num = sum((x - mx) * (y - my) for x, y in zip(xs, ys))
    den = sum((x - mx) ** 2 for x in xs)
    return num / den if den else 0.0


def auc(pos, neg):
    """AUC = P(random pos > random neg)，并列计 0.5。"""
    win = 0.0
    for a in pos:
        for b in neg:
            win += 1.0 if a > b else (0.5 if a == b else 0.0)
    return win / (len(pos) * len(neg)) if pos and neg else 0.0


def main() -> int:
    corp = json.loads((R / "corpus_v2.json").read_text(encoding="utf-8"))

    rows = []      # (group, sent, b4, b4_char)
    for key in ("human", "machine"):
        for x in corp[key]:
            sc = S.score(x["text"])
            rows.append((key, sc["sent"], sc["b4"], b4_char(x["text"])["mean_gap_char"]))

    for name, d in BATCHES:
        for p in sorted(x for x in d.glob("s*.md") if x.is_file()):
            t = p.read_text(encoding="utf-8")
            sc = S.score(t)
            rows.append((name, sc["sent"], sc["b4"], b4_char(t)["mean_gap_char"]))

    grp = {}
    for name in ["human", "machine"] + [n for n, _ in BATCHES]:
        rs = [r for r in rows if r[0] == name]
        if rs:
            grp[name] = {"n": len(rs), "sent": st.mean([r[1] for r in rs]),
                         "b4": st.mean([r[2] for r in rs]),
                         "b4_char": st.mean([r[3] for r in rs])}

    print("\n   %-8s %3s %8s %10s %10s" % ("组", "n", "句长", "b4(句距)", "b4_char(字距)"))
    for name in grp:
        g = grp[name]
        print("   %-8s %3d %8.2f %10.3f %10.1f"
              % (name, g["n"], g["sent"], g["b4"], g["b4_char"]))

    xs = [r[1] for r in rows]
    ys = [r[2] for r in rows]
    zs = [r[3] for r in rows]
    gen = [r for r in rows if r[0] not in ("human", "machine")]
    print("\n   全部 %d 篇：Pearson(句长, b4)=%.3f ｜ 斜率 %.3f 句距/字"
          % (len(rows), pearson(xs, ys), slope(xs, ys)))
    print("   生成批 n=%d：Pearson(句长, b4)=%.3f"
          % (len(gen), pearson([r[1] for r in gen], [r[2] for r in gen])))
    print("   Pearson(句长, b4_char)=%.3f  ← 换字距后耦合基本消失"
          % pearson(xs, zs))

    hb = [r[2] for r in rows if r[0] == "human"]
    mb = [r[2] for r in rows if r[0] == "machine"]
    hc = [r[3] for r in rows if r[0] == "human"]
    mc = [r[3] for r in rows if r[0] == "machine"]
    print("   AUC 人 vs 机：b4=%.3f ｜ b4_char=%.3f" % (auc(mb, hb), auc(mc, hc)))

    a0, b0 = st.mean(ys) - slope(xs, ys) * st.mean(xs), slope(xs, ys)
    print("\n   b4 对句长回归：b4 = %.3f + (%.4f) * 句长" % (a0, b0))
    print("   %-8s %10s" % ("组", "b4 残差"))
    for name, g in grp.items():
        rs = [r for r in rows if r[0] == name]
        print("   %-8s %10.3f" % (name, st.mean([r[2] - (a0 + b0 * r[1]) for r in rs])))

    rw = {"a": [], "b": []}
    for p in sorted((R / "rw_var2").glob("*.md")):
        if p.name[0] in rw:
            t = p.read_text(encoding="utf-8")
            rw[p.name[0]].append({"b4": b4(t)["mean_gap"],
                                  "b4_char": b4_char(t)["mean_gap_char"]})
    print("\n   A5 中性改写噪声（同源 3 改写，极差）：")
    noise2 = 0.0
    for k, v in rw.items():
        if len(v) < 2:
            continue
        r1 = max(x["b4"] for x in v) - min(x["b4"] for x in v)
        r2 = max(x["b4_char"] for x in v) - min(x["b4_char"] for x in v)
        noise2 = max(noise2, r2)
        print("     源%s：b4 极差 %.3f ｜ b4_char 极差 %.1f" % (k, r1, r2))

    rev = [n for n in ("c2", "c2b", "c2c", "c2d") if n in grp]
    ctl = [n for n in ("b2", "b3") if n in grp]
    rv = [grp[n]["b4_char"] for n in rev]
    cv = [grp[n]["b4_char"] for n in ctl]
    print("\n   -- b4_char（字距，无句长混杂）重判 C2 --")
    print("   回访表批：%s" % " / ".join("%s %.1f" % (n, grp[n]["b4_char"]) for n in rev))
    print("   批间极差 %.1f（噪声上限 %.1f）→ %s"
          % (max(rv) - min(rv), noise2, "稳定" if max(rv) - min(rv) <= noise2 else "不稳"))
    print("   未用回访表：%s ｜ 人类 %.1f ｜ 机器 %.1f"
          % (" / ".join("%s %.1f" % (n, grp[n]["b4_char"]) for n in ctl),
             grp["human"]["b4_char"], grp["machine"]["b4_char"]))
    # 越低越像人。回访表批全部低于对照批 => 回访表批全都更接近人类。
    revisit_better = max(rv) < min(cv)
    print("   回访表四个批是否全部低于对照批：%s（回访表最大 %.1f vs 对照最小 %.1f）"
          % ("是 → 回访表批全都更接近人类" if revisit_better else "否",
             max(rv), min(cv)))
    print("   与人类距离：回访表 %.1f ｜ 对照 %.1f ｜ 超出噪声 %.1f 倍"
          % (st.mean(rv) - grp["human"]["b4_char"],
             st.mean(cv) - grp["human"]["b4_char"],
             (st.mean(cv) - st.mean(rv)) / noise2))

    if "--json" in sys.argv:
        out = {"groups": grp,
               "pearson_b4_sent": pearson(xs, ys),
               "pearson_b4_sent_gen": pearson([r[1] for r in gen], [r[2] for r in gen]),
               "slope_b4_sent": slope(xs, ys),
               "pearson_b4char_sent": pearson(xs, zs),
               "auc_b4": auc(mb, hb), "auc_b4_char": auc(mc, hc),
               "b4_char_noise": noise2,
               "revisit_max_char": max(rv), "control_min_char": min(cv),
               "revisit_better_than_control": revisit_better,
               "ctrl_minus_revisit_over_noise": (st.mean(cv) - st.mean(rv)) / noise2,
               "rows": [{"group": a, "sent": b, "b4": c, "b4_char": d}
                        for a, b, c, d in rows]}
        p = R / "b4_char.json"
        p.write_text(json.dumps(out, ensure_ascii=False, indent=1),
                     encoding="utf-8", newline="")
        print("\n→ %s" % p)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
