# -*- coding: utf-8 -*-
"""复盘审计：把已经写进计划书的结论重新验一遍，能推翻的就推翻。

审计五项：
A. mix_dose 的场景标签是合成的（人写侧无场景），R2 打印「同场景」但供体句池是全局的
   → 用**真场景**（hard_pack.specs）重算 p=0.3/0.5，看结论动不动
B. 所有 AUC 都是 n=40 的点估计，没给区间 → bootstrap 95% CI，标出哪些结论在噪声内
C. R6「组合无增量」是 0.03 的差 → 配对 bootstrap 直接检验差分
D. R5 的功效反推用的是插入口径 AUC（.90/.75），交付题包用的是等长替换（.81-.87/.70-.75）
   → 用交付题包的实测 AUC 重算所需组数
E. 题包泄露/复用：40 组里人写底稿与主池 src_item 的重叠、跨组重复
"""
from __future__ import annotations

import json
import random
import statistics as st
import sys
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import hard_pack as HP                      # noqa: E402
import mix_dose as M                        # noqa: E402
from cohesion import hz, split_sents        # noqa: E402

SEED = 20261203


def auc(pos, neg) -> float:
    return M.auc(pos, neg)


def boot_ci(pos, neg, rng, reps: int = 2000, paired_diff=None) -> tuple:
    """bootstrap 95% CI（按配对重采样）；paired_diff 给出时可对差分做区间。"""
    n = len(pos)
    vals, diffs = [], []
    for _ in range(reps):
        idx = [rng.randrange(n) for _ in range(n)]
        p = [pos[i] for i in idx]
        q = [neg[i] for i in idx]
        vals.append(auc(p, q))
        if paired_diff is not None:
            diffs.append(paired_diff(idx, p, q))
    vals.sort()
    lo, hi = vals[int(0.025 * reps)], vals[int(0.975 * reps)]
    out = {"auc": round(auc(pos, neg), 3), "ci": [round(lo, 3), round(hi, 3)]}
    if diffs:
        diffs.sort()
        out["diff_ci"] = [round(diffs[int(0.025 * reps)], 3), round(diffs[int(0.975 * reps)], 3)]
        out["diff_median"] = round(st.median(diffs), 3)
    return out


def main() -> None:
    rng = random.Random(SEED)
    sp = HP.specs()
    # —— 真场景的人写底稿（每场景最多 8 段，共 40）——
    by = defaultdict(list)
    seen = Counter(s["human"] for s in sp)
    used = set()
    for s in sorted(sp, key=lambda x: seen[x["human"]]):
        if s["human"] in used or len(by[s["scene"]]) >= 8:
            continue
        used.add(s["human"])
        by[s["scene"]].append(s)
    bases = [x for v in by.values() for x in v]
    donors = defaultdict(list)
    for s in sp:
        for x in split_sents(s["machine"]):
            if 8 <= len(hz(x)) <= 60 and "「" not in x:
                donors[s["scene"]].append(x)
    print("A. 真场景底稿 %d 段（%d 个场景）" % (len(bases), len(by)))

    clean = [M.instruments(b["human"]) for b in bases]
    ori = M.orient(clean, [M.instruments(m["text"]) for m in M.machine_texts(M.scene_of_id())[:100]])
    print("   方向：%s" % " ".join("%s%+d" % (k, v) for k, v in sorted(ori.items())))

    print("\nA/B. 真场景供体句 vs 全局供体句（O3long AUC，95%% CI，n=%d）" % len(bases))
    res = {}
    for p in (0.3, 0.5):
        row = {}
        for tag, donor_mode in (("同场景", "scene"), ("全局", "all")):
            rng2 = random.Random(SEED + 91 + int(p * 100))
            allD = [x for v in donors.values() for x in v]
            mixed = []
            for b in bases:
                d = donors[b["scene"]] if donor_mode == "scene" else allD
                mixed.append(M.insert_sentences(b["human"], max(1, int(round(p * len(split_sents(b["human"]))))),
                                                d, rng2))
            ms = [M.instruments(t) for t in mixed]
            pos = [r["O3long"] * ori["O3long"] for r in ms]
            neg = [r["O3long"] * ori["O3long"] for r in clean]
            row[tag] = boot_ci(pos, neg, random.Random(SEED + 3))
            res["p%.1f_%s" % (p, tag)] = row[tag]
            print("   p=%.1f %-4s A3long? AUC %.3f  CI [%.3f, %.3f]"
                  % (p, tag, row[tag]["auc"], row[tag]["ci"][0], row[tag]["ci"][1]))
    d = res["p0.5_同场景"]["auc"] - res["p0.5_全局"]["auc"]
    print("   → 同场景 - 全局 差 %+.3f（结论：%s）" % (d, "场景匹配几乎无影响" if abs(d) < 0.06 else "有影响"))

    print("\nC. R6 组合 vs 最佳单体的配对 bootstrap（p=0.3，真场景）")
    z = M._zscores(clean, ori)
    rng3 = random.Random(SEED + 5)
    mixed = [M.insert_sentences(b["human"], max(1, int(round(0.3 * len(split_sents(b["human"]))))),
                                donors[b["scene"]], rng3) for b in bases]
    ms = [M.instruments(t) for t in mixed]
    cn, cm = M.composite(clean, z, ori), M.composite(ms, z, ori)
    posC = [c * 1 for c in cm]
    negC = [c for c in cn]

    def diff(idx, _p, _q):
        mm = auc([cm[i] for i in idx], [cn[i] for i in idx])
        ss = auc([ms[i]["O3long"] * ori["O3long"] for i in idx],
                 [clean[i]["O3long"] * ori["O3long"] for i in idx])
        return mm - ss
    out = boot_ci(posC, negC, random.Random(SEED + 7), paired_diff=diff)
    print("   组合 AUC %.3f  CI [%.3f, %.3f]；差分中位 %+.3f  CI [%+.3f, %+.3f]"
          % (out["auc"], out["ci"][0], out["ci"][1], out["diff_median"], out["diff_ci"][0], out["diff_ci"][1]))
    print("   → %s" % ("差分区间含 0：『组合更差』在噪声内，只能说『没有增量』"
                       if out["diff_ci"][0] <= 0 <= out["diff_ci"][1] else "差分稳定为负/正"))

    print("\nD. 用交付题包实测 AUC 重算功效（R5 原用插入口径 .90/.75）")
    rep = json.loads((ROOT / "results" / "hard_pack_report.json").read_text(encoding="utf-8"))
    chk = rep["check"]
    zc = 1.96 + 0.8416
    for tag, v in sorted(chk.items()):
        a = v["o3long_auc"]
        n = (zc ** 2 * 0.25) / max(a - 0.5, 1e-3) ** 2
        print("   %s(%s) AUC %.3f → 需 %d 组（现有 10）%s"
              % (tag, v["device"], a, round(n), "  ⚠ 不足" if round(n) > v["n"] else ""))
    n_by = {dev: sum(v["n"] for v in chk.values() if v["device"] == dev) for dev in ("M50", "M20")}
    pooled = {}
    for dev in ("M50", "M20"):
        aa = [v["o3long_auc"] * v["n"] for v in chk.values() if v["device"] == dev]
        nn = sum(v["n"] for v in chk.values() if v["device"] == dev)
        pooled[dev] = round(sum(aa) / nn, 3)
    pooled_n = {dev: round((zc ** 2 * 0.25) / max(pooled[dev] - 0.5, 1e-3) ** 2) for dev in pooled}
    print("   合并同装置：M50(%d 组) AUC≈%.3f → 需 %d 组；M20(%d 组) AUC≈%.3f → 需 %d 组"
          % (n_by["M50"], pooled["M50"], pooled_n["M50"], n_by["M20"], pooled["M20"], pooled_n["M20"]))
    print("   → M50 %s（现有 %d 组）；M20 %s（现有 %d 组，需 %d）"
          % ("够" if pooled_n["M50"] <= n_by["M50"] else "不够", n_by["M50"],
             "够" if pooled_n["M20"] <= n_by["M20"] else "不够", n_by["M20"], pooled_n["M20"]))

    print("\nE. 题包复用 / 泄露检查")
    idx = json.loads((ROOT / "results" / "pool_index_hard.json").read_text(encoding="utf-8"))["index"]
    src = [v["src_item"] for v in idx.values()]
    dup_src = [k for k, c in Counter(src).items() if c > 1]
    htexts = []
    for tag in rep["build"]:
        spec = json.loads((ROOT / rep["build"][tag]["spec"]).read_text(encoding="utf-8"))
        for pr in spec["pairs"]:
            h = pr["a"] if pr["a"]["arm"] == "人类" else pr["b"]
            htexts.append(h["text"])
    c_h = Counter(htexts)
    main_ids = set(M.scene_of_id())
    print("   %d 组来自 %d 个不同 src_item（重复 src %d 个：%s）"
          % (len(src), len(set(src)), len(dup_src), dup_src or "无"))
    print("   人写底稿去重后 %d 段（跨组重复 %d 次）" % (len(c_h), sum(c - 1 for c in c_h.values() if c > 1)))
    print("   src_item 全部来自主池：%s（这就是泄露风险的来源）" % (set(src) <= main_ids))
    main_human = {x["human"] for x in sp}
    same = sum(1 for h in htexts if h in main_human)
    print("   人侧原文与主池逐字相同的组数：%d/%d（这就是泄露风险：评过主池的人看过同一段原文）"
          % (same, len(htexts)))


if __name__ == "__main__":
    main()
