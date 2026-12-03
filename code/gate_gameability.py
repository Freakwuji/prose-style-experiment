# -*- coding: utf-8 -*-
"""第六轮五轮（R26–R30）：闸门本身有多容易被「零成本变换」骗过（Goodhart 扫描）。

背景：`plans/115` 发现 O3long 能被「合并句子」打到 0。那 13 轴闸门呢？
本脚本对现有机器稿施加**不改变语义、零成本**的变换，看「带内轴数」会不会涨到人写水平：

  R26 假通过扫描：人写锚 / wave3 机器稿 / 各变换后的机器稿，带内轴数与通过率
  R27 轴×变换矩阵：哪几根轴最容易被哪种廉价变换推动
  R28 稳健轴集：在变换下不动、且人机可分性高的轴
  R29 三套闸门对比：13 轴多数决 / 稳健集 / 稳健集+守卫
  R30 结论入库：plans/116

用法：python -X utf8 code/gate_gameability.py --round all --json
"""
from __future__ import annotations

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

import cohesion_repair as CR      # noqa: E402
import hard_pack as HP            # noqa: E402
import mix_dose as M              # noqa: E402
from gate_axes import axes        # noqa: E402  只读引用（口径唯一）
from cohesion import hz, split_sents   # noqa: E402

SEED = 20261203
OUT = ROOT / "results" / "gate_gameability.json"
GATE = json.loads((ROOT / "results" / "gate.json").read_text(encoding="utf-8"))
STATS = GATE["bands"]["L"]["stats"]
AXES = [k for k in STATS if k not in ("n_para",) or True]
AXES = list(STATS)
PASS_COUNT = 10          # ≥10/13 视为过闸门（plans/00-goal 的多数决口径）
# 「免费轴」：p10 就是 0，把值贴到 0 就自动在带内（删引号可使 quote_pct/quote_len 免费通过）
FREE_AXES = [a for a in AXES if STATS[a]["p10"] <= 1e-9]
PAID_AXES = [a for a in AXES if a not in FREE_AXES]


def inband(v: float, ax: str) -> bool:
    s = STATS[ax]
    return s["p10"] <= v <= s["p90"]


# ---------- 零成本变换 ----------
def t_none(t: str) -> str:
    return t


def t_merge(t: str) -> str:
    return CR.repair(t, "merge", seed=SEED)


def t_link(t: str) -> str:
    return CR.repair(t, "link", seed=SEED)


def t_shuffle(t: str) -> str:
    rng = random.Random(SEED)
    ss = split_sents(t)
    rng.shuffle(ss)
    return "".join(ss)


def t_split_long(t: str) -> str:
    """把 ≥45 汉字的句子在逗号处断成两句（廉价拆句）。"""
    out = []
    for s in split_sents(t):
        if len(hz(s)) >= 45:
            parts = re.split(r"(?<=，)", s)
            if len(parts) >= 2:
                mid = len(parts) // 2
                a = "".join(parts[:mid]).rstrip("，") + "。"
                b = "".join(parts[mid:])
                out.append(a + b)
                continue
        out.append(s)
    return "".join(out)


def t_repara(t: str, per: int = 4) -> str:
    """只改换行：每 per 句断一段（零语义成本，专打段落结构轴）。"""
    ss = split_sents(t)
    paras = ["".join(ss[i:i + per]) for i in range(0, len(ss), per)]
    return "\n".join(paras)


def t_quote_del(t: str) -> str:
    """删掉引号本身（保留引内文字），专打 quote_pct / quote_len。"""
    return re.sub(r"[“”「」『』\"']", "", t)


TRANS = {
    "原稿": t_none,
    "合并句对": t_merge,
    "句首加连接": t_link,
    "句子打乱": t_shuffle,
    "长句拆两半": t_split_long,
    "改换行(4句/段)": t_repara,
    "删引号": t_quote_del,
}


def vec(t: str) -> dict | None:
    a = axes(t)
    if not a:
        return None
    return a


def count_in(v: dict) -> int:
    return sum(1 for ax in AXES if ax in v and inband(v[ax], ax))


def r26(humans: list[str], machines: list[str]) -> dict:
    print("== R26 假通过扫描：不改变语义的零成本变换，能不能把机器稿送进闸门")
    hv = [vec(t) for t in humans]
    hv = [x for x in hv if x]
    h_counts = [count_in(x) for x in hv]
    h_pass = 100.0 * sum(1 for c in h_counts if c >= PASS_COUNT) / len(h_counts)
    print("   人写锚（%d 段）：带内轴数中位 %d，≥%d 轴的占 %.0f%%"
          % (len(hv), st.median(h_counts), PASS_COUNT, h_pass))
    res = {"human": {"n": len(hv), "median_inband": st.median(h_counts), "pass_pct": round(h_pass, 1)},
           "transforms": {}}
    bar = st.median(h_counts)
    for name, fn in TRANS.items():
        vals = [vec(fn(t)) for t in machines]
        vals = [x for x in vals if x]
        cnt = [count_in(x) for x in vals]
        pass_pct = 100.0 * sum(1 for c in cnt if c >= PASS_COUNT) / len(cnt)
        near = 100.0 * sum(1 for c in cnt if c >= bar) / len(cnt)
        res["transforms"][name] = {"n": len(vals), "median_inband": st.median(cnt),
                                   "pass_pct": round(pass_pct, 1), "reach_human_median_pct": round(near, 1)}
        print("   %-14s 带内轴数中位 %4d｜过闸门 %5.1f%%｜达到人写中位的 %5.1f%%"
              % (name, st.median(cnt), pass_pct, near))
    worst = max(((n, v) for n, v in res["transforms"].items() if n != "原稿"),
                key=lambda kv: kv[1]["pass_pct"])
    print("   → 最危险的变换：%s（%d 段机器稿里 %.1f%% 直接过闸门）"
          % (worst[0], worst[1]["n"], worst[1]["pass_pct"]))
    res["worst"] = worst[0]
    return res


def r27(humans: list[str], machines: list[str]) -> dict:
    print("\n== R27 轴×变换矩阵：每根轴被哪种廉价变换推动（单位=区间宽度的倍数，正=朝人写中位靠）")
    hv = [vec(t) for t in humans]
    hv = [x for x in hv if x]
    med = {ax: st.median([x[ax] for x in hv if ax in x]) for ax in AXES}
    span = {ax: max(STATS[ax]["p90"] - STATS[ax]["p10"], 1e-9) for ax in AXES}
    base = {ax: st.median([x[ax] for x in ([vec(t) for t in machines] or []) if x and ax in x])
            for ax in AXES}
    base = {ax: st.median([vec(t)[ax] for t in machines if vec(t) and ax in vec(t)]) for ax in AXES}
    mat = {}
    for name, fn in TRANS.items():
        if name == "原稿":
            continue
        vals = [vec(fn(t)) for t in machines]
        vals = [x for x in vals if x]
        row = {}
        for ax in AXES:
            v = st.median([x[ax] for x in vals if ax in x])
            # 朝人写方向的归一化移动（+ 表示更接近人写中位）
            row[ax] = round(abs(v - med[ax]) / span[ax] - abs(base[ax] - med[ax]) / span[ax], 2)
        mat[name] = row
    cols = sorted(AXES, key=lambda a: -max(abs(mat[n][a]) for n in mat))
    print("   %-16s %s" % ("变换", " ".join("%-8s" % a[:8] for a in cols)))
    for name, row in mat.items():
        print("   %-16s %s" % (name, " ".join("%+8.2f" % row[a] for a in cols)))
    movers = {a: round(max(abs(mat[n][a]) for n in mat), 2) for a in AXES}
    top = sorted(movers.items(), key=lambda kv: -kv[1])
    print("   → 最可被推动的轴：%s" % ("、".join("%s(%+.2f)" % (a, m) for a, m in top[:5])))
    print("   → 最稳的轴：%s" % ("、".join(a for a, m in top[-5:])))
    return {"matrix": mat, "mobility": movers, "top_movers": [a for a, _ in top[:5]],
            "most_stable": [a for a, _ in top[-5:]]}


def r28(humans: list[str], machines: list[str], r27res: dict) -> dict:
    print("\n== R28 稳健轴集：变换下不动 + 人机可分性高")
    hv = [vec(t) for t in humans]
    hv = [x for x in hv if x]
    mv = [vec(t) for t in machines]
    mv = [x for x in mv if x]
    rows = []
    for ax in AXES:
        a = HP.auc([x[ax] for x in mv if ax in x], [x[ax] for x in hv if ax in x])
        auc = max(a, 1 - a)
        rows.append({"axis": ax, "auc": round(auc, 3), "mobility": r27res["mobility"][ax]})
    rows.sort(key=lambda r: -(r["auc"] - 0.5 * r["mobility"]))
    for r in rows[:8]:
        print("   %-18s 人机AUC %.3f｜可推动性 %+.2f" % (r["axis"], r["auc"], r["mobility"]))
    robust = [r["axis"] for r in rows
              if r["auc"] >= 0.70 and r["mobility"] <= 0.35 and r["axis"] in PAID_AXES]
    if len(robust) < 3:
        robust = [r["axis"] for r in rows if r["axis"] in PAID_AXES][:4]
    print("   免费轴（p10=0，贴零即通过，不进稳健集）：%s" % "、".join(FREE_AXES))
    print("   → 稳健集：%s" % "、".join(robust))
    return {"ranked": rows, "robust": robust}


def r29(humans: list[str], machines: list[str], r28res: dict) -> dict:
    print("\n== R29 三套闸门对比：13 轴多数决 / 稳健集 / 稳健集+守卫（O3long 不降、句长不炸、S1 不炸）")
    robust = r28res["robust"]
    hv = [vec(t) for t in humans]
    hv = [x for x in hv if x]
    h_pass13 = 100.0 * sum(1 for x in hv if count_in(x) >= PASS_COUNT) / len(hv)

    def paid_count(v: dict) -> int:
        return sum(1 for ax in PAID_AXES if ax in v and inband(v[ax], ax))

    def paid_pass(v: dict) -> bool:
        return paid_count(v) >= int(0.8 * len(PAID_AXES) + 0.5)

    def robust_pass(t: str) -> bool:
        v = vec(t)
        if not v:
            return False
        return all(inband(v[ax], ax) for ax in robust)

    def guard(t: str) -> bool:
        mm = CR.metrics(t)
        return mm["sent_p90"] <= 90 and mm["S1"] <= 90 and mm["n_cjk"] >= 300

    h_rob = 100.0 * sum(1 for t in humans if robust_pass(t)) / len(humans)
    hv2 = [vec(t) for t in humans]
    hv2 = [x for x in hv2 if x]
    h_paid = 100.0 * sum(1 for x in hv2 if paid_pass(x)) / len(hv2)
    print("   人写锚：13 轴 %.0f%%｜去免费轴多轴 %.0f%%｜稳健集 %.0f%%" % (h_pass13, h_paid, h_rob))
    res = {"human": {"gate13": round(h_pass13, 1), "paid": round(h_paid, 1),
                     "robust": round(h_rob, 1)},
           "robust": robust, "free_axes": FREE_AXES, "transforms": {}}
    for name, fn in TRANS.items():
        texts = [fn(t) for t in machines]
        g13 = 100.0 * sum(1 for t in texts if (vec(t) and count_in(vec(t)) >= PASS_COUNT)) / len(texts)
        rb = 100.0 * sum(1 for t in texts if robust_pass(t)) / len(texts)
        rbg = 100.0 * sum(1 for t in texts if robust_pass(t) and guard(t)) / len(texts)
        # 只用守卫（不含轴）的通过率，看守卫单独挡不挡得住
        gd = 100.0 * sum(1 for t in texts if guard(t)) / len(texts)
        gp = 100.0 * sum(1 for t in texts if (vec(t) and paid_pass(vec(t)))) / len(texts)
        res["transforms"][name] = {"gate13": round(g13, 1), "paid": round(gp, 1), "robust": round(rb, 1),
                                   "robust+guard": round(rbg, 1), "guard_only": round(gd, 1)}
        print("   %-14s 13轴 %5.1f%%｜去免费轴 %5.1f%%｜稳健集 %5.1f%%｜稳健+守卫 %5.1f%%｜仅守卫 %5.1f%%"
              % (name, g13, gp, rb, rbg, gd))
    return res


def r30(r26res, r27res, r28res, r29res) -> dict:
    print("\n== R30 结论")
    out = {"most_gameable_transform": r26res["worst"],
           "pass_pct_original": r26res["transforms"]["原稿"]["pass_pct"],
           "pass_pct_worst": r26res["transforms"][r26res["worst"]]["pass_pct"],
           "robust_set": r28res["robust"],
           "human_gate13": r29res["human"]["gate13"], "human_robust": r29res["human"]["robust"]}
    print("   机器稿原样过 13 轴闸门 %.1f%%；最危险的廉价变换是「%s」，升到 %.1f%%（人写 %.1f%%）"
          % (out["pass_pct_original"], out["most_gameable_transform"],
             out["pass_pct_worst"], out["human_gate13"]))
    print("   稳健集 %d 根：%s；人写全在带内 %.1f%%"
          % (len(out["robust_set"]), "、".join(out["robust_set"]), out["human_robust"]))
    return out


def main() -> int:
    ap = __import__("argparse").ArgumentParser()
    ap.add_argument("--round", default="all")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    humans = [x["human"] for x in HP.specs()][:200]
    machines = [m["text"] for m in M.machine_texts(M.scene_of_id())][:200]
    print("人写锚 %d 段｜wave3 机器稿 %d 段｜闸门带 = 刘慈欣 p10–p90｜过闸门口径 ≥%d/13\n"
          % (len(humans), len(machines), PASS_COUNT))
    cur = json.loads(OUT.read_text(encoding="utf-8")) if OUT.exists() else {}
    r26res = r26(humans, machines)
    r27res = r27(humans, machines)
    r28res = r28(humans, machines, r27res)
    r29res = r29(humans, machines, r28res)
    r30res = r30(r26res, r27res, r28res, r29res)
    cur.update({"r26": r26res, "r27": r27res, "r28": r28res, "r29": r29res, "r30": r30res,
                "meta": {"seed": SEED, "pass_count": PASS_COUNT, "axes": AXES,
                         "n_human": len(humans), "n_machine": len(machines)}})
    if a.json:
        OUT.write_text(json.dumps(cur, ensure_ascii=False, indent=1), encoding="utf-8", newline="")
        print("\n→ results/gate_gameability.json")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
