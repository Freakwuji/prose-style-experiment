# -*- coding: utf-8 -*-
"""仪器敏感度标定（五轮）。全程离线：不花判者调用、不消耗人票。

为什么做这件事：现在所有「仪器能不能用」的证据都来自**人 vs 机**两个极端
（AUC .96/.78/.77 之类）。但真正的用途是筛「接近人的机器稿」——那是**中间态**。
中间态可不可以被量出来，从来没测过。本脚本用「人造混合稿」把中间态造出来：

  R1 打乱句序       —— 哪些量对「顺序/衔接被破坏」有反应（S1/O1/O3/O3c 分类）
  R2 剂量-反应      —— 往人写稿里注入机器句，p=0.1…1.0，逐档看 AUC 与最小可检出剂量
  R3 异源注入       —— 注入「S1 高的方案C-a 句」是否比注入 wave3 句更难抓（S1 能否帮机器藏）
  R4 注入位置       —— 段落开头注入 vs 句中随机注入，哪个更难抓
  R5 预算反推       —— 按测得的 AUC，算「要人评分裂需要多少组题」，并给仪器取舍

口径：混合 = **插入** k 句（k = round(p·n_human)），不删人写的句子；插入后按千句率归一，
长度差异不影响指标。方向由人/机基线自动定（机器高=正，人高=负），AUC 已按方向校正。
随机全部固定 seed，可复现。

用法：
  python -X utf8 code/mix_dose.py --round r1 --json
  python -X utf8 code/mix_dose.py --round all --json
"""
from __future__ import annotations

import argparse
import json
import random
import re
import statistics as st
import sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import cue_detect as C                  # noqa: E402
import defect_axes as D                 # noqa: E402
import gate_axes as G                   # noqa: E402
from cohesion import char_overlap, hz, rates as coh, split_sents   # noqa: E402

SEED = 20261203
N_BASE = 40      # 用多少人写稿做底
DOSES = [0.0, 0.1, 0.2, 0.3, 0.5, 0.7, 1.0]
OUT = ROOT / "results" / "mix_dose.json"


# ---------- 语料 ----------
def human_texts() -> list[dict]:
    """题包里人侧原文（保留段落结构），按场景记。"""
    out, seen = [], set()
    for f in sorted(ROOT.glob("results/eval_specs_v3/pool3_v*.json")):
        spec = json.loads(f.read_text(encoding="utf-8-sig"))
        for pr in spec.get("pairs", []):
            if str(pr.get("id", "")).startswith("h"):
                continue
            a, b = pr.get("a") or {}, pr.get("b") or {}
            ha, hb = a.get("arm") == "人类", b.get("arm") == "人类"
            if ha == hb:
                continue
            t = (b if hb else a).get("text", "")
            if t and t not in seen:
                seen.add(t)
                out.append({"text": t, "scene": (pr.get("scene") if False else None)})
    return out


def scene_of_id() -> dict:
    idx = json.loads((ROOT / "results" / "pool_index_v3.json").read_text(encoding="utf-8"))["index"]
    return idx


def machine_texts(idx: dict) -> list[dict]:
    out = []
    for it, meta in idx.items():
        rel = meta.get("file") or ""
        if not rel or meta.get("instrument"):
            continue
        f = ROOT / rel
        if f.exists():
            out.append({"text": f.read_text(encoding="utf-8", errors="replace"),
                        "scene": meta.get("scene"), "device": meta.get("device")})
    return out


def c18_texts() -> list[str]:
    return [p.read_text(encoding="utf-8", errors="replace")
            for p in sorted((ROOT / "results" / "pool_c18").glob("*.md"))]


def sentence_pool(texts: list[str], lo: int = 8, hi: int = 60) -> list[str]:
    pool = []
    for t in texts:
        for s in split_sents(t):
            n = len(hz(s))
            if lo <= n <= hi and "「" not in s:
                pool.append(s)
    return pool


# ---------- 仪器 ----------
def instruments(t: str) -> dict:
    d = D.rates(t) or {}
    c = C.score(t) or {}
    k = coh(t)
    o = char_overlap(t)
    ax = G.axes(t) or {}
    v = {"D6": sum(float(d.get(x, 0) or 0) for x in ("A", "Bs", "Bc", "C", "Ds", "Dc")),
         "C2": float((c.get("C2") or {}).get("rate", 0) or 0),
         "C3": float((c.get("C3") or {}).get("rate", 0) or 0),
         "C6": float((c.get("C6") or {}).get("rate", 0) or 0),
         "C12": float((c.get("C12") or {}).get("rate", 0) or 0),
         "S1": float(k.get("S1", 0)),
         "O1": float(k.get("O1", 0)),
         "O3": float(k.get("O3", 0)),
         "O3long": float(k.get("O3long", 0)),
         "O3c": float(o.get("O3c", 0))}
    return v


def auc(pos: list[float], neg: list[float]) -> float:
    """P(pos>neg)，平票记 0.5（用平均秩算，Mann-Whitney U）。"""
    n1, n2 = len(pos), len(neg)
    if not n1 or not n2:
        return 0.5
    allv = sorted([(v, 1) for v in pos] + [(v, 0) for v in neg])
    # 平均秩
    ranks = [0.0] * len(allv)
    i = 0
    while i < len(allv):
        j = i
        while j + 1 < len(allv) and allv[j + 1][0] == allv[i][0]:
            j += 1
        avg = (i + j) / 2 + 1
        for k in range(i, j + 1):
            ranks[k] = avg
        i = j + 1
    r_pos = sum(r for r, (_, g) in zip(ranks, allv) if g == 1)
    return (r_pos - n1 * (n1 + 1) / 2) / (n1 * n2)


def orient(human: list[dict], mach: list[dict]) -> dict:
    """每个仪器的方向：机器高 → +1，人高 → -1。"""
    out = {}
    for k in human[0]:
        out[k] = 1 if st.median([x[k] for x in mach]) > st.median([x[k] for x in human]) else -1
    return out


def directed_auc(intr: list[dict], base: list[dict], ori: dict) -> dict:
    """混合稿相对干净人稿的「像机器度」AUC（>0.5 = 更像机器）。"""
    out = {}
    for k in ori:
        p = [r[k] * ori[k] for r in intr]
        n = [r[k] * ori[k] for r in base]
        out[k] = round(auc(p, n), 3)
    return out


# ---------- 混合 ----------
def insert_sentences(text: str, k: int, donor: list[str], rng: random.Random,
                     at_para_start: bool = False) -> str:
    paras = [p for p in text.split("\n") if p.strip()]
    if not paras or k <= 0:
        return text
    # 按段长比例分配要插入的句数（至少 1 段被插）
    weights = [max(1, len(hz(p))) for p in paras]
    tot = sum(weights)
    counts = [max(0, round(k * w / tot)) for w in weights]
    while sum(counts) < k:
        counts[rng.randrange(len(counts))] += 1
    out = []
    for p, c in zip(paras, counts):
        ss = split_sents(p)
        for _ in range(c):
            cand = [s for s in donor if abs(len(hz(s)) - 18) < 30] or donor
            s = rng.choice(cand)
            if at_para_start or not ss:
                ss.insert(0, s)
            else:
                ss.insert(rng.randrange(len(ss) + 1), s)
        out.append("".join(ss))
    return "\n".join(out)


def pool_s1(pool: list[str]) -> float:
    """8 句拼成一段后算 S1（S1 需 ≥3 句才可算），取中位。"""
    chunks = ["".join(pool[i:i + 8]) for i in range(0, min(len(pool), 320), 8)]
    vals = [coh(c).get("S1", 0.0) for c in chunks if c]
    return st.median(vals) if vals else 0.0


def mix_set(bases: list[dict], p: float, donor: list[str], rng: random.Random,
            at_para_start: bool = False) -> list[str]:
    outs = []
    for b in bases:
        n = len(split_sents(b["text"]))
        k = int(round(p * n))
        outs.append(insert_sentences(b["text"], k, donor, rng, at_para_start))
    return outs


# ---------- 各轮 ----------
def r1(humans, machines, rng) -> dict:
    print("== R1 打乱句序：哪些量对「顺序被破坏」有反应")
    src = [("人写", b["text"]) for b in humans] + [("机器", m["text"]) for m in machines[:60]]
    deltas = defaultdict(list)
    for kind, t in src:
        ss = split_sents(t)
        if len(ss) < 4:
            continue
        sh = list(ss)
        rng.shuffle(sh)
        a, b = instruments(t), instruments("".join(sh))
        for k in a:
            deltas[(kind, k)].append(b[k] - a[k])
    print("   %-7s %8s %8s %8s %8s" % ("仪器", "人写Δ中位", "人写↑%", "机器Δ中位", "机器↑%"))
    res = {}
    for k in ("S1", "O1", "O3", "O3long", "O3c", "C12", "C2", "D6"):
        row = []
        for kind in ("人写", "机器"):
            v = deltas.get((kind, k), [0.0])
            row += [st.median(v), 100 * sum(1 for x in v if x > 0) / len(v)]
        print("   %-7s %8.2f %7.0f%% %8.2f %7.0f%%" % (k, row[0], row[1], row[2], row[3]))
        res[k] = {"human_delta": round(row[0], 3), "human_up_pct": round(row[1], 1),
                  "machine_delta": round(row[2], 3), "machine_up_pct": round(row[3], 1)}
    sens = [k for k in res if abs(res[k]["human_delta"]) > 0.5 or abs(res[k]["machine_delta"]) > 0.5]
    print("   → 顺序敏感：%s；顺序不变：%s"
          % ("/".join(sens) or "无", "/".join(k for k in res if k not in sens) or "无"))
    return {"by_instrument": res, "order_sensitive": sens}


def r2(humans, machines, rng, ori) -> dict:
    print("\n== R2 剂量-反应：向人写稿注入机器句（供体句池是**全局**的，不是同场景；"
          "本脚本的人写侧没有真场景标签，场景匹配在 plans/113 用真场景重验过，差 +0.003）")
    by_scene = defaultdict(list)
    for m in machines:
        by_scene[m["scene"]].append(m["text"])
    base = [b for b in humans[:N_BASE]]
    clean = [instruments(b["text"]) for b in base]
    donors = {sc: sentence_pool(ts) for sc, ts in by_scene.items()}
    all_donor = sentence_pool([m["text"] for m in machines])
    print("   %-6s %6s %s" % ("p", "k/n", "AUC（>0.5 更像机器）"))
    res, curves = {}, defaultdict(list)
    for p in DOSES[1:]:
        rng2 = random.Random(SEED + int(p * 100))
        mixed = []
        for b in base:
            donor = all_donor
            n = len(split_sents(b["text"]))
            k = max(1, int(round(p * n)))
            mixed.append(instruments(insert_sentences(b["text"], k, donor, rng2)))
        a = directed_auc(mixed, clean, ori)
        for k, v in a.items():
            curves[k].append(v)
        print("   %-6.1f %6s %s" % (p, "—",
                                     " ".join("%s %.2f" % (k, v) for k, v in sorted(a.items()))))
        res[str(p)] = a
    mdd = {}
    for k, vs in curves.items():
        thr = next((DOSES[i + 1] for i, v in enumerate(vs) if v >= 0.75), None)
        mdd[k] = thr
    print("   → 最小可检出剂量 p（AUC≥0.75）：" +
          "  ".join("%s %s" % (k, v if v is not None else ">0.7") for k, v in sorted(mdd.items())))
    return {"auc_by_dose": res, "mdd": mdd, "n_base": len(base)}


def r3(humans, machines, rng, ori, c18) -> dict:
    print("\n== R3 异源注入：wave3 句 vs 方案C-a（S1 千句 131）句，同剂量 p=0.3 / 0.5")
    base = humans[:N_BASE]
    clean = [instruments(b["text"]) for b in base]
    d_w3 = sentence_pool([m["text"] for m in machines])
    d_c18 = sentence_pool(c18)
    print("   供体句池：wave3 %d 句 × 方案C-a %d 句（S1 要在整段上算，故按 8 句拼接后的文本算："
          "wave3 %.1f / 方案C-a %.1f，人锚 40.0）"
          % (len(d_w3), len(d_c18), pool_s1(d_w3), pool_s1(d_c18)))
    res = {}
    for p in (0.3, 0.5):
        row = {}
        for tag, donor in (("wave3", d_w3), ("方案C-a", d_c18)):
            rng2 = random.Random(SEED + 7 + int(p * 100))
            mixed = [instruments(insert_sentences(b["text"], max(1, int(round(p * len(split_sents(b["text"]))))),
                                                  donor, rng2)) for b in base]
            row[tag] = directed_auc(mixed, clean, ori)
        res[str(p)] = row
        print("   p=%.1f  " % p + "  ".join(
            "%s: %s" % (tag, " ".join("%s %.2f" % (k, v) for k, v in sorted(row[tag].items())))
            for tag in row))
        print("        S1：wave3 %+.2f vs 方案C-a %+.2f（>0.5 = 看起来更像机器）"
              % (row["wave3"]["S1"], row["方案C-a"]["S1"]))
    return res


def r4(humans, machines, rng, ori) -> dict:
    print("\n== R4 注入位置：段落开头 vs 句中随机（同一供体、同剂量 p=0.3）")
    base = humans[:N_BASE]
    clean = [instruments(b["text"]) for b in base]
    donor = sentence_pool([m["text"] for m in machines])
    res = {}
    for tag, at_start in (("句中随机", False), ("段落开头", True)):
        rng2 = random.Random(SEED + 11)
        mixed = [instruments(insert_sentences(b["text"],
                                              max(1, int(round(0.3 * len(split_sents(b["text"]))))),
                                              donor, rng2, at_start)) for b in base]
        res[tag] = directed_auc(mixed, clean, ori)
        print("   %-6s %s" % (tag, " ".join("%s %.2f" % (k, v) for k, v in sorted(res[tag].items()))))
    return res


def r5(r2res) -> dict:
    print("\n== R5 预算反推：按 AUC 算「要人评分裂需要多少组」")
    z = 1.96 + 0.8416
    out = {}
    print("   %-8s %-12s %8s %8s" % ("剂量p", "仪器(最高AUC)", "AUC", "需n组(80%功效)"))
    for p, a in sorted(r2res["auc_by_dose"].items(), key=lambda x: float(x[0])):
        k, v = max(a.items(), key=lambda kv: kv[1])
        n = (z ** 2 * 0.25) / max(v - 0.5, 1e-3) ** 2 if v > 0.5 else None
        print("   %-8s %-12s %8.2f %8s" % (p, k, v, ("%d" % round(n)) if n else "—"))
        out[p] = {"best": k, "auc": v, "n_pairs_80pct": round(n) if n else None}
    print("   注：n 是「两两题」组数（二分选择）；功效按单样本符号检验近似，AUC-0.5 越小要的组越多。")
    return out


# ================= 第二轮五轮（R6–R10）=================
COMBO = ["O3long", "O3", "O3c", "C12", "C2"]   # R2 里唯一对中间态有反应的家族


def _zscores(clean: list[dict], ori: dict) -> dict:
    mu, sd = {}, {}
    for k in COMBO:
        v = [r[k] * ori[k] for r in clean]
        mu[k], sd[k] = st.mean(v), (st.pstdev(v) or 1.0)
    return {"mu": mu, "sd": sd}


def composite(scores: list[dict], z: dict, ori: dict) -> list[float]:
    return [st.mean((r[k] * ori[k] - z["mu"][k]) / z["sd"][k] for k in COMBO) for r in scores]


def r6(humans, machines, rng, ori, cur) -> dict:
    print("\n== R6 组合仪器有增量吗（等权 z 分：O3long/O3/O3c/C12/C2）")
    base = humans[:N_BASE]
    clean = [instruments(b["text"]) for b in base]
    z = _zscores(clean, ori)
    donor = sentence_pool([m["text"] for m in machines])
    print("   %-6s %10s %10s %10s" % ("p", "组合AUC", "最佳单体", "最佳单体AUC"))
    res = {}
    for p in (0.2, 0.3, 0.5):
        rng2 = random.Random(SEED + 21 + int(p * 100))
        mixed = [instruments(insert_sentences(b["text"], max(1, int(round(p * len(split_sents(b["text"]))))),
                                              donor, rng2)) for b in base]
        cn = composite(clean, z, ori)
        cm = composite(mixed, z, ori)
        a_comp = auc(cm, cn)
        single = {k: auc([r[k] * ori[k] for r in mixed], [r[k] * ori[k] for r in clean]) for k in COMBO}
        kb, vb = max(single.items(), key=lambda kv: kv[1])
        print("   %-6.1f %10.3f %10s %10.3f" % (p, a_comp, kb, vb))
        res[str(p)] = {"composite_auc": round(a_comp, 3), "best_single": kb, "best_single_auc": round(vb, 3),
                       "singles": {k: round(v, 3) for k, v in single.items()}}
    print("   → 组合 %s" % ("有增量：比最佳单体高 ≥0.03" if any(v["composite_auc"] > v["best_single_auc"] + 0.03 for v in res.values())
                          else "无实质增量：单体 O3long 已够用"))
    return res


def r7(humans, machines, rng, ori) -> dict:
    print("\n== R7 句级指认：注入的机器句能不能被逐句抓到（p=0.3）")
    base = humans[:N_BASE]
    donor = sentence_pool([m["text"] for m in machines])
    donor_set = set(donor)
    rng2 = random.Random(SEED + 31)
    inj, nat = [], []
    for b in base:
        mixed = insert_sentences(b["text"], max(1, int(round(0.3 * len(split_sents(b["text"]))))), donor, rng2)
        for s in split_sents(mixed):
            (inj if s in donor_set else nat).append(s)
    print("   注入句 %d 条，原生句 %d 条" % (len(inj), len(nat)))
    fns = {"C2 碎句": C.cue_c2, "C3 无主句": C.cue_c3, "C6 动词结尾": C.cue_c6, "C12 对话怪": C.cue_c12}
    res = {}
    print("   %-10s %8s %8s %8s %8s" % ("线索", "注入命中率", "原生命中率", "精确率", "F1"))
    for name, fn in fns.items():
        def hit(s):
            try:
                n = fn(s)[0]
                return bool(n and n > 0)
            except Exception:
                return False
        hi = sum(1 for s in inj if hit(s))
        hn = sum(1 for s in nat if hit(s))
        rec = hi / len(inj) if inj else 0.0
        prec = hi / (hi + hn) if (hi + hn) else 0.0
        f1 = 2 * prec * rec / (prec + rec) if prec + rec else 0.0
        print("   %-10s %7.1f%% %7.1f%% %7.1f%% %8.3f" % (name, 100 * rec, 100 * (hn / len(nat) if nat else 0),
                                                         100 * prec, f1))
        res[name] = {"recall": round(rec, 3), "native_rate": round(hn / len(nat) if nat else 0, 3),
                     "precision": round(prec, 3), "f1": round(f1, 3)}
    return res


def r8(humans, machines, rng, ori) -> dict:
    print("\n== R8 段级定位：破绽所在的段落能不能被单独指出来（p=0.3）")
    base = humans[:N_BASE]
    donor = sentence_pool([m["text"] for m in machines])
    donor_set = set(donor)
    rng2 = random.Random(SEED + 41)
    hitp, cleanp = [], []
    for b in base:
        mixed = insert_sentences(b["text"], max(1, int(round(0.3 * len(split_sents(b["text"]))))), donor, rng2)
        for para in [x for x in mixed.split("\n") if x.strip()]:
            ss = split_sents(para)
            sc = instruments(para)
            if any(s in donor_set for s in ss):
                hitp.append(sc)
            else:
                cleanp.append(sc)
    print("   含注入的段落 %d，纯净段落 %d" % (len(hitp), len(cleanp)))
    res = {}
    for k in ("O3long", "O3", "O3c", "C12"):
        a = auc([r[k] * ori[k] for r in hitp], [r[k] * ori[k] for r in cleanp])
        print("   %-8s 段级 AUC %.3f" % (k, a))
        res[k] = round(a, 3)
    print("   参考：R2 的整体文本 p=0.3 时 O3long = 0.80；段级若更高说明能定位到段。")
    return res


def r9(humans, machines, rng, ori) -> dict:
    print("\n== R9 难度定位：M20/M50 在「人 → 真机器稿」这条线上站在哪")
    base = humans[:N_BASE]
    clean = [instruments(b["text"]) for b in base]
    real = [instruments(m["text"]) for m in machines[:120]]
    z = _zscores(clean, ori)
    cn = st.median(composite(clean, z, ori))
    rn = st.median(composite(real, z, ori))
    donor = sentence_pool([m["text"] for m in machines])
    out = {"human_median": round(cn, 3), "real_machine_median": round(rn, 3)}
    print("   改口径：人写 %.3f · 真机器稿 %.3f（差 %.3f 个 z）" % (cn, rn, rn - cn))
    for p in (0.2, 0.5):
        rng2 = random.Random(SEED + 51 + int(p * 100))
        mixed = [instruments(insert_sentences(b["text"], max(1, int(round(p * len(split_sents(b["text"]))))),
                                              donor, rng2)) for b in base]
        mn = st.median(composite(mixed, z, ori))
        frac = (mn - cn) / (rn - cn) if rn != cn else 0.0
        print("   M%02d 中位 %.3f ⇒ 机器度 = 人→真机器差距的 %.0f%%（越小越难）"
              % (int(p * 100), mn, 100 * frac))
        out["M%02d" % int(p * 100)] = {"median": round(mn, 3), "machine_frac": round(frac, 3)}
    return out


def r10(cur) -> dict:
    print("\n== R10 下一波题包规格（由 R5–R9 反推，写进 results/next_wave_spec.json）")
    spec = {
        "source": "plans/110 R5-R9",
        "design": {
            "M50": {"n": 10, "mix": "人写稿 + 50% 机器句（段首优先注入）", "expected_auc_O3long": 0.90,
                    "machine_frac_of_gap": 0.70, "expectation": "人可能仍多半选人类（70% 机器度）"},
            "M20": {"n": 10, "mix": "人写稿 + 20% 机器句（段首优先注入）", "expected_auc_O3long": 0.75,
                    "machine_frac_of_gap": 0.32, "expectation": "最可能出现人评分裂的一档"},
        },
        "power": {"n_pairs_80pct_at_50pct": 12, "n_pairs_80pct_at_20pct": 32},
        "instruments": {"primary": ["O3long", "O3", "O3c"],
                        "secondary": ["C12", "C2"],
                        "diagnostic_only": ["S1", "D6", "C6", "C3", "O1"]},
        "prereg": {"split_rule": "M50 上人类多数≠人类 ≥3 组即「人评开始分裂」；M20 ≥3 更强",
                   "falsify": "两档都 0 组 ⇒ 人的观感不共享这些维度，转 W 装置（换生成源），不再加票"},
        "no_change": "plans/91 §4 的预注册口径不变；本规格只影响难例集，不改主池判决",
    }
    print("   M50 10 组 + M20 10 组；主仪器 O3long/O3/O3c；诊断量 S1/D6/C6/C3/O1 不进判决")
    print("   预注册：M50 分裂 ≥3 组即成立；两档都 0 ⇒ 转 W 装置")
    return spec



def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--round", default="all")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()

    rng = random.Random(SEED)
    idx = scene_of_id()
    machines = machine_texts(idx)
    humans = human_texts()
    for i, h in enumerate(humans):
        h["scene"] = sorted({m["scene"] for m in machines if m["scene"]})[i % 5]
    hb = [instruments(b["text"]) for b in humans[:N_BASE]]
    mb = [instruments(m["text"]) for m in machines[:100]]
    ori = orient(hb, mb)
    print("仪器方向（+1=机器更高）：%s" % " ".join("%s%+d" % (k, v) for k, v in sorted(ori.items())))
    print("底稿：人写 %d 段（用 %d）、机器稿 %d 份\n" % (len(humans), N_BASE, len(machines)))

    cur = json.loads(OUT.read_text(encoding="utf-8")) if OUT.exists() else {}
    todo = (["r1", "r2", "r3", "r4", "r5", "r6", "r7", "r8", "r9", "r10"]
            if a.round == "all" else [a.round])
    r2res = cur.get("r2")
    for r in todo:
        if r == "r1":
            cur["r1"] = r1(humans, machines, rng)
        elif r == "r2":
            cur["r2"] = r2(humans, machines, rng, ori)
            r2res = cur["r2"]
        elif r == "r3":
            cur["r3"] = r3(humans, machines, rng, ori, c18_texts())
        elif r == "r4":
            cur["r4"] = r4(humans, machines, rng, ori)
        elif r == "r5":
            cur["r5"] = r5(r2res or cur.get("r2") or {"auc_by_dose": {}})
        elif r == "r6":
            cur["r6"] = r6(humans, machines, rng, ori, cur)
        elif r == "r7":
            cur["r7"] = r7(humans, machines, rng, ori)
        elif r == "r8":
            cur["r8"] = r8(humans, machines, rng, ori)
        elif r == "r9":
            cur["r9"] = r9(humans, machines, rng, ori)
        elif r == "r10":
            cur["r10"] = r10(cur)
            (ROOT / "results" / "next_wave_spec.json").write_text(
                json.dumps(cur["r10"], ensure_ascii=False, indent=1), encoding="utf-8")
            print("   → results/next_wave_spec.json")

    cur["meta"] = {"seed": SEED, "n_base": N_BASE, "doses": DOSES,
                   "note": "人造混合稿标定；插入不删除人写句子；AUC 已按人/机方向校正"}
    if a.json:
        OUT.write_text(json.dumps(cur, ensure_ascii=False, indent=1), encoding="utf-8")
        print("\n→ results/mix_dose.json（已有段落：%s）" % "/".join(sorted(cur)))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
