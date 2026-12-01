# -*- coding: utf-8 -*-
"""实验 12/13/14 的验收器：对着预注册判据逐条判，不事后改标准。

用法：
    python code/eval_next.py reg6      # 实验 12 句长位置
    python code/eval_next.py reg7      # 实验 13 数字书写
    python code/eval_next.py reg8      # 实验 14 可迁移性
    python code/eval_next.py all

判据来源：code/make_prompts_next.py 文档字符串 + results/prompts_reg*/_criteria.json。
参照基线（作者 1342 窗口）：mean_sent_len 27.702、de_per1k 44.716、
最长句相对位置 0.412、相邻句长相关 +0.290、中文数字+单位 3.12/千字、
阿拉伯占比 21.8%、num_unit_per1k 中位 2.77。

自检过的两个坑，这里都绕开了：
  narr_dims() 不含 mean_sent_len，必须 update(metrics(t))；
  metrics()['paragraphs'] 是 int 不是列表。
"""
import json
import math
import statistics as st
import sys
from pathlib import Path

ROOT = Path(r"D:\My World\Study\项目\文风")
sys.path.insert(0, str(ROOT / "code"))

from metrics import n_chars, metrics                        # noqa: E402
from narrative_dims import narr_dims                        # noqa: E402
from next_step_probe import numeral_profile, sent_positions  # noqa: E402
from sent_metrics import sent_stats                          # noqa: E402
from repetition_probe import profile as rep_profile            # noqa: E402
from repetition_probe import boundary_profile                  # noqa: E402
from repetition_probe import residual_types                    # noqa: E402

RES = ROOT / "results"
AUTH = {"sent": 27.702, "de": 44.716, "relpos": 0.412,
        "cn": 3.12, "ar_share": 0.218, "num_med": 2.77,
        "sent_r": 0.290}


def load(arm: str):
    d = RES / arm
    meta_p = d / "_meta.json"
    if not meta_p.exists():
        # 元数据放在对应的 prompts_* 目录里（samples_regN <- prompts_regN）
        alt = RES / arm.replace("samples_", "prompts_") / "_meta.json"
        if not alt.exists():
            return None, None
        meta_p = alt
    meta = json.loads(meta_p.read_text(encoding="utf-8"))
    rows = []
    for p in sorted(d.glob("*.md")):
        stem = p.stem
        if stem not in meta:
            continue
        t = p.read_text(encoding="utf-8", errors="replace")
        if n_chars(t) < 300:
            continue
        n = narr_dims(t)
        n.update(metrics(t))
        prof = numeral_profile(t)
        rel, r = sent_positions(t)
        n["ar_per1k"] = prof["ar_per1k"]
        n["cn_per1k"] = prof["cn_per1k"]
        n["ar_share"] = prof["ar_share"]
        n["relpos"] = st.mean(rel) if rel else float("nan")
        n["sent_r"] = r
        n.update(sent_stats(t))       # sent_all / sent_narr / dialogue / 同带参照
        n.update(rep_profile(t))      # anadiplo / notx_isy / chain3 / de_run / ...
        n.update(boundary_profile(t)) # anad_rate / pron_share / conj_share / ...

        rows.append((stem, meta[stem], n))
    return meta, rows


def mark(ok: bool) -> str:
    return "通过" if ok else "未通过"


def band(v: float, lo: float, hi: float) -> bool:
    return not math.isnan(v) and lo <= v <= hi


def ev_reg6(rows) -> int:
    print("实验 12 · 句长位置指令（作者基线与第 11 轮对照见 plans/08-next-experiments.md）")
    print(f"{'文件':<12}{'臂':>4}{'句长':>7}{'去对白':>7}{'对白%':>7}{'同带参照':>8}"
          f"{'的/k':>7}{'最长句位':>9}{'数字':>7}")
    for stem, m, n in rows:
        print(f"{stem:<12}{m['sent']:>4}{n['mean_sent_len']:>7.1f}{n['sent_narr']:>7.1f}"
              f"{n['dialogue']:>7.1f}{n['band_narr']:>8.1f}"
              f"{n['de_per1k']:>7.1f}{n['relpos']:>9.3f}{n['num_unit_per1k']:>7.2f}")
    sents = [n["mean_sent_len"] for _, _, n in rows]
    de = [n["de_per1k"] for _, _, n in rows]
    rel = [n["relpos"] for _, _, n in rows if not math.isnan(n["relpos"])]
    nums = [n["num_unit_per1k"] for _, _, n in rows]
    print()
    narr = [n["sent_narr"] for _, _, n in rows if not math.isnan(n["sent_narr"])]
    refn = [n["band_narr"] for _, _, n in rows]
    ratio = st.median([a / b for a, b in zip(narr, refn) if b]) if narr else float("nan")
    v1 = 0.85 <= ratio <= 1.15
    v2 = st.median(de) >= 40
    v3 = band(st.mean(rel), 0.40, 0.46)
    v4 = band(st.median(nums), 1.11, 4.43)
    print(f"  V1 同带句长比 {ratio:.2f}（0.85–1.15；同对白带下我们/作者，去对白口径）"
          f"-> {mark(v1)}")
    print(f"     全部句长中位 {st.median(sents):.2f}，作者全带中位 {AUTH['sent']:.2f}"
          f"（仅供参考，含对白句，受场景构成影响）")
    print(f"  V2 的/k 中位 {st.median(de):.2f}（≥40，作者 {AUTH['de']:.2f}）-> {mark(v2)}")
    print(f"  V3 最长句位置 {st.mean(rel):.3f}（0.40–0.46，作者 {AUTH['relpos']:.3f}）-> {mark(v3)}")
    print(f"  V4 数字中位 {st.median(nums):.2f}（1.11–4.43）-> {mark(v4)}")
    by = {}
    for _, m, n in rows:
        by.setdefault(m["sent"], []).append(n["mean_sent_len"])
    med = {k: st.median(v) for k, v in by.items()}
    v5 = med.get("S3", 0) >= max(med.get("S1", 0), med.get("S2", 0))
    print(f"  V5 三臂中位 {({k: round(v,1) for k, v in med.items()})}，S3 最强 -> {mark(v5)}")
    if v1 and not v3:
        print("  !! 触发预注册分支：句长与位置无关，位置假设作废，须另找机制。")
    if v3 and not v1:
        print("  !! 触发预注册分支：位置改对了长度没跟上，作者的句长另有来源。")
    return 0


def ev_reg7(rows) -> int:
    print("实验 13 · 数字书写口径")
    print(f"{'文件':<10}{'臂':>4}{'阿拉伯':>8}{'中文数':>8}{'阿占比':>8}{'数字':>7}")
    for stem, m, n in rows:
        ash = n["ar_share"]
        print(f"{stem:<10}{m['scr']:>4}{n['ar_per1k']:>8.2f}{n['cn_per1k']:>8.2f}"
              f"{(float('nan') if math.isnan(ash) else ash):>8.1%}{n['num_unit_per1k']:>7.2f}")
    shares = [n["ar_share"] for _, _, n in rows if not math.isnan(n["ar_share"])]
    cn = [n["cn_per1k"] for _, _, n in rows]
    nums = [n["num_unit_per1k"] for _, _, n in rows]
    print()
    w1 = band(st.mean(shares), 0.12, 0.32) if shares else False
    w2 = band(st.mean(cn), 2.4, 3.8)
    w3 = band(st.median(nums), 1.11, 4.43)
    print(f"  W1 阿拉伯占比 {st.mean(shares):.1%}（12%–32%，作者 {AUTH['ar_share']:.1%}）-> {mark(w1)}"
          if shares else "  W1 无可用样本（全部无数字）-> 未通过")
    print(f"  W2 中文数字+单位 {st.mean(cn):.2f}/千字（2.4–3.8，作者 {AUTH['cn']:.2f}）-> {mark(w2)}")
    print(f"  W3 数字中位 {st.median(nums):.2f}（1.11–4.43）-> {mark(w3)}")
    by = {}
    for _, m, n in rows:
        if not math.isnan(n["ar_share"]):
            by.setdefault(m["scr"], []).append(n["ar_share"])
    if len(by) == 2:
        n1, n2 = st.mean(by.get("N1", [0])), st.mean(by.get("N2", [0]))
        w4 = n2 > n1
        print(f"  W4 N1 {n1:.1%} vs N2 {n2:.1%}，比例指令更强 -> {mark(w4)}")
    if w1 and not w2:
        print("  !! 触发预注册分支：只是换写法、总量没降。第 11 轮「总量已对齐」需改写。")
    return 0


def ev_reg8(rows) -> int:
    print("实验 14 · 配方可迁移性")
    print(f"{'文件':<10}{'档':>4}{'数字':>8}{'句长':>7}{'的/k':>7}")
    for stem, m, n in rows:
        print(f"{stem:<10}{m['num']:>4}{n['num_unit_per1k']:>8.2f}"
              f"{n['mean_sent_len']:>7.1f}{n['de_per1k']:>7.1f}")
    ref = {"Z0": 0.00, "Z1": 1.56, "Z2": 2.81, "Z3": 6.72, "Z4": 25.80}
    tgt = {"Z0": 0.0, "Z1": 1.5, "Z2": 3.5, "Z3": 8.0, "Z4": 26.0}
    print()
    ok_all = True
    per = {}
    for sc in sorted({m["scene"] for _, m, _ in rows}):
        vals = {}
        for _, m, n in rows:
            if m["scene"] == sc:
                vals.setdefault(m["num"], []).append(n["num_unit_per1k"])
        med = {k: st.median(v) for k, v in vals.items()}
        per[sc] = med
        print(f"  场景 {sc}: " + "  ".join(f"{k}={v:.2f}" for k, v in sorted(med.items())))
        ladder_ok = all(
            med.get(k) is not None and abs(med[k] - tgt[k]) <= max(0.8, tgt[k] * 0.6)
            for k in ("Z0", "Z1", "Z2", "Z3"))
        ladder_ok = ladder_ok and (med.get("Z4") or 0) > (med.get("Z3") or 0)
        print(f"    X1 阶梯重现 -> {mark(ladder_ok)}")
        ok_all = ok_all and ladder_ok
    # 秩相关
    ks = sorted(ref)
    for sc, med in per.items():
        a = [med.get(k, float("nan")) for k in ks]
        if any(math.isnan(x) for x in a):
            continue
        ra = rank(a)
        rb = rank([ref[k] for k in ks])
        ma, mb = st.mean(ra), st.mean(rb)
        num = sum((x - ma) * (y - mb) for x, y in zip(ra, rb))
        den = math.sqrt(sum((x - ma) ** 2 for x in ra) * sum((y - mb) ** 2 for y in rb))
        r = num / den if den else float("nan")
        print(f"  X2 场景 {sc} 对第 11 轮秩相关 {r:.3f}（≥0.9）-> {mark(r >= 0.9)}")
    allv = [n["num_unit_per1k"] for _, _, n in rows]
    x3 = band(st.median(allv), 1.11, 4.43)
    print(f"  X3 整批中位 {st.median(allv):.2f}（1.11–4.43）-> {mark(x3)}")
    if not ok_all:
        print("  !! 触发预注册分支：配方绑死在三个老场景上，不叫风格模仿，叫场景记忆。")
    return 0


def rank(xs):
    order = sorted(range(len(xs)), key=lambda i: xs[i])
    r = [0.0] * len(xs)
    i = 0
    while i < len(order):
        j = i
        while j + 1 < len(order) and xs[order[j + 1]] == xs[order[i]]:
            j += 1
        avg = (i + j) / 2 + 1
        for k in range(i, j + 1):
            r[order[k]] = avg
        i = j + 1
    return r


def ev_reg9(rows) -> int:
    """第 15 条：重复与堆砌。判据见 plans/09-repetition-experiment.md 第七节。"""
    print("实验 15 · 重复与堆砌（作者：顶针 0.52–0.69、不是X是Y 0.20–0.35，两者语域稳定）")
    print(f"{'文件':<10}{'臂':>4}{'顶针':>7}{'不是是':>8}{'的串':>7}{'的串参照':>9}"
          f"{'去对白句长':>11}{'句长参照':>9}{'数字':>7}")
    for stem, m, n in rows:
        print(f"{stem:<10}{m['arm']:>4}{n['anadiplo']:>7.2f}{n['notx_isy']:>8.2f}"
              f"{n.get('de_run', 0):>7.2f}{n.get('band_de_run', 0):>9.2f}"
              f"{n['sent_narr']:>11.1f}{n['band_narr']:>9.1f}{n['num_unit_per1k']:>7.2f}")
    by = {}
    for _, m, n in rows:
        by.setdefault(m["arm"], []).append(n)
    print()
    print(f"  各臂中位：" + "  ".join(
        f"{a}: 顶针{st.median([x['anadiplo'] for x in v]):.2f}"
        f"/不是是{st.median([x['notx_isy'] for x in v]):.2f}"
        for a, v in sorted(by.items())))
    print()
    r14 = by.get("R1", []) + by.get("R4", [])
    r24 = by.get("R2", []) + by.get("R4", [])
    y1 = bool(r14) and st.median([x["anadiplo"] for x in r14]) <= 1.0
    y2 = bool(r24) and st.median([x["notx_isy"] for x in r24]) <= 0.4
    r34 = by.get("R3", []) + by.get("R4", [])
    dr = [x.get("de_run", 0) / x["band_de_run"] for x in r34 if x.get("band_de_run")]
    sn = [x["sent_narr"] / x["band_narr"] for x in r34 if x["band_narr"]]
    y3 = bool(dr) and 0.85 <= st.median(dr) <= 1.15
    y4 = bool(sn) and 0.85 <= st.median(sn) <= 1.15
    r0 = by.get("R0", [])
    y5 = bool(r0) and st.median([x["anadiplo"] for x in r0]) >= 2.5
    nums = [n["num_unit_per1k"] for _, _, n in rows]
    y6 = band(st.median(nums), 1.11, 4.43)
    print(f"  Y1 顶针（R1+R4）中位 "
          f"{st.median([x['anadiplo'] for x in r14]) if r14 else float('nan'):.2f}"
          f"（≤1.0，作者 0.62，基线 4.6）-> {mark(y1)}")
    print(f"  Y2 不是X是Y（R2+R4）中位 "
          f"{st.median([x['notx_isy'] for x in r24]) if r24 else float('nan'):.2f}"
          f"（≤0.4，作者 0.29，基线 1.67）-> {mark(y2)}")
    print(f"  Y3 的串同带比 {st.median(dr) if dr else float('nan'):.2f}"
          f"（0.85–1.15，基线 0.27–0.43）-> {mark(y3)}")
    print(f"  Y4 句长同带比 {st.median(sn) if sn else float('nan'):.2f}"
          f"（0.85–1.15，基线 0.49）-> {mark(y4)}")
    print(f"  Y5 R0 复现基线（顶针 ≥2.5）-> {mark(y5)}"
          f"  R0 顶针 {st.median([x['anadiplo'] for x in r0]) if r0 else float('nan'):.2f}"
          f" / 不是是 {st.median([x['notx_isy'] for x in r0]) if r0 else float('nan'):.2f}")
    print(f"  Y6 数字中位 {st.median(nums):.2f}（1.11–4.43）-> {mark(y6)}")
    if not y5:
        print("  !! Y5 未过：本批与第 11 轮不可比，其余结论一律作废。")
    elif y1 and y2 and not (y3 and y4):
        print("  !! 触发预注册分支：禁止类有效、增补类无效。"
              "与第 10 轮「不打比方→0.00」一致，模型对「不要」服从远高于「要」。")
    elif y3 and y4:
        print("  !! 触发预注册分支：定语链假设成立，第 12 条实验作废，句长改由定语链接手。")
    return 0


def ev_rep(rows, a2=("PA", "PC"), tag="Z", title="") -> int:
    """按预注册判据评一轮「重复与堆砌」实验。a2=检验顶针的两个臂，tag=判据前缀。"""
    print(title or f"重复与堆砌 · 臂 {a2}")
    print(f"{'文件':<10}{'臂':>4}{'顶针':>7}{'不是是':>7}{'的串比':>8}"
          f"{'句长比':>8}{'数字':>7}{'字数':>6}")
    for stem, m, n in rows:
        print(f"{stem:<10}{m['arm']:>4}{n['anadiplo']:>7.2f}{n['notx_isy']:>7.2f}"
              f"{n.get('de_run', 0) / (n.get('band_de_run') or 1):>8.2f}"
              f"{n['sent_narr'] / (n['band_narr'] or 1):>8.2f}"
              f"{n['num_unit_per1k']:>7.2f}{n['n_chars'] if 'n_chars' in n else 0:>6.0f}")
    by = {}
    for _, m, n in rows:
        by.setdefault(m["arm"], []).append(n)
    print()
    for a, v in sorted(by.items()):
        print(f"  {a} n={len(v)}", end="")
        print(f"  顶针 中位{st.median([x['anadiplo'] for x in v]):.2f} sd{_sd([x['anadiplo'] for x in v]):.2f}"
              f"  不是是{st.median([x['notx_isy'] for x in v]):.2f}"
              f"  的串比{st.median([x.get('de_run',0)/(x.get('band_de_run') or 1) for x in v]):.2f}"
              f"  句长比{st.median([x['sent_narr']/(x['band_narr'] or 1) for x in v]):.2f}"
              f"  数字{st.median([x['num_unit_per1k'] for x in v]):.2f}")
    print()
    apc = by.get(a2[0], []) + by.get(a2[1], [])
    z1 = bool(apc) and st.median([x["anadiplo"] for x in apc]) <= 1.5
    allv = [n for _, _, n in rows]
    dr = [x.get("de_run", 0) / x["band_de_run"] for x in allv if x.get("band_de_run")]
    sn = [x["sent_narr"] / x["band_narr"] for x in allv if x["band_narr"]]
    z2 = bool(dr) and st.median(dr) >= 0.85 and st.median(sn) >= 0.85
    z3 = st.median([x["notx_isy"] for x in allv]) <= 0.4
    z4 = band(st.median([x["num_unit_per1k"] for x in allv]), 1.11, 4.43)
    print(f"  {tag}1 顶针（{a2[0]}+{a2[1]}）中位 "
          f"{st.median([x['anadiplo'] for x in apc]) if apc else float('nan'):.2f}"
          f"（≤1.5，作者 0.62）-> {mark(z1)}")
    print(f"  {tag}2 的串比 {st.median(dr) if dr else float('nan'):.2f} / "
          f"句长比 {st.median(sn) if sn else float('nan'):.2f}"
          f"（均 ≥0.85；第 15 条 0.79/0.80）-> {mark(z2)}")
    print(f"  {tag}3 不是X是Y 中位 {st.median([x['notx_isy'] for x in allv]):.2f}（≤0.4）-> {mark(z3)}")
    print(f"  {tag}4 数字中位 {st.median([x['num_unit_per1k'] for x in allv]):.2f}"
          f"（1.11–4.43）-> {mark(z4)}")
    # {tag}5：组内 sd 与臂间差
    meds = {a: st.median([x["anadiplo"] for x in v]) for a, v in by.items()}
    sds = {a: _sd([x["anadiplo"] for x in v]) for a, v in by.items()}
    spread = (max(meds.values()) - min(meds.values())) if len(meds) > 1 else 0.0
    within = st.mean(sds.values()) if sds else 0.0
    z5 = within < spread
    print(f"  {tag}5 臂间差 {spread:.2f} / 组内 sd 均值 {within:.2f} -> "
          f"{'可分辨' if z5 else '不可分辨'}")
    if not z5:
        print("  !! {tag}5 未过：组内波动大于臂间差异，本轮不得就顶针下任何结论。")
    return 0


def ev_reg12(rows) -> int:
    """第 18 条：程度补语连用，抽象禁令 vs 负面示例。判据见 code/make_prompts_reg12.py。"""
    print("实验 18 · 程度补语连用（作者 0.01/千字、99.1% 窗口为 0；第 17 条 QB 1.96）")
    print(f"{'文件':<10}{'臂':>4}{'顶针':>7}{'程度补语':>9}{'的串比':>8}"
          f"{'句长比':>8}{'不是是':>7}{'数字':>7}")
    for stem, m, n in rows:
        print(f"{stem:<10}{m['arm']:>4}{n['anadiplo']:>7.2f}{n.get('degcomp', 0):>9.2f}"
              f"{n.get('de_run', 0) / (n.get('band_de_run') or 1):>8.2f}"
              f"{n['sent_narr'] / (n['band_narr'] or 1):>8.2f}"
              f"{n['notx_isy']:>7.2f}{n['num_unit_per1k']:>7.2f}")
    by = {}
    for _, m, n in rows:
        by.setdefault(m["arm"], []).append(n)
    print()
    for a, v in sorted(by.items()):
        print(f"  {a} n={len(v)}  顶针中位{st.median([x['anadiplo'] for x in v]):.2f}"
              f" sd{_sd([x['anadiplo'] for x in v]):.2f}"
              f"  程度补语{st.median([x.get('degcomp', 0) for x in v]):.2f}"
              f"  的串比{st.median([x.get('de_run',0)/(x.get('band_de_run') or 1) for x in v]):.2f}"
              f"  句长比{st.median([x['sent_narr']/(x['band_narr'] or 1) for x in v]):.2f}")
    print()
    allv = [n for _, _, n in rows]
    n1 = st.median([x["anadiplo"] for x in allv]) <= 1.5
    n2 = st.median([x.get("degcomp", 0) for x in allv]) <= 0.5
    n3 = st.median([x.get("de_run",0)/(x.get("band_de_run") or 1) for x in allv]) >= 0.85
    sn = st.median([x["sent_narr"]/(x["band_narr"] or 1) for x in allv])
    n4 = 0.85 <= sn <= 1.15
    n5 = st.median([x["notx_isy"] for x in allv]) <= 0.4
    n6 = band(st.median([x["num_unit_per1k"] for x in allv]), 1.11, 4.43)
    meds = {a: st.median([x["anadiplo"] for x in v]) for a, v in by.items()}
    spread = max(meds.values()) - min(meds.values())
    within = st.mean([_sd([x["anadiplo"] for x in v]) for v in by.values()])
    n7 = within < spread
    print(f"  N1 顶针 {st.median([x['anadiplo'] for x in allv]):.2f}（≤1.5）-> {mark(n1)}")
    print(f"  N2 程度补语 {st.median([x.get('degcomp',0) for x in allv]):.2f}"
          f"（≤0.5，作者 0.01）-> {mark(n2)}")
    print(f"  N3 的串比 "
          f"{st.median([x.get('de_run',0)/(x.get('band_de_run') or 1) for x in allv]):.2f}"
          f"（≥0.85）-> {mark(n3)}")
    print(f"  N4 句长比 {sn:.2f}（0.85–1.15）-> {mark(n4)}")
    print(f"  N5 不是X是Y {st.median([x['notx_isy'] for x in allv]):.2f}（≤0.4）-> {mark(n5)}")
    print(f"  N6 数字 {st.median([x['num_unit_per1k'] for x in allv]):.2f}"
          f"（1.11–4.43）-> {mark(n6)}")
    print(f"  N7 臂间差 {spread:.2f} / 组内 sd {within:.2f} -> "
          f"{'可分辨' if n7 else '不可分辨'}")
    return 0


def ev_reg13(rows) -> int:
    """第 19 条：位置指令替换顶针。判据见 code/make_prompts_reg13.py。"""
    print("实验 19 · 分句交界处用代词连词开头"
          "（作者：每边界顶针率 0.0107、代词起 21.4%、连词起 10.2%）")
    print(f"{'文件':<10}{'臂':>4}{'顶针率':>8}{'代词起':>8}{'连词起':>8}"
          f"{'顶针/千':>8}{'的串比':>8}{'句长比':>8}{'数字':>7}")
    for stem, m, n in rows:
        print(f"{stem:<10}{m['arm']:>4}{n['anad_rate']:>8.3f}{n['pron_share']:>8.1%}"
              f"{n['conj_share']:>8.1%}{n['anadiplo']:>8.2f}"
              f"{n.get('de_run', 0) / (n.get('band_de_run') or 1):>8.2f}"
              f"{n['sent_narr'] / (n['band_narr'] or 1):>8.2f}"
              f"{n['num_unit_per1k']:>7.2f}")
    by = {}
    for _, m, n in rows:
        by.setdefault(m["arm"], []).append(n)
    print()
    for a, v in sorted(by.items()):
        print(f"  {a} n={len(v)}  顶针率{st.median([x['anad_rate'] for x in v]):.3f}"
              f" sd{_sd([x['anad_rate'] for x in v]):.3f}"
              f"  代词{st.median([x['pron_share'] for x in v]):.1%}"
              f"  连词{st.median([x['conj_share'] for x in v]):.1%}"
              f"  的串比{st.median([x.get('de_run',0)/(x.get('band_de_run') or 1) for x in v]):.2f}"
              f"  句长比{st.median([x['sent_narr']/(x['band_narr'] or 1) for x in v]):.2f}")
    print()
    allv = [n for _, _, n in rows]
    p1 = st.median([x["anad_rate"] for x in allv]) <= 0.03
    p2 = st.median([x["pron_share"] for x in allv]) >= 0.18
    p3 = st.median([x.get("de_run",0)/(x.get("band_de_run") or 1) for x in allv]) >= 0.85
    sn = st.median([x["sent_narr"]/(x["band_narr"] or 1) for x in allv])
    p4 = 0.85 <= sn <= 1.15
    p5 = st.median([x["notx_isy"] for x in allv]) <= 0.4
    p6 = band(st.median([x["num_unit_per1k"] for x in allv]), 1.11, 4.43)
    meds = {a: st.median([x["anad_rate"] for x in v]) for a, v in by.items()}
    spread = max(meds.values()) - min(meds.values())
    within = st.mean([_sd([x["anad_rate"] for x in v]) for v in by.values()])
    p7 = within < spread
    print(f"  P1 每边界顶针率 {st.median([x['anad_rate'] for x in allv]):.3f}"
          f"（≤0.03，作者 0.011）-> {mark(p1)}")
    print(f"  P2 代词起头 {st.median([x['pron_share'] for x in allv]):.1%}"
          f"（≥18%，作者 21.4%）-> {mark(p2)}")
    print(f"  P3 的串比 "
          f"{st.median([x.get('de_run',0)/(x.get('band_de_run') or 1) for x in allv]):.2f}"
          f"（≥0.85）-> {mark(p3)}")
    print(f"  P4 句长比 {sn:.2f}（0.85–1.15）-> {mark(p4)}")
    print(f"  P5 不是X是Y {st.median([x['notx_isy'] for x in allv]):.2f}（≤0.4）-> {mark(p5)}")
    print(f"  P6 数字 {st.median([x['num_unit_per1k'] for x in allv]):.2f}"
          f"（1.11–4.43）-> {mark(p6)}")
    print(f"  P7 臂间差 {spread:.3f} / 组内 sd {within:.3f} -> "
          f"{'可分辨' if p7 else '不可分辨'}")
    if p1 and p2:
        print("  !! Q1：位置指令在第二根轴上同样有效，下一轮转稳健性检验。")
    elif p2 and not p1:
        print("  !! Q2：代词补上了，顶针由别的形式顶替，下一轮切残余。")
    elif not p2:
        print("  !! Q3：位置指令在这根轴上无效，下一轮放弃指令路线转锚段法。")
    return 0


def ev_reg14(rows) -> int:
    """第 20 条：少样本锚段 vs 指令路线。主判据是同时达标轴数（取舍面）。"""
    print("实验 20 · 锚段对比指令（作者：顶针率 0.0107、的串比 1.00、句长比 1.00）")
    print(f"{'文件':<10}{'臂':>4}{'顶针率':>8}{'的串比':>8}{'句长比':>8}"
          f"{'代词起':>8}{'连词起':>8}{'顶针/千':>8}{'数字':>7}")
    for stem, m, n in rows:
        print(f"{stem:<10}{m['arm']:>4}{n['anad_rate']:>8.3f}"
              f"{n.get('de_run', 0) / (n.get('band_de_run') or 1):>8.2f}"
              f"{n['sent_narr'] / (n['band_narr'] or 1):>8.2f}"
              f"{n['pron_share']:>8.1%}{n['conj_share']:>8.1%}"
              f"{n['anadiplo']:>8.2f}{n['num_unit_per1k']:>7.2f}")
    by = {}
    for _, m, n in rows:
        by.setdefault(m["arm"], []).append(n)
    print()
    best = ("", -1)
    for a, v in sorted(by.items()):
        r1 = st.median([x["anad_rate"] for x in v]) <= 0.03
        r2 = st.median([x.get("de_run",0)/(x.get("band_de_run") or 1) for x in v]) >= 0.85
        sn = st.median([x["sent_narr"]/(x["band_narr"] or 1) for x in v])
        r3 = 0.85 <= sn <= 1.15
        cnt = sum([r1, r2, r3])
        if cnt > best[1]:
            best = (a, cnt)
        print(f"  {a} n={len(v)}  R7 三轴过 {cnt}/3"
              f"（顶针 {st.median([x['anad_rate'] for x in v]):.3f} "
              f"{'过' if r1 else '未过'}｜的串 {st.median([x.get('de_run',0)/(x.get('band_de_run') or 1) for x in v]):.2f} "
              f"{'过' if r2 else '未过'}｜句长 {sn:.2f} {'过' if r3 else '未过'}）")
    allv = [n for _, _, n in rows]
    r4 = st.median([x["notx_isy"] for x in allv]) <= 0.4
    r5 = band(st.median([x["num_unit_per1k"] for x in allv]), 1.11, 4.43)
    meds = {a: st.median([x["anad_rate"] for x in v]) for a, v in by.items()}
    spread = max(meds.values()) - min(meds.values())
    within = st.mean([_sd([x["anad_rate"] for x in v]) for v in by.values()])
    print()
    print(f"  R4 不是X是Y {st.median([x['notx_isy'] for x in allv]):.2f}（≤0.4）-> {mark(r4)}")
    print(f"  R5 数字 {st.median([x['num_unit_per1k'] for x in allv]):.2f}"
          f"（1.11–4.43）-> {mark(r5)}")
    print(f"  R6 臂间差 {spread:.3f} / 组内 sd {within:.3f} -> "
          f"{'可分辨' if within < spread else '不可分辨'}")
    print(f"  R7 最优臂 {best[0]}（三轴过 {best[1]}/3）")
    if best[0] != "XA" and best[1] >= 2:
        print("  !! S1：锚段突破了指令的取舍面，第 21 条用它做最终配方。")
    elif best[1] <= 1:
        print("  !! S2：三者都只过一条或更少，指令路线与锚段都未解决取舍面，如实写进报告。")
    return 0


def ev_reg15(rows) -> int:
    """第 21 条：量化指令最终配方。主判据 T6=三轴同时达标数。"""
    print("实验 21 · 量化指令最终配方（作者：顶针率 0.0107、的串比 1.00、句长比 1.00）")
    print(f"{'文件':<10}{'臂':>4}{'顶针率':>8}{'的串比':>8}{'句长比':>8}"
          f"{'代词起':>8}{'连词起':>8}{'顶针/千':>8}{'数字':>7}")
    for stem, m, n in rows:
        print(f"{stem:<10}{m['arm']:>4}{n['anad_rate']:>8.3f}"
              f"{n.get('de_run', 0) / (n.get('band_de_run') or 1):>8.2f}"
              f"{n['sent_narr'] / (n['band_narr'] or 1):>8.2f}"
              f"{n['pron_share']:>8.1%}{n['conj_share']:>8.1%}"
              f"{n['anadiplo']:>8.2f}{n['num_unit_per1k']:>7.2f}")
    by = {}
    for _, m, n in rows:
        by.setdefault(m["arm"], []).append(n)
    print()
    res = {}
    for a, v in sorted(by.items()):
        r1v = st.median([x["anad_rate"] for x in v])
        r2v = st.median([x.get("de_run",0)/(x.get("band_de_run") or 1) for x in v])
        r3v = st.median([x["sent_narr"]/(x["band_narr"] or 1) for x in v])
        r1, r2, r3 = r1v <= 0.03, r2v >= 0.85, 0.85 <= r3v <= 1.15
        res[a] = (r1v, r2v, r3v, sum([r1, r2, r3]))
        print(f"  {a} n={len(v)}  顶针率 {r1v:.3f}{'过' if r1 else '未过'}"
              f"｜的串 {r2v:.2f}{'过' if r2 else '未过'}"
              f"｜句长 {r3v:.2f}{'过' if r3 else '未过'}"
              f"｜**三轴过 {res[a][3]}/3**")
    allv = [n for _, _, n in rows]
    t4 = st.median([x["notx_isy"] for x in allv]) <= 0.4
    t5 = band(st.median([x["num_unit_per1k"] for x in allv]), 1.11, 4.43)
    meds = {a: st.median([x["anad_rate"] for x in v]) for a, v in by.items()}
    spread = max(meds.values()) - min(meds.values())
    within = st.mean([_sd([x["anad_rate"] for x in v]) for v in by.values()])
    print()
    print(f"  T4 不是X是Y {st.median([x['notx_isy'] for x in allv]):.2f}（≤0.4）-> {mark(t4)}")
    print(f"  T5 数字 {st.median([x['num_unit_per1k'] for x in allv]):.2f}"
          f"（1.11–4.43）-> {mark(t5)}")
    print(f"  T7 臂间差 {spread:.3f} / 组内 sd {within:.3f} -> "
          f"{'可分辨' if within < spread else '不可分辨'}")
    win = max(res, key=lambda a: res[a][3])
    print(f"  T6 三轴过最多者：{win}（{res[win][3]}/3）  三轴全过者："
          f"{[a for a in res if res[a][3] == 3] or '无'}")
    return 0


def _axes3(n):
    dr = n.get("de_run", 0) / (n.get("band_de_run") or 1)
    sl = n["sent_narr"] / (n["band_narr"] or 1)
    return (n["anad_rate"] <= 0.03, 0.85 <= dr <= 1.15, 0.85 <= sl <= 1.15), dr, sl


def ev_reg16(rows) -> int:
    """第 22 条：封堵「垫连词再重复」的绕过路径。"""
    print("实验 22 · 封堵绕过路径（作者：顶针率 0.0107、的串 1.00、句长 1.00）")
    print(f"{'文件':<10}{'臂':>4}{'顶针率':>8}{'的串比':>8}{'句长比':>8}"
          f"{'代词起':>8}{'连词起':>8}{'三轴':>6}{'数字':>7}")
    resid = {}
    for stem, m, n in rows:
        w, dr, sl = _axes3(n)
        _p = Path(__file__).resolve().parent.parent / "results" / "samples_reg16" / f"{stem}.md"
        resid[stem] = residual_types(_p.read_text(encoding="utf-8", errors="replace"))
        print(f"{stem:<10}{m['arm']:>4}{n['anad_rate']:>8.3f}{dr:>8.2f}{sl:>8.2f}"
              f"{n['pron_share']:>8.1%}{n['conj_share']:>8.1%}"
              f"{sum(w):>5}/3{n['num_unit_per1k']:>7.2f}")
    by = {}
    for _, m, n in rows:
        by.setdefault(m["arm"], []).append(n)
    print()
    for a, v in sorted(by.items()):
        cnt = sum(1 for x in v if sum(_axes3(x)[0]) == 3)
        print(f"  {a} n={len(v)}  顶针率中位 {st.median([x['anad_rate'] for x in v]):.3f}"
              f"  的串 {st.median([_axes3(x)[1] for x in v]):.2f}"
              f"  句长 {st.median([_axes3(x)[2] for x in v]):.2f}"
              f"  三轴全过 {cnt}/{len(v)}")
    allv = [n for _, _, n in rows]
    nfull = sum(1 for x in allv if sum(_axes3(x)[0]) == 3)
    y1 = st.median([x["anad_rate"] for x in allv]) <= 0.03
    y4 = st.median([x["notx_isy"] for x in allv]) <= 0.4
    y5 = band(st.median([x["num_unit_per1k"] for x in allv]), 1.11, 4.43)
    y6 = nfull >= 3
    meds = {a: st.median([x["anad_rate"] for x in v]) for a, v in by.items()}
    spread = max(meds.values()) - min(meds.values())
    within = st.mean([_sd([x["anad_rate"] for x in v]) for v in by.values()])
    print()
    print(f"  Y1 顶针率 {st.median([x['anad_rate'] for x in allv]):.3f}（≤0.03）-> {mark(y1)}")
    print(f"  Y4 不是X是Y {st.median([x['notx_isy'] for x in allv]):.2f} -> {mark(y4)}")
    print(f"  Y5 数字 {st.median([x['num_unit_per1k'] for x in allv]):.2f} -> {mark(y5)}")
    print(f"  Y6 三轴全过 {nfull}/{len(allv)}（≥3）-> {mark(y6)}")
    print(f"  Y7 臂间差 {spread:.3f} / 组内 sd {within:.3f} -> "
          f"{'可分辨' if within < spread else '不可分辨'}")
    agg = {}
    for c in resid.values():
        for k, v in c.items():
            agg[k] = agg.get(k, 0) + v
    tot = sum(agg.values())
    if tot:
        print(f"  Y8 残余 {tot} 处构成：" + "｜".join(
            f"{k} {v} 处 {v/tot:.1%}" for k, v in
            sorted(agg.items(), key=lambda x: -x[1]) if v))
        share = agg.get("名词裸接", 0) / tot
        print(f"     名词裸接占比 {share:.1%}（第 21 条 78.8%，目标 <50%）-> "
              f"{mark(share < 0.5)}")
    return 0


def _clause_stats(t):
    from metrics import sentences as _S
    from repetition_probe import clauses as _C
    ss = [x for x in _S(t) if len(x) > 0]
    if not ss: return float("nan"), float("nan")
    n = sum(len(_C(x)) for x in ss)
    ch = sum(len(x) for x in ss)
    return n / len(ss), ch / n if n else float("nan")


def ev_reg17(rows) -> int:
    """第 23 条：每句分句数 2–3 / 3–4 / 4 左右，其余全同。"""
    D = Path(__file__).resolve().parent.parent / "results" / "samples_reg17"
    print("实验 23 · 每句分句数的剂量（作者无对白带：每句 3.37 个分句、每分句 12.6 字）")
    print(f"{'文件':<10}{'臂':>4}{'顶针率':>8}{'的串比':>8}{'句长比':>8}"
          f"{'分句/句':>9}{'字/分句':>9}{'三轴':>6}{'数字':>7}")
    by = {}
    for stem, m, n in rows:
        t = (D / f"{stem}.md").read_text(encoding="utf-8", errors="replace")
        cn, cl = _clause_stats(t)
        w, dr, sl = _axes3(n)
        by.setdefault(m["arm"], []).append((n, dr, sl, cn, cl))
        print(f"{stem:<10}{m['arm']:>4}{n['anad_rate']:>8.3f}{dr:>8.2f}{sl:>8.2f}"
              f"{cn:>9.2f}{cl:>9.1f}{sum(w):>5}/3{n['num_unit_per1k']:>7.2f}")
    print()
    for a in sorted(by):
        v = by[a]
        cnt = sum(1 for x in v if sum(_axes3(x[0])[0]) == 3)
        print(f"  {a} n={len(v)}  顶针率 {st.median([x[0]['anad_rate'] for x in v]):.3f}"
              f"  的串 {st.median([x[1] for x in v]):.2f}"
              f"  句长 {st.median([x[2] for x in v]):.2f}"
              f"  分句/句 {st.mean([x[3] for x in v]):.2f}"
              f"  三轴全过 {cnt}/{len(v)}")
    allv = [x[0] for a in by for x in by[a]]
    nfull = sum(1 for a in by for x in by[a] if sum(_axes3(x[0])[0]) == 3)
    y1 = st.median([x["anad_rate"] for x in allv]) <= 0.03
    y4 = st.median([x["notx_isy"] for x in allv]) <= 0.4
    y5 = band(st.median([x["num_unit_per1k"] for x in allv]), 1.11, 4.43)
    print()
    print(f"  Z1 顶针率 {st.median([x['anad_rate'] for x in allv]):.3f}（≤0.03）-> {mark(y1)}")
    print(f"  Z4 不是X是Y {st.median([x['notx_isy'] for x in allv]):.2f} -> {mark(y4)}")
    print(f"  Z5 数字 {st.median([x['num_unit_per1k'] for x in allv]):.2f} -> {mark(y5)}")
    print(f"  Z6 三轴全过 {nfull}/{len(allv)}（≥3）-> {mark(nfull >= 3)}")
    meds = {a: st.median([x[0]["anad_rate"] for x in by[a]]) for a in by}
    spread = max(meds.values()) - min(meds.values())
    within = st.mean([_sd([x[0]["anad_rate"] for x in by[a]]) for a in by])
    print(f"  Z7 臂间差 {spread:.3f} / 组内 sd {within:.3f} -> "
          f"{'可分辨' if within < spread else '不可分辨'}")
    return 0


def ev_reg18(rows, d="samples_reg18", title="实验 24 · 分语域配方") -> int:
    """分语域配方：每臂对应一个场景，看场景内三轴是否同时进带。"""
    D = Path(__file__).resolve().parent.parent / "results" / d
    print(title + "（作者无对白带：分句/句 3.37、字/分句 12.6、的串 6.31/千字）")
    print(f"{'文件':<10}{'臂':>4}{'顶针率':>8}{'的串比':>8}{'句长比':>8}"
          f"{'分句/句':>9}{'字/分句':>9}{'三轴':>6}{'数字':>7}")
    by = {}
    for stem, m, n in rows:
        t = (D / f"{stem}.md").read_text(encoding="utf-8", errors="replace")
        cn, cl = _clause_stats(t)
        w, dr, sl = _axes3(n)
        by.setdefault(m["arm"], []).append((n, dr, sl, cn, cl))
        print(f"{stem:<10}{m['arm']:>4}{n['anad_rate']:>8.3f}{dr:>8.2f}{sl:>8.2f}"
              f"{cn:>9.2f}{cl:>9.1f}{sum(w):>5}/3{n['num_unit_per1k']:>7.2f}")
    print()
    ok = {}
    for a in sorted(by):
        v = by[a]
        cnt = sum(1 for x in v if sum(_axes3(x[0])[0]) == 3)
        z = st.median([x[0]["anad_rate"] for x in v])
        dr = st.median([x[1] for x in v]); sl = st.median([x[2] for x in v])
        ok[a] = (z <= 0.03, 0.85 <= dr <= 1.15, 0.85 <= sl <= 1.15)
        print(f"  {a} n={len(v)}  顶针率 {z:.3f}  的串 {dr:.2f}  句长 {sl:.2f}"
              f"  分句/句 {st.mean([x[3] for x in v]):.2f}"
              f"  三轴全过 {cnt}/{len(v)}")
    allv = [x[0] for a in by for x in by[a]]
    print()
    for a in sorted(ok):
        print(f"  {a} 场景内：顶针{'√' if ok[a][0] else '×'}"
              f" 的串{'√' if ok[a][1] else '×'} 句长{'√' if ok[a][2] else '×'}"
              f" -> {sum(ok[a])}/3")
    print(f"  数字 {st.median([x['num_unit_per1k'] for x in allv]):.2f}"
          f"（1.11–4.43）-> {mark(band(st.median([x['num_unit_per1k'] for x in allv]), 1.11, 4.43))}")
    print(f"  不是X是Y {st.median([x['notx_isy'] for x in allv]):.2f}（≤0.4）-> "
          f"{mark(st.median([x['notx_isy'] for x in allv]) <= 0.4)}")
    return 0


def _sd(xs):
    return st.pstdev(xs) if len(xs) > 1 else 0.0


def main() -> int:
    which = (sys.argv[1] if len(sys.argv) > 1 else "all").lower()
    table = {"reg6": ("samples_reg6", ev_reg6), "reg7": ("samples_reg7", ev_reg7),
             "reg8": ("samples_reg8", ev_reg8), "reg9": ("samples_reg9", ev_reg9),
             "reg10": ("samples_reg10",
                       lambda r: ev_rep(r, ("PA", "PC"), "Z", "实验 16 · 顶针的替代品")),
             "reg12": ("samples_reg12", ev_reg12),
             "reg13": ("samples_reg13", ev_reg13),
             "reg14": ("samples_reg14", ev_reg14),
             "reg15": ("samples_reg15", ev_reg15),
             "reg16": ("samples_reg16", ev_reg16),
             "reg17": ("samples_reg17", ev_reg17),
             "reg18": ("samples_reg18", ev_reg18),
             "reg20": ("samples_reg20",
                       lambda r: ev_reg18(r, "samples_reg20",
                                          "实验 26 · 指令与指标对齐")),
             "reg19": ("samples_reg19",
                       lambda r: ev_reg18(r, "samples_reg19",
                                          "实验 25 · 正向区间的嵌定语数量")),
             "reg11": ("samples_reg11",
                       lambda r: ev_rep(r, ("QA", "QC"), "W", "实验 17 · 禁令指到机制上"))}
    todo = list(table) if which == "all" else [which]
    rc = 0
    for w in todo:
        if w not in table:
            print(f"未知实验 {w}；可用 reg6 / reg7 / reg8 / all")
            return 2
        arm, fn = table[w]
        _, rows = load(arm)
        print("=" * 66)
        if not rows:
            print(f"{w}: {arm} 还没有样本（或不足 300 字），跳过")
            continue
        print(f"{w} · {len(rows)} 份 · 目录 results/{arm}")
        print("=" * 66)
        rc |= fn(rows)
        print()
    return rc


if __name__ == "__main__":
    sys.exit(main())
