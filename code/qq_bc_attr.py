# -*- coding: utf-8 -*-
"""`plans/982` G2：**`Bc`（无主语小句）归因** + 臂级 meta 分组找「已知能压低 Bc 的操作」（0 calls）。

`Bc` 定义（`code/defect_axes.py::detect`）：句长 >8 汉字时按 `，、；` 切小句，
小句长 2–15 汉字、前 10 字无主语（`SUBJ` 无匹配）、且 **首字 ∈ `VERBS_B`** 或 **以 了/满/完/掉 结尾**
⇒ 记一次 `Bc`。`band_twoside.feat` 取的是**每千汉字密度**。

本工具回答三件事：
  ① `Bc` 命中按**标记类型**拆（V＝动词开头 / E＝了满完掉结尾 / V∩E＝两者都中）——人类与 AI 各占多少；
  ② 逐**臂**算 `Bc` 每千字中位，再按 `meta`（`fill` / `skel` / `scene_file`）分组，
     看**哪类既有操作把 Bc 压下来了**（不新增任何生成）；
  ③ 单核 `s4` 族（`plans/976` 记录 Bc 出带率最坏 89.0%）。

    python -X utf8 code/qq_bc_attr.py
输出 `results/qq_bc_attr.json`。只读、0 calls。
"""
from __future__ import annotations

import glob
import json
import os
import re
import statistics as st
import sys
from collections import Counter

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import defect_axes as D              # noqa: E402

OUT = os.path.join(ROOT, "results", "qq_bc_attr.json")
HUMAN_ARM = os.path.join(ROOT, "results", "pool_n19", "a_human_pub_3a")
AI_ROOT = os.path.join(ROOT, "results", "pool_n19")
END = ("了", "满", "完", "掉")


def doc_stat(text):
    r = D.detect(text)
    n_hz = max(r["hanzi"], 1)
    types = Counter()
    for hc in r["hit"]["Bc"]:
        v = bool(hc) and hc[0] in D.VERBS_B
        e = bool(hc) and hc.endswith(END)
        types["V∩E" if (v and e) else ("V" if v else ("E" if e else "其他"))] += 1
    return {"n": r["n"]["Bc"], "cjk": n_hz, "types": types,
            "rate": 1000.0 * r["n"]["Bc"] / n_hz}


def agg(rows, label):
    N = max(len(rows), 1)
    tot = Counter()
    for r in rows:
        tot.update(r["types"])
    hits = sum(tot.values()) or 1
    rates = [r["rate"] for r in rows]
    zero = sum(1 for r in rows if r["n"] == 0)
    out = {"n_docs": len(rows),
           "bc_zero_pct": round(100.0 * zero / N, 1),
           "bc_per_1k_mean": round(st.fmean(rates), 2),
           "bc_per_1k_median": round(st.median(rates), 2),
           "type_share": {k: round(100.0 * v / hits, 1) for k, v in sorted(tot.items())},
           "type_per_1k": {k: round(1000.0 * v / max(sum(r["cjk"] for r in rows), 1), 3)
                           for k, v in sorted(tot.items())}}
    print("%-6s n=%5d ｜ Bc=0 %5.1f%% ｜ 每千字 均值 %.2f 中位 %.2f ｜ 类型占比 %s"
          % (label, out["n_docs"], out["bc_zero_pct"], out["bc_per_1k_mean"],
             out["bc_per_1k_median"], out["type_share"]))
    print("       类型密度（每千字）%s" % out["type_per_1k"])
    return out


def main() -> int:
    hum = [dict(doc_stat(open(p, encoding="utf-8-sig").read()))
           for p in sorted(glob.glob(os.path.join(HUMAN_ARM, "s1c*.md")))]

    feat = json.load(open(os.path.join(ROOT, "results", "qa_arm_features.json"), encoding="utf-8"))
    F = feat["fields"]
    iBc, iLen = F.index("Bc"), F.index("len")

    arms, arm_rows = {}, {}
    for name in sorted(feat["arms"]):
        d = os.path.join(AI_ROOT, name)
        if not os.path.isdir(d):
            continue
        rows = [dict(doc_stat(open(p, encoding="utf-8-sig").read()))
                for p in sorted(glob.glob(os.path.join(d, "s*c*.md")))]
        if rows:
            arms[name] = rows
            arm_rows[name] = [dict(zip(F, r)) for r in feat["arms"][name]["rows"]]
    allai = [r for v in arms.values() for r in v]
    print("人类 %d 篇 ｜ AI %d 臂 %d 篇\n" % (len(hum), len(arms), len(allai)))

    H = agg(hum, "人类")
    A = agg(allai, "AI")
    d_all = round(A["bc_per_1k_mean"] - H["bc_per_1k_mean"], 2)
    print("\n① 密度差：AI %.2f − 人类 %.2f = %+.2f /千字" % (A["bc_per_1k_mean"], H["bc_per_1k_mean"], d_all))
    print("   按类型拆（每千字差）：%s" %
          {k: round(A["type_per_1k"].get(k, 0) - H["type_per_1k"].get(k, 0), 3)
           for k in ("V", "E", "V∩E", "其他")})

    # ── ② 臂级 + meta 分组 ───────────────────────────────────────
    print("\n② 臂级 Bc 中位（每千字）与 meta 分组")
    rows = []
    for name, v in arms.items():
        meta = feat["arms"][name].get("meta") or {}
        rows.append({"arm": name, "n": len(v),
                     "bc_median": round(st.median([r["rate"] for r in v]), 2),
                     "bc_mean": round(st.fmean([r["rate"] for r in v]), 2),
                     "meta": meta})
    rows.sort(key=lambda r: r["bc_median"])
    print("  最低 6 臂：%s" % "｜".join("%s %.2f" % (r["arm"], r["bc_median"]) for r in rows[:6]))
    print("  最高 6 臂：%s" % "｜".join("%s %.2f" % (r["arm"], r["bc_median"]) for r in rows[-6:]))

    # fill 是逗号串 ⇒ 做「标志位级」对比：含该标志的臂 vs 不含该标志的臂
    flags = {}
    for r in rows:
        f = (r["meta"] or {}).get("fill") or ""
        for t in [x.strip() for x in f.split(",") if x.strip()]:
            flags.setdefault(t, {"yes": [], "no": []})
            flags[t]["yes"].append(r["bc_median"])
    for r in rows:
        f = (r["meta"] or {}).get("fill") or ""
        toks = {x.strip() for x in f.split(",") if x.strip()}
        for t in flags:
            if t not in toks:
                flags[t]["no"].append(r["bc_median"])
    table = []
    for t, v in flags.items():
        if len(v["yes"]) < 3 or len(v["no"]) < 3:
            continue
        my, mn = st.median(v["yes"]), st.median(v["no"])
        table.append({"flag": t, "n_yes": len(v["yes"]), "n_no": len(v["no"]),
                      "median_with": round(my, 2), "median_without": round(mn, 2),
                      "delta": round(my - mn, 2)})
    table.sort(key=lambda r: r["delta"])
    groups = {"flags": table}
    print("  fill 标志位级（含 vs 不含，Bc 中位/千字）：")
    for r in table:
        print("    %-14s 含 %2d 臂 %.2f ｜ 不含 %2d 臂 %.2f ｜ Δ %+.2f"
              % (r["flag"], r["n_yes"], r["median_with"], r["n_no"], r["median_without"], r["delta"]))
    sk = {}
    for r in rows:
        v = (r["meta"] or {}).get("skel")
        if v is not None:
            sk.setdefault(str(v), []).append(r["bc_median"])
    groups["skel"] = {k: {"n_arms": len(v), "bc_median_of_medians": round(st.median(v), 2)}
                      for k, v in sorted(sk.items())}
    print("  by skel：%s" % {k: v["bc_median_of_medians"] for k, v in groups["skel"].items()})

    # ── ③ s4 族 ──────────────────────────────────────────────────
    print("\n③ 题面族（按臂名 _sN_）")
    fam = {}
    for name, v in arms.items():
        m = re.search(r"_(s[1-4])(?:_|$)", name)
        if m:
            fam.setdefault(m.group(1), []).extend(v)
    famres = {}
    for k in sorted(fam):
        sub = fam[k]
        z = 100.0 * sum(1 for r in sub if r["n"] == 0) / len(sub)
        med = st.median([r["rate"] for r in sub])
        famres[k] = {"n": len(sub), "bc_zero_pct": round(z, 1), "bc_median": round(med, 2)}
        print("  %s n=%4d ｜ Bc=0 %5.1f%% ｜ 中位 %.2f/千字" % (k, len(sub), z, med))

    res = {"schema": "qq_bc_attr/1",
           "note": "G2（plans/982）：Bc 按标记类型归因 + 臂 meta 分组。只读，不改规则。",
           "def": "defect_axes.detect：句长>8 时按 ，、； 切小句，无主语且(首字∈VERBS_B 或 以 了/满/完/掉 结尾) ⇒ Bc；feat 取每千字密度",
           "human": H, "ai": A,
           "diff_per_1k": d_all,
           "arms": rows, "meta_groups": groups, "families": famres}
    with open(OUT, "w", encoding="utf-8") as fh:
        fh.write(json.dumps(res, ensure_ascii=False, indent=1) + "\n")
    print("\n✔ 已写", OUT)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
