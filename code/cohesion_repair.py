# -*- coding: utf-8 -*-
"""第五轮五轮（R21–R25）：从「诊断」走到「干预」——能不能机械地把断点补上。

R21 先纠统计口径：R11/R18 的破绽谱是按句对算的，同一稿几百句对强相关，
    按「文本」聚类 bootstrap 重算，看「环境对最露」这类结论还站不站得住。
R22 补接探针：对断点句对做「加泛连接 / 合并成一句 / 两者叠加」，量 O3long 与断裂率能降多少。
R23 补接的代价：直接加连接词会抬 S1（S1 高是已知的机器特征），量「补接收益 vs 新增破绽」。
R24 泛化：同样的补接套到 wave3 机器稿与 c18b 稿上，看降幅是否稳定。
R25 交付：给出可复用规则与「不要用哪种补法」的清单。

用法：
  python -X utf8 code/cohesion_repair.py --round r21 [--json]
  python -X utf8 code/cohesion_repair.py --round all --json
"""
from __future__ import annotations

import argparse
import json
import random
import statistics as st
import sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import hard_pack as HP                      # noqa: E402
import mix_dose as M                        # noqa: E402
import multi_corpus as MC                   # noqa: E402
from cohesion import bigrams, content, hz, split_sents   # noqa: E402

SEED = 20261203
OUT = ROOT / "results" / "cohesion_repair.json"
BRIDGES = ["而", "于是", "随后", "紧接着", "与此同时", "紧接着又"]
TYPES = ["对话对", "心理对", "动作对", "环境对", "其他"]


# ---------- 断点定位 ----------
def broken_indices(text: str) -> tuple[list[str], list[int]]:
    ss = split_sents(text)
    bad = []
    for i in range(1, len(ss)):
        a, b = ss[i - 1], ss[i]
        if len(hz(a)) < 10 or len(hz(b)) < 10 or not content(a) or not content(b):
            continue
        if not (bigrams(b) & bigrams(a)):
            bad.append(i)
    return ss, bad


def bridge_for(a: str, b: str, rng: random.Random) -> str:
    """按句对类型挑一个泛连接（只用「轻」连接，避免抬出语义）。"""
    t = HP.pair_type(a, b)
    pool = {
        "动作对": ["紧接着", "随后", "接着"],
        "对话对": ["", "而", "于是"],
        "心理对": ["而", "于是", "只是"],
        "环境对": ["与此同时", "而", "不远处"],
        "其他": ["于是", "随后", "而"],
    }[t]
    return rng.choice(pool)


def repair(text: str, mode: str, seed: int = 0) -> str:
    """mode: none / link / merge / both。link 断点句首加轻连接；merge 把断点句末改成逗号并入前句。"""
    if mode == "none":
        return text
    rng = random.Random(seed)
    ss, bad = broken_indices(text)
    out = list(ss)
    for i in reversed(bad):
        a, b = out[i - 1], out[i]
        if mode in ("link", "both"):
            w = bridge_for(a, b, rng)
            if w and not b.startswith(("「", "“", "‘", "”")):
                b = w + "，" + b
            out[i] = b
        if mode in ("merge", "both"):
            a = a.rstrip()
            if a.endswith(("。", "！", "？", "…")):
                a = a[:-1] + "，"
            else:
                a = a + "，"
            b = out[i].lstrip("，")
            out[i - 1] = a
            out[i] = b
    if mode in ("merge", "both"):
        joined = "".join(out)
        return joined
    return "".join(out)


# ---------- 统计 ----------
def metrics(t: str) -> dict:
    v = M.instruments(t)
    pairs = [x[1] for x in HP.pair_breaks(t)]
    ss = split_sents(t)
    lens = sorted(len(hz(x)) for x in ss)
    return {"O3long": v["O3long"], "O3": v["O3"], "S1": v["S1"], "D6": v["D6"],
            "C2": v["C2"], "break": HP.break_rate(pairs), "n_pair": len(pairs),
            "sent_p90": lens[int(0.9 * (len(lens) - 1))] if lens else 0,
            "n_cjk": sum(len(hz(x)) for x in ss)}


def pass_pct(ok: int, rows: list) -> float:
    return round(100.0 * ok / max(len(rows), 1), 1)


def boot_mean(vals: list[float], rng: random.Random, reps: int = 2000) -> list[float]:
    n = len(vals)
    bs = sorted(st.mean([vals[rng.randrange(n)] for _ in range(n)]) for _ in range(reps))
    return [round(bs[int(0.025 * reps)], 2), round(bs[int(0.975 * reps)], 2)]


# ---------- R21 ----------
def r21(books: dict, machines: list[dict]) -> dict:
    print("== R21 破绽谱的聚类 CI：断点按「文本」重采样（R11/R18 的结论重算）")
    donor = M.sentence_pool([m["text"] for m in machines])
    gaps = defaultdict(list)          # type -> 每窗 gap
    for name, ws in books.items():
        rng = random.Random(SEED + 21)
        for t in ws:
            mixed = HP.replace_sentences(t, 0.3, donor, rng)
            base = defaultdict(lambda: [0, 0])
            for ty, brk in HP.pair_breaks(t):
                base[ty][0] += 1
                base[ty][1] += 1 if brk else 0
            mix = defaultdict(lambda: [0, 0])
            for ty, brk in HP.pair_breaks(mixed):
                mix[ty][0] += 1
                mix[ty][1] += 1 if brk else 0
            for ty in TYPES:
                if base[ty][0] >= 2 and mix[ty][0] >= 2:
                    gaps[ty].append(100.0 * mix[ty][1] / mix[ty][0] - 100.0 * base[ty][1] / base[ty][0])
    res = {}
    print("   %-6s %6s %20s %s" % ("句对", "窗口", "gap 均值", "95% 聚类 CI"))
    for ty in TYPES:
        v = gaps.get(ty, [])
        if len(v) < 10:
            continue
        m = st.mean(v)
        ci = boot_mean(v, random.Random(SEED + 1))
        res[ty] = {"mean": round(m, 1), "ci": ci, "n": len(v)}
        print("   %-6s %6d %8.1f  [%6.1f, %6.1f]%s"
              % (ty, len(v), m, ci[0], ci[1], "  ← CI 含 0" if ci[0] <= 0 <= ci[1] else ""))
    if "环境对" in res and "动作对" in res:
        d = res["环境对"]["mean"] - res["动作对"]["mean"]
        print("   → 环境对 − 动作对 = %+.1f 点；两者 CI %s"
              % (d, "重叠，不能宣称谁最露" if not (res["环境对"]["ci"][0] > res["动作对"]["ci"][1]
                                               or res["动作对"]["ci"][0] > res["环境对"]["ci"][1])
                 else "不重叠，可宣称"))
        res["_env_minus_act"] = round(d, 1)
    return res


# ---------- R22 ----------
def r22(books: dict, machines: list[dict]) -> dict:
    print("\n== R22 补接探针：断点处加轻连接 / 合并成一句，O3long 与断裂率能降多少")
    donor = M.sentence_pool([m["text"] for m in machines])
    modes = ["none", "link", "merge", "both"]
    res = {m: defaultdict(list) for m in modes}
    for name, ws in books.items():
        rng = random.Random(SEED + 22)
        for t in ws:
            mixed = HP.replace_sentences(t, 0.3, donor, rng)
            for mode in modes:
                mm = metrics(repair(mixed, mode, seed=SEED))
                for k in ("O3long", "break", "S1", "sent_p90"):
                    res[mode][k].append(mm[k])
    print("   %-6s %10s %10s %10s %10s %10s" % ("模式", "O3long", "断裂率%", "S1", "句长p90", "汉字数"))
    out = {}
    for mode in modes:
        row = {k: round(st.mean(res[mode][k]), 1) for k in ("O3long", "break", "S1", "sent_p90", "n_cjk")} \
            if "n_cjk" in res[mode] else {k: round(st.mean(res[mode][k]), 1) for k in ("O3long", "break", "S1", "sent_p90")}
        out[mode] = row
        print("   %-6s %10.1f %10.1f %10.1f %10.1f %10s"
              % (mode, row["O3long"], row["break"], row["S1"], row["sent_p90"], row.get("n_cjk", "-")))
    base = out["none"]
    print("   → merge 降 O3long %+.1f、断裂率 %+.1f 点（S1 %+.1f）；link 降 O3long %+.1f、断裂率 %+.1f 点（S1 %+.1f）"
          % (out["merge"]["O3long"] - base["O3long"], out["merge"]["break"] - base["break"],
             out["merge"]["S1"] - base["S1"], out["link"]["O3long"] - base["O3long"],
             out["link"]["break"] - base["break"], out["link"]["S1"] - base["S1"]))
    return out


# ---------- R23 ----------
def r23(books: dict, machines: list[dict]) -> dict:
    print("\n== R23 补接的代价：S1 / 句长是否会越出人写分布（变成新破绽）")
    human_s1, human_p90 = [], []
    for ws in books.values():
        for t in ws:
            mm = metrics(t)
            human_s1.append(mm["S1"])
            human_p90.append(mm["sent_p90"])
    q = lambda v, p: sorted(v)[int(p * (len(v) - 1))]  # noqa: E731
    print("   人写：S1 中位 %.1f  p90 %.1f ｜ 句长 p90 中位 %.0f  p90 %.0f"
          % (st.median(human_s1), q(human_s1, 0.9), st.median(human_p90), q(human_p90, 0.9)))
    donor = M.sentence_pool([m["text"] for m in machines])
    s1_hi, p90_hi = q(human_s1, 0.9), q(human_p90, 0.9)
    res = {}
    for mode in ("link", "merge", "both"):
        vals1, vals2 = [], []
        rng = random.Random(SEED + 23)
        for ws in books.values():
            for t in ws:
                mixed = HP.replace_sentences(t, 0.3, donor, rng)
                mm = metrics(repair(mixed, mode, seed=SEED))
                vals1.append(mm["S1"])
                vals2.append(mm["sent_p90"])
        over1 = 100.0 * sum(1 for v in vals1 if v > s1_hi) / len(vals1)
        over2 = 100.0 * sum(1 for v in vals2 if v > p90_hi) / len(vals2)
        res[mode] = {"s1_median": round(st.median(vals1), 1), "over_s1_p90": round(over1, 1),
                     "sent_p90_median": round(st.median(vals2), 1), "over_sent_p90": round(over2, 1)}
        print("   %-6s S1 中位 %5.1f（越人写 p90 的稿 %4.1f%%）｜句长 p90 中位 %3.0f（越界 %4.1f%%）"
              % (mode, st.median(vals1), over1, st.median(vals2), over2))
    print("   → %s" % ("加连接词会把 S1 顶到人写上位区，等同于用新破绽换旧破绽"
                       if res["link"]["over_s1_p90"] > res["merge"]["over_s1_p90"] + 5 else "两种补法在人写分布内"))
    return res


# ---------- R24 ----------
def r24(books: dict, machines: list[dict]) -> dict:
    print("\n== R24 泛化：同样的补接套到 wave3 机器稿与 c18b 稿")
    donor = M.sentence_pool([m["text"] for m in machines])
    groups = {
        "wave3机稿": [m["text"] for m in machines[:60]],
        "c18b稿": HP.c18().get("pool_c18b", [])[:12],
        "混合(M20)": [],
    }
    rng = random.Random(SEED + 24)
    for ws in list(books.values())[:3]:
        for t in ws[:8]:
            groups["混合(M20)"].append(HP.replace_sentences(t, 0.2, donor, rng))
    out = {}
    print("   %-10s %8s %22s %22s %10s" % ("组", "稿数", "mean O3long  none→merge", "断裂率 none→merge", "句长p90"))
    for g, texts in groups.items():
        if not texts:
            continue
        rows = {m: [metrics(repair(t, m, seed=SEED)) for t in texts] for m in ("none", "link", "merge")}
        o3 = {m: st.mean([r["O3long"] for r in rows[m]]) for m in rows}
        br = {m: st.mean([r["break"] for r in rows[m]]) for m in rows}
        s1 = {m: st.mean([r["S1"] for r in rows[m]]) for m in rows}
        out[g] = {"n": len(texts),
                  "o3long": {m: round(o3[m], 1) for m in o3},
                  "break": {m: round(br[m], 1) for m in br},
                  "s1": {m: round(s1[m], 1) for m in s1}}
        p90 = {m: st.mean([r["sent_p90"] for r in rows[m]]) for m in rows}
        out[g]["sent_p90"] = {m: round(p90[m], 1) for m in p90}
        print("   %-10s %8d   %6.1f → %6.1f (%+.1f)   %5.1f → %5.1f (%+.1f)   %5.1f→%5.1f"
              % (g, len(texts), o3["none"], o3["merge"], o3["merge"] - o3["none"],
                 br["none"], br["merge"], br["merge"] - br["none"], p90["none"], p90["merge"]))
    return out


# ---------- R25 ----------
def r25(books: dict, machines: list[dict]) -> dict:
    print("\n== R25 交付：merge 是「把指标打成 0」的退化解，闸门必须加句长守卫")
    drafts = HP.c18().get("pool_c18b", [])[:12]
    if not drafts:
        print("   没有 c18b 稿")
        return {}
    human_p90 = []
    for ws in books.values():
        for t in ws:
            human_p90.append(metrics(t)["sent_p90"])
    guard = round(sorted(human_p90)[int(0.9 * (len(human_p90) - 1))], 0)
    print("   人写句长 p90 的 p90 = %.0f ⇒ 守卫阈值取 %.0f（超过即视为「把句子焊成一条」）" % (guard, guard))
    out = {"guard_sent_p90": guard}, {}
    out = {"guard_sent_p90": guard}
    for mode in ("none", "merge"):
        rows = [metrics(repair(t, mode, seed=SEED)) for t in drafts]
        o3 = st.mean([r["O3long"] for r in rows])
        br = st.mean([r["break"] for r in rows])
        sp = st.mean([r["sent_p90"] for r in rows])
        passed = sum(1 for r in rows if r["sent_p90"] <= guard)
        out[mode] = {"o3long": round(o3, 1), "break": round(br, 1),
                     "sent_p90": round(sp, 1), "guard_pass": pass_pct(passed, rows)}
        print("   %-6s O3long %6.1f｜断裂率 %5.1f｜句长p90 %5.1f｜守卫通过 %4.1f%%"
              % (mode, o3, br, sp, out[mode]["guard_pass"]))
    print("   → merge 把 O3long 打到 %.1f（人写约 500）：**这不是变好，是把句界焊死让指标失效**"
          % out["merge"]["o3long"])
    dirp = ROOT / "results" / "repair_c18b"
    dirp.mkdir(parents=True, exist_ok=True)
    for f in dirp.glob("*"):
        f.unlink()
    for i, t in enumerate(drafts, 1):
        (dirp / ("c18b_r%02d.md" % i)).write_text(repair(t, "merge", seed=SEED),
                                                 encoding="utf-8", newline="")
    (dirp / "README.md").write_text(
        "# 反例，不是改进稿\n\n"
        "这 12 份是把 c18b 稿的断点句对**合并成一句**的产物。它让 O3long 归零、断裂率归零，\n"
        "但句长 p90 从 ~%.0f 涨到 ~%.0f（人写 p90 约 %.0f）——等于把句子焊成一条，指标失效。\n\n"
        "用途：证明「单靠 O3long 的闸门可被 Goodhart 化」，闸门必须同时看句长分布。\n"
        % (out["none"]["sent_p90"], out["merge"]["sent_p90"], guard),
        encoding="utf-8", newline="")
    print("   → results/repair_c18b/（12 份反例 + README 说明）")
    out["delivered"] = "results/repair_c18b/"
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--round", default="all")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    books = MC.load(40)
    machines = M.machine_texts(M.scene_of_id())
    cur = json.loads(OUT.read_text(encoding="utf-8")) if OUT.exists() else {}
    todo = ["r21", "r22", "r23", "r24", "r25"] if a.round == "all" else [a.round]
    for r in todo:
        fn = {"r21": r21, "r22": r22, "r23": r23, "r24": r24, "r25": r25}[r]
        cur[r] = fn(books, machines)
        if a.json:
            OUT.write_text(json.dumps(cur, ensure_ascii=False, indent=1), encoding="utf-8", newline="")
    cur.setdefault("meta", {"seed": SEED, "books": list(books)})
    if a.json:
        OUT.write_text(json.dumps(cur, ensure_ascii=False, indent=1), encoding="utf-8", newline="")
        print("\n→ results/cohesion_repair.json（段落：%s）" % "/".join(sorted(cur)))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
