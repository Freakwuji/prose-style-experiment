# -*- coding: utf-8 -*-
"""R345 旧账用新裁判重判：把 plans/186 / 189 / 190 / 191 里所有依赖
b4 / b4_char 的数值结论，换成 `plans/202` 筛出的 6 个可靠指标重算。

裁判（R / 判别力，`results/metric_screen.json`）：
  clause_per_1000 .915/.968 | punct_dens .902/.954 | fw_per_clause .935/.933
  sent_p90        .846/.937 | b4         .834/.922 | sent_mean    .884/.888
位置口径：pos = (臂均值 − 人类) / (机器 − 人类)，0 = 人类，1 = 机器。
锚一律由 `results/corpus_v2.json`（人类 42 / 机器 42）用同一套函数现算。

同源规矩（本脚本的核心约束）：
  只对 **同场景 + 同实体表** 的臂做配对 t；同名不同源（没有 entities.json
  或 entities.json 哈希不同）一律拒绝，并把拒绝理由写进输出。
  `plans/192` 的 −36/−27 就是这么错的（拿 b2/b3/c5 当对照，而这三批没有实体表）。

用法：python -X utf8 code/red_judge_186_191.py
"""
from __future__ import annotations

import hashlib
import json
import math
import re
import statistics as st
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import metric_screen as ms                              # noqa: E402
from b4_char import b4_char, pearson                   # noqa: E402

R = ROOT / "results"
CJK = re.compile(r"[\u4e00-\u9fff]")
SIX = ["clause_per_1000", "punct_dens", "fw_per_clause",
       "sent_p90", "b4", "sent_mean"]
SHORT = {"clause_per_1000": "clause", "punct_dens": "punct",
         "fw_per_clause": "fw", "sent_p90": "p90", "b4": "b4",
         "sent_mean": "sent"}
FN = {name: fn for name, fn, _ in ms.METRICS}
TCRIT = {3: 3.182, 5: 2.571, 4: 2.776, 7: 2.365, 9: 2.262}

# ---- 臂登记：只有这里列出的目录才会被读；缺失就报 MISSING，不猜数 -------------
# ent = 期望的 entities.json 同源组（None = 该批没有实体表，无法证明同源）
ARMS = [
    dict(key="b2",      d="gen_v6/b2",      fam="长段", rev="无", quota="无", ent=None),
    dict(key="b3",      d="gen_v6/b3",      fam="长段", rev="无", quota="无", ent=None),
    dict(key="c2",      d="gen_v6/c2",      fam="长段", rev="有", quota="无", ent=None),
    dict(key="c2b",     d="gen_v7/c2b",     fam="长段", rev="有", quota="有", ent="C2B"),
    dict(key="c2c",     d="gen_v7/c2c",     fam="长段", rev="有", quota="有", ent="C2C"),
    dict(key="c2d",     d="gen_v7/c2d",     fam="长段", rev="有", quota="无", ent="LONG_A"),
    dict(key="c5",      d="gen_v7/c5",      fam="短段", rev="无", quota="无", ent=None),
    dict(key="rvlong",  d="gen_v8/rvlong",  fam="长段", rev="有", quota="有", ent="LONG_A"),
    dict(key="rvshort", d="gen_v8/rvshort", fam="短段", rev="有", quota="无", ent="SHORT_A"),
    dict(key="pathA",   d="gen_v8/pathA",   fam="短段", rev="有", quota="有", ent="SHORT_A"),
    dict(key="pathB",   d="gen_v8/pathB",   fam="短段", rev="有", quota="有", ent="SHORT_A"),
    dict(key="nq",      d="gen_v9/nq",      fam="短段", rev="有", quota="无", ent="V9"),
    dict(key="q",       d="gen_v9/q",       fam="短段", rev="有", quota="有", ent="V9"),
    dict(key="norev",   d="gen_v9/norev",   fam="短段", rev="无", quota="无", ent="V9_NONE"),
]


def md5(p: Path) -> str:
    return hashlib.md5(p.read_bytes()).hexdigest()


def paras(t: str) -> list[str]:
    return [p.strip() for p in re.split(r"\n\s*\n|\n", t) if p.strip()]


def load_arm(a: dict) -> dict:
    d = R / a["d"]
    if not d.is_dir():
        a["missing"] = True
        return a
    files = sorted([p for p in d.glob("*.md")])
    texts = {p.name: p.read_text(encoding="utf-8") for p in files}
    ent_p = d / "entities.json"
    ent = md5(ent_p)[:8] if ent_p.exists() else None
    per = {}
    for name, t in texts.items():
        row = {m: FN[m](t) for m in SIX}
        row["b4_char"] = b4_char(t)["mean_gap_char"]
        row["cjk"] = len(CJK.findall(t))
        ps = paras(t)
        row["paras"] = len(ps)
        row["para_len"] = st.mean(len(CJK.findall(p)) for p in ps) if ps else 0.0
        per[name] = row
    a.update(files=files, per=per, ent_hash=ent, n=len(texts),
             texts=texts)
    return a


def pos(arm_mean: float, m: str, anchor: dict) -> float:
    h, k = anchor[m]
    return (arm_mean - h) / (k - h)


def dist(p: dict) -> float:
    return st.mean(abs(v) for v in p.values())


def paired(arm_t: dict, arm_c: dict, anchor: dict, keys: list[str]) -> dict:
    """按场景配对：treat − ctrl，报每个指标的 Δ、t、以及位置变化。"""
    out = {}
    for m in SIX:
        d = [arm_t["per"][k][m] - arm_c["per"][k][m] for k in keys]
        n = len(d)
        mean = st.mean(d)
        sd = st.stdev(d) if n > 1 else 0.0
        se = sd / math.sqrt(n) if n else 0.0
        t = mean / se if se else 0.0
        tc = TCRIT.get(n - 1)
        out[m] = dict(n=n, mb=st.mean(arm_c["per"][k][m] for k in keys),
                      mt=st.mean(arm_t["per"][k][m] for k in keys),
                      delta=mean, sd=sd, se=se, t=t, tcrit=tc,
                      sig=(abs(t) > tc) if tc else None,
                      ci=(mean - tc * se, mean + tc * se) if tc else None,
                      pos_b=pos(st.mean(arm_c["per"][k][m] for k in keys), m, anchor),
                      pos_t=pos(st.mean(arm_t["per"][k][m] for k in keys), m, anchor))
    out["_keys"] = keys
    return out


def show_pairs(tag: str, res: dict, anchor: dict, note: str) -> None:
    print("\n-- %s  n=%d  %s" % (tag, len(res["_keys"]), note))
    print("   %-16s %9s %9s %9s %7s %6s  %s" %
          ("指标", "对照", "处理", "Δ", "t", "显著", "位置 对照→处理"))
    for m in SIX:
        r = res[m]
        print("   %-16s %9.3f %9.3f %+9.3f %+7.2f %6s  %+.2f → %+.2f" %
              (SHORT[m], r["mb"], r["mt"], r["delta"], r["t"],
               "YES" if r["sig"] else "no", r["pos_b"], r["pos_t"]))


def main() -> int:
    corp = json.loads((R / "corpus_v2.json").read_text(encoding="utf-8"))
    hum = [d["text"] for d in corp["human"]]
    mac = [d["text"] for d in corp["machine"]]
    anchor_raw = {}
    for m in SIX:
        h = [FN[m](t) for t in hum]
        k = [FN[m](t) for t in mac]
        anchor_raw[m] = (st.mean(h), st.mean(k), st.stdev(h + k))
    anchor = {m: (anchor_raw[m][0], anchor_raw[m][1]) for m in SIX}

    screen = {r["metric"]: r for r in
              json.loads((R / "metric_screen.json").read_text(encoding="utf-8"))}

    print("=" * 100)
    print("R345 旧账用新裁判重判 — 锚（results/corpus_v2.json，人类 42 / 机器 42，本脚本现算）")
    print("=" * 100)
    print("%-16s %9s %9s %9s %7s %7s  %s" %
          ("指标", "人类", "机器", "机器−人类", "R", "判别力", "screen.json 人/机"))
    for m in SIX:
        s = screen[m]
        h, k, _ = anchor_raw[m]
        print("%-16s %9.4f %9.4f %9.4f %7.3f %7.3f  %.4f / %.4f" %
              (SHORT[m], h, k, k - h, s["R"], s["disc"], s["human"], s["machine"]))

    arms = {}
    print("\n" + "=" * 100)
    print("一、臂盘点（目录是否存在 / 篇数 / 实体表哈希 / 段落格式）")
    print("=" * 100)
    print("%-8s %-16s %3s %-8s %-6s %-6s %7s %7s  %s" %
          ("臂", "目录", "n", "实体表", "段型", "回访", "段数", "段长", "b4_char(旧口径)"))
    for a in ARMS:
        a = load_arm(a)
        arms[a["key"]] = a
        if a.get("missing"):
            print("%-8s %-16s MISSING —— 不参与任何计算" % (a["key"], a["d"]))
            continue
        npar = st.mean(v["paras"] for v in a["per"].values())
        plen = st.mean(v["para_len"] for v in a["per"].values())
        b4c = st.mean(v["b4_char"] for v in a["per"].values())
        print("%-8s %-16s %3d %-8s %-6s %-6s %7.1f %7.1f  %.1f" %
              (a["key"], a["d"], a["n"], a["ent_hash"] or "无", a["fam"],
               a["rev"], npar, plen, b4c))

    # ---- 同源裁决 -----------------------------------------------------------
    ent_groups = {}
    for a in arms.values():
        if a.get("missing"):
            continue
        ent_groups.setdefault(a["ent_hash"], []).append(a["key"])
    print("\n   实体表同源组：" + " | ".join(
        "%s=%s" % (k or "无表", ",".join(v)) for k, v in ent_groups.items()))

    # 场景同源代理：norev 没有实体表（设计如此），用 gen_v9 的 6 实体在两侧的出现率验证场景相同
    v9 = json.loads((R / "gen_v9" / "_entities.json").read_text(encoding="utf-8"))
    print("\n   nq / norev 场景代理（gen_v9 实体表 6 个实体在两臂文本里的命中数）：")
    for sc in sorted(v9):
        want = list(v9[sc])
        hit = {}
        for key in ("nq", "norev"):
            t = arms[key]["texts"].get(sc, "")
            hit[key] = sum(1 for w in want if w in t)
        print("     %-8s 实体 %d 个；命中 nq=%d / norev=%d" %
              (sc, len(want), hit["nq"], hit["norev"]))

    print("\n   被拒绝的同源配对（同名不同源）：")
    REFUSE = [
        ("c2d(长段有回访) ↔ b2/b3(无回访)",
         "b2/b3 无 entities.json，场景/实体表与 c2 家族不同源；plans/191 §五-3 已自认。"
         "plans/192 的 −36.0 即由此产生 ⇒ 作废"),
        ("rvshort(短段有回访) ↔ c5(短段无回访)",
         "c5 无 entities.json，场景/实体表不同源。plans/192 的 −26.7 即由此产生 ⇒ 作废"),
        ("pathA/pathB(短段有回访+配额) ↔ c5",
         "同上；c5 的器物集是另一套（067c5 段长 85.6/16 段，但场景不可证明相同）"),
        ("c2(有回访) ↔ c2b/c2c(有回访+配额)",
         "c2 无实体表；c2b=F31110B4 与 c2c=360C8476 也互不相同 ⇒ 三批各写各的场景"),
        ("c2b ↔ c2c",
         "两批实体表哈希不同（F31110B4 vs 360C8476），不是同场景复本，不能配对"),
    ]
    for name, why in REFUSE:
        print("     ✗ %-42s %s" % (name, why))

    # ---- 位置总表 ----------------------------------------------------------
    print("\n" + "=" * 100)
    print("二、14 臂 × 6 可靠指标的位置（0=人类，1=机器）与距离 = 六项 |位置| 均值")
    print("=" * 100)
    print("%-8s %3s %8s %8s %8s %8s %8s %8s %8s  %s" %
          ("臂", "n", "clause", "punct", "fw", "p90", "b4", "sent", "距离", "旧 b4_char"))
    arm_pos = {}
    for a in arms.values():
        if a.get("missing"):
            continue
        means = {m: st.mean(v[m] for v in a["per"].values()) for m in SIX}
        p = {m: pos(means[m], m, anchor) for m in SIX}
        arm_pos[a["key"]] = p
        b4c = st.mean(v["b4_char"] for v in a["per"].values())
        print("%-8s %3d %+8.2f %+8.2f %+8.2f %+8.2f %+8.2f %+8.2f %8.2f  %6.1f" %
              (a["key"], a["n"], p["clause_per_1000"], p["punct_dens"],
               p["fw_per_clause"], p["sent_p90"], p["b4"], p["sent_mean"],
               dist(p), b4c))

    # ---- 干净配对 ----------------------------------------------------------
    print("\n" + "=" * 100)
    print("三、干净配对检验（同场景 + 同实体表，只差一个变量）")
    print("=" * 100)
    pairs = {}
    if arms["q"].get("ent_hash") == arms["nq"].get("ent_hash") and arms["q"]["ent_hash"]:
        keys = sorted(set(arms["q"]["texts"]) & set(arms["nq"]["texts"]))
        pairs["QUOTA_v9"] = paired(arms["q"], arms["nq"], anchor, keys)
        show_pairs("配额：q − nq（gen_v9，只差 punct ≤.140 一行）", pairs["QUOTA_v9"],
                   anchor, "实体表同源 F6C095B3")
    else:
        print("!! q / nq 不同源，拒绝配对")

    if (arms["nq"]["texts"].keys() == arms["norev"]["texts"].keys()):
        keys = sorted(arms["nq"]["texts"])
        pairs["REV_V9"] = paired(arms["nq"], arms["norev"], anchor, keys)
        show_pairs("回访表：nq − norev（gen_v9，同 6 场景；处理=回访表指令）",
                   pairs["REV_V9"], anchor, "norev 按设计不给实体表 ⇒ 处理含“给不给实体表”")

    if arms["rvlong"].get("ent_hash") == arms["c2d"].get("ent_hash") and arms["rvlong"]["ent_hash"]:
        keys = sorted(set(arms["rvlong"]["texts"]) & set(arms["c2d"]["texts"]))
        pairs["QUOTA_LONG"] = paired(arms["rvlong"], arms["c2d"], anchor, keys)
        show_pairs("配额（长段）：rvlong − c2d", pairs["QUOTA_LONG"], anchor,
                   "实体表同源 7855A2F7，同 4 场景")

    if arms["pathA"].get("ent_hash") == arms["rvshort"].get("ent_hash") and arms["pathA"]["ent_hash"]:
        keys = sorted(set(arms["pathA"]["texts"]) & set(arms["rvshort"]["texts"]))
        pairs["QUOTA_SHORT"] = paired(arms["pathA"], arms["rvshort"], anchor, keys)
        show_pairs("配额（短段）：pathA − rvshort", pairs["QUOTA_SHORT"], anchor,
                   "实体表同源 E3F16899，同 4 场景")

    if (arms["pathA"].get("ent_hash") == arms["pathB"].get("ent_hash")
            and set(arms["pathA"]["texts"]) == set(arms["pathB"]["texts"])):
        keys = sorted(arms["pathA"]["texts"])
        # 注意：pathA 与 pathB 不是复本——pathB 的 check.json 多一道 clause_per_1000_max=110，
        # 所以这一对是「pathA + 分句配额」，不是重复测量。
        pairs["CLAUSE_EXTRA"] = paired(arms["pathB"], arms["pathA"], anchor, keys)
        show_pairs("加码：pathB(标点+分句≤110) − pathA(仅标点)", pairs["CLAUSE_EXTRA"],
                   anchor, "实体表同源 E3F16899；pathB 多一道分句上限")

    # ---- plans/186 的 C2 预注册重放 ----------------------------------------
    print("\n" + "=" * 100)
    print("四、plans/186 §一 C2 预注册判据重放（判据原样：P1 极差≤2.56 / P2 全在 8.0–9.0 / P3 全 <9.09）")
    print("=" * 100)
    c2 = {}
    for k in ("c2", "c2b", "c2c"):
        if arms[k].get("missing"):
            continue
        per = arms[k]["per"]
        b4v = st.mean(v["b4"] for v in per.values())
        c2[k] = dict(n=arms[k]["n"], b4=b4v,
                     b4_char=st.mean(v["b4_char"] for v in per.values()),
                     pos=arm_pos[k], per_text={fn: v["b4"] for fn, v in per.items()})
        print("   %-4s n=%d  b4=%.3f  （逐篇 %s）  b4 位置=%+.2f  距离=%.2f" %
              (k, arms[k]["n"], b4v,
               " ".join("%.2f" % v["b4"] for v in per.values()),
               arm_pos[k]["b4"], dist(arm_pos[k])))
    if len(c2) == 3:
        bs = [c2[k]["b4"] for k in ("c2", "c2b", "c2c")]
        print("   P1 极差 = %.3f  （阈值 ≤2.56）⇒ %s" %
              (max(bs) - min(bs), "PASS" if max(bs) - min(bs) <= 2.56 else "FAIL"))
        ok2 = all(8.0 <= x <= 9.0 for x in bs)
        print("   P2 三批全在 8.0–9.0 = %s ⇒ %s  （实测 %s）" %
              (ok2, "PASS" if ok2 else "FAIL", " / ".join("%.2f" % x for x in bs)))
        ok3 = all(x < 9.09 for x in bs)
        print("   P3 三批全 <9.09 = %s ⇒ %s" % (ok3, "PASS" if ok3 else "FAIL"))
        print("   ⇒ 预注册判决：%s（按 6 指标看，三批位置 %s）" %
              ("未复现（维持）" if not (ok2 and ok3) else "复现",
               " / ".join("%+.2f" % c2[k]["pos"]["b4"] for k in ("c2", "c2b", "c2c"))))
        print("   参照（非配对、仅描述）：b2 b4=%.3f  b3 b4=%.3f  三批均值=%.3f" %
              (st.mean(v["b4"] for v in arms["b2"]["per"].values()),
               st.mean(v["b4"] for v in arms["b3"]["per"].values()),
               st.mean(bs)))
        # 186 §二 的残差诊断：b4 对句长回归后，c2b/c2c 还差不差？
        #   用**自然语料 84 篇**标定（外部标定，避免用生成批自证）
        xs = [FN["sent_mean"](t) for t in hum + mac]
        ys = [FN["b4"](t) for t in hum + mac]
        mx, my = st.mean(xs), st.mean(ys)
        b = sum((x - mx) * (y - my) for x, y in zip(xs, ys)) / sum((x - mx) ** 2 for x in xs)
        a0 = my - b * mx
        print("   186 §二 残差诊断（b4 = %.3f %+.3f×句长，在 84 篇自然语料上标定）：" % (a0, b))
        for k in ("c2", "c2b", "c2c", "c2d"):
            res = [v["b4"] - (a0 + b * v["sent_mean"]) for v in arms[k]["per"].values()]
            print("     %-4s 句长=%.2f  b4=%.2f  残差均值=%+.2f（负=比同句长的人更像人）" %
                  (k, st.mean(v["sent_mean"] for v in arms[k]["per"].values()),
                   st.mean(v["b4"] for v in arms[k]["per"].values()), st.mean(res)))

    # ---- 旧四格用新裁判重排 -------------------------------------------------
    print("\n" + "=" * 100)
    print("五、plans/190/191 的四格（段型 × 配额）用 6 指标重排：距离越小越像人")
    print("=" * 100)
    cells = [("长段+回访+无配额", ["c2d", "c2"]),
             ("长段+回访+配额", ["rvlong", "c2b", "c2c"]),
             ("短段+回访+无配额", ["rvshort", "nq"]),
             ("短段+回访+配额", ["pathA", "pathB", "q"])]
    for name, keys in cells:
        ks = [k for k in keys if not arms[k].get("missing")]
        ds = [dist(arm_pos[k]) for k in ks]
        print("   %-16s %s  ⇒ 距离均值 %.2f （%s）" %
              (name, " ".join("%s=%.2f" % (k, dist(arm_pos[k])) for k in ks),
               st.mean(ds), "配对同源臂：" + "/".join(ks)))

    # ---- 186 §二 的耦合与 186 §三 的“解耦” --------------------------------
    print("\n" + "=" * 100)
    print("六、186 §二/§三 的耦合数：b4 与 b4_char 各自和句长/标点/分句的关系")
    print("=" * 100)
    hs, ms_ = [FN["sent_mean"](t) for t in hum], [FN["sent_mean"](t) for t in mac]
    hb, mb = [FN["b4"](t) for t in hum], [FN["b4"](t) for t in mac]
    hc, mc = [b4_char(t)["mean_gap_char"] for t in hum], [b4_char(t)["mean_gap_char"] for t in mac]
    print("   自然语料 n=84：r(句长, b4) = %+.3f ｜ r(句长, b4_char) = %+.3f" %
          (pearson(hs + ms_, hb + mb), pearson(hs + ms_, hc + mc)))
    gen_keys = [k for k in arms if not arms[k].get("missing")]
    gen_s, gen_b, gen_c = [], [], []
    for k in gen_keys:
        for v in arms[k]["per"].values():
            gen_s.append(v["sent_mean"])
            gen_b.append(v["b4"])
            gen_c.append(v["b4_char"])
    print("   生成批合并 n=%d：r(句长, b4) = %+.3f ｜ r(句长, b4_char) = %+.3f" %
          (len(gen_s), pearson(gen_s, gen_b), pearson(gen_s, gen_c)))
    print("   全部合并 n=%d：r(句长, b4) = %+.3f ｜ r(句长, b4_char) = %+.3f" %
          (len(gen_s) + 84, pearson(gen_s + hs + ms_, gen_b + hb + mb),
           pearson(gen_s + hs + ms_, gen_c + hc + mc)))
    print("   b4_char 的折半信度 R=%.3f、判别力=%.3f（metric_screen.json）；"
          "b4 R=%.3f/判别力=%.3f" %
          (screen["b4_char"]["R"], screen["b4_char"]["disc"],
           screen["b4"]["R"], screen["b4"]["disc"]))

    # ---- 186 §四 的组内走向（r(标点, b4) / r(标点, 句长)）与人类五分位 ----------
    def grp(texts):
        return ([FN["punct_dens"](t) for t in texts],
                [FN["sent_mean"](t) for t in texts],
                [FN["b4"](t) for t in texts])
    print("\n186 §四 组内走向（r(标点, b4) / r(标点, 句长)）：")
    for nm, ts in (("人类", hum), ("机器", mac),
                   ("生成批", [t for k in gen_keys for t in arms[k]["texts"].values()])):
        p_, s_, b_ = grp(ts)
        print("   %-4s n=%3d  r(标点,b4)=%+.3f  r(标点,句长)=%+.3f" %
              (nm, len(ts), pearson(p_, b_), pearson(p_, s_)))
    p_, s_, b_ = grp(hum)
    order = sorted(range(len(p_)), key=lambda i: p_[i])
    q1, q5 = order[:8], order[-8:]
    print("   人类五分位（n=8 每组）：Q1 标点=%.3f 句长=%.1f b4=%.2f ｜ "
          "Q5 标点=%.3f 句长=%.1f b4=%.2f" %
          (st.mean(p_[i] for i in q1), st.mean(s_[i] for i in q1),
           st.mean(b_[i] for i in q1), st.mean(p_[i] for i in q5),
           st.mean(s_[i] for i in q5), st.mean(b_[i] for i in q5)))

    # 186 §四 的“生成批 r(标点,句长) 反号”是在哪个池子里算的？
    fam = ["c2", "c2b", "c2c", "c2d"]
    p_, s_, b_ = grp([t for k in fam for t in arms[k]["texts"].values()])
    print("   c2 家族 n=16（186 §四 最可能的池）：r(标点,b4)=%+.3f r(标点,句长)=%+.3f" %
          (pearson(p_, b_), pearson(p_, s_)))
    # 批内去均值（消掉批间条件差异），看“组内走向”
    cp, cs, cb = [], [], []
    for k in gen_keys:
        ps = [FN["punct_dens"](t) for t in arms[k]["texts"].values()]
        ss = [FN["sent_mean"](t) for t in arms[k]["texts"].values()]
        bs = [FN["b4"](t) for t in arms[k]["texts"].values()]
        mp, msv, mb_ = st.mean(ps), st.mean(ss), st.mean(bs)
        cp += [x - mp for x in ps]
        cs += [x - msv for x in ss]
        cb += [x - mb_ for x in bs]
    print("   生成批批内去均值 n=%d：r(标点,b4)=%+.3f r(标点,句长)=%+.3f（批间差异已消）" %
          (len(cp), pearson(cp, cb), pearson(cp, cs)))

    # ---- 保存 --------------------------------------------------------------
    out = dict(
        anchors={m: dict(human=anchor_raw[m][0], machine=anchor_raw[m][1],
                         R=screen[m]["R"], disc=screen[m]["disc"]) for m in SIX},
        arms={k: dict(dir=a["d"], n=a["n"], ent=a.get("ent_hash"),
                      fam=a["fam"], rev=a["rev"], quota=a["quota"],
                      means={m: st.mean(v[m] for v in a["per"].values()) for m in SIX},
                      pos=arm_pos[k], dist=dist(arm_pos[k]),
                      b4_char=st.mean(v["b4_char"] for v in a["per"].values()))
              for k, a in arms.items() if not a.get("missing")},
        pairs={k: {m: {kk: vv for kk, vv in v.items() if kk != "ci"}
                   for m, v in p.items() if m != "_keys"}
               for k, p in pairs.items()},
        c2_prereg={k: dict(n=v["n"], b4=v["b4"], b4_char=v["b4_char"],
                           pos=v["pos"]["b4"]) for k, v in c2.items()},
        coupling=dict(r_sent_b4_84=pearson(hs + ms_, hb + mb),
                      r_sent_b4char_84=pearson(hs + ms_, hc + mc),
                      r_sent_b4_gen=pearson(gen_s, gen_b),
                      r_sent_b4char_gen=pearson(gen_s, gen_c),
                      n_gen=len(gen_s)),
    )
    p = R / "red_judge_186_191.json"
    p.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8", newline="")
    print("\n→ %s" % p)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
