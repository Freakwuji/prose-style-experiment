# -*- coding: utf-8 -*-
"""R343 阶段A 打分（v2 · 双向打分）：item 级胜率 + 单样本 t(5) + 位置偏置 + 可靠性。

判据仍是 `plans/207` §五 原样（**只换测量工具，不动判据**）：
    主判据  win(q,mid) > 50% 且 t(5) > 2.57      （距离 0.60）
    次判据  win(q,nq)  > 50% 且 t(5) > 2.57      （距离 0.26）
    单调性  win(q,mid) ≥ win(q,nq) 且 ≥ win(q,rep)
    MDE     2.57 × SD / √6；SD=.15 时 ≈ +0.157 ⇒ 胜率 ≳66% 才可读。

口径：
    - 每次观测给「a 段 vs b 段」一个胜负：sa>sb 记 1，sa=sb 记 0.5，sa<sb 记 0；
    - 每个 item 在 3 persona × 2 顺序 共 6 次观测上聚合，再对 6 个 item 求均值
      —— 尊重聚类，不把观测当独立样本；
    - 位置偏置 = 「a 在甲位」与「a 在乙位」两组胜率之差（>10pp 报警）；
    - 可靠性 = 同 persona 同 item 在两个顺序下是否指向同一 arm（same_arm）。

用法：python -X utf8 code/qq_score.py
"""
from __future__ import annotations

import json
import math
import sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
VOTES = ROOT / "results" / "qq_votes_score.json"
ITEMS = ROOT / "results" / "qq_items.json"
OUT = ROOT / "results" / "qq_score.json"

T_CRIT = 2.5706
MDE_SD = 0.15
FORMS = ["qq_nq", "qq_rep", "qq_mid"]
DIST = {"qq_nq": 0.26, "qq_rep": 0.27, "qq_mid": 0.60}

try:
    from scipy import stats as _st

    def p2(t: float, df: int) -> float:
        return float(2.0 * _st.t.sf(abs(t), df))

    SCIPY = True
except Exception:                                      # noqa: BLE001
    def p2(t: float, df: int) -> float:
        return float(math.erfc(abs(t) / math.sqrt(2)))

    SCIPY = False


def mean(xs):
    return sum(xs) / len(xs) if xs else float("nan")


def sd(xs):
    if len(xs) < 2:
        return float("nan")
    m = mean(xs)
    return math.sqrt(sum((x - m) ** 2 for x in xs) / (len(xs) - 1))


def obs_win(v: dict) -> float | None:
    sa, sb = v.get("score_a"), v.get("score_b")
    if sa is None or sb is None:
        return None
    return 1.0 if sa > sb else (0.5 if sa == sb else 0.0)


def form_stats(votes: list[dict], items_doc: dict, form: str) -> dict | None:
    a1 = items_doc["forms"][form]["pair"][0]
    fv = [v for v in votes if v["form"] == form]
    if not fv:
        return None
    good = [v for v in fv if obs_win(v) is not None]
    bad = len(fv) - len(good)

    print(f"\n── {form} ｜ 距离 {DIST[form]:.2f} ｜ {a1} vs {items_doc['forms'][form]['pair'][1]}"
          f" ｜ 观测 {len(fv)}（可用 {len(good)}，解析失败 {bad}）")

    rows, wins = [], []
    for item in items_doc["forms"][form]["items"]:
        iv = [v for v in good if v["item"] == item["id"]]
        if not iv:
            rows.append({"id": item["id"], "n": 0, "rate": None})
            print(f"   {item['id']}: 无可用观测")
            continue
        ws = [obs_win(v) for v in iv]
        w = mean(ws)
        wins.append(w)
        da = mean([v["score_a"] - v["score_b"] for v in iv])
        rows.append({"id": item["id"], "n": len(iv), "rate": round(w, 4),
                     "mean_score_a": round(mean([v["score_a"] for v in iv]), 3),
                     "mean_score_b": round(mean([v["score_b"] for v in iv]), 3),
                     "mean_diff": round(da, 3)})
        print(f"   {item['id']}: 胜率 {w:6.1%}（{len(iv)} 观测）｜ "
              f"a 分 {rows[-1]['mean_score_a']:.2f} vs b 分 {rows[-1]['mean_score_b']:.2f}")

    if not wins:
        return {"pair": items_doc["forms"][form]["pair"], "distance": DIST[form],
                "n_obs": len(fv), "win_mean": None, "items": rows,
                "note": "无可用观测"}

    m, s, n = mean(wins), sd(wins), len(wins)
    if s > 0:
        t = (m - 0.5) / (s / math.sqrt(n))
        p = p2(t, n - 1)
    else:
        t = float("inf") if m > 0.5 else (float("-inf") if m < 0.5 else 0.0)
        p = 0.0 if m != 0.5 else 1.0
    mde = T_CRIT * (s if s > 0 else MDE_SD) / math.sqrt(n)

    # 位置偏置：a 在甲位 vs 乙位的胜率
    g0 = [obs_win(v) for v in good if v["order"] == 0]
    g1 = [obs_win(v) for v in good if v["order"] == 1]
    w0, w1 = mean(g0), mean(g1)
    pos_gap = abs(w0 - w1) * 100 if (g0 and g1) else float("nan")

    # 可靠性：同 persona 同 item 的两个顺序是否指向同一 arm（平票不计）
    pair = defaultdict(list)
    for v in good:
        pair[(v["persona"], v["item"])].append(obs_win(v))
    full = [p for p in pair.values() if len(p) == 2]
    flippable = [p for p in full if p[0] != 0.5 and p[1] != 0.5]
    same = sum(1 for p in flippable if (p[0] > 0.5) == (p[1] > 0.5))
    ties = len(full) - len(flippable)

    print(f"   ── item 均值 {m:.3f} ｜ SD {s:.3f} ｜ t({n-1}) = "
          + (f"{t:.3f}" if math.isfinite(t) else ("+inf" if t > 0 else "-inf"))
          + f" ｜ p = {p:.4f} ｜ MDE ±{mde:.3f}")
    print(f"   ── 位置偏置：a在甲位 {w0:.1%} vs 乙位 {w1:.1%} ｜ 差 {pos_gap:.1f}pp"
          + ("  ⚠>10pp" if pos_gap == pos_gap and pos_gap > 10 else ""))
    print(f"   ── 换位一致性：{same}/{len(flippable)} 指向同一 arm"
          + (f"（另有平票 {ties} 组）" if ties else "")
          + ("" if s > 0 else "  ⚠ item 间零方差"))

    per_persona = {}
    for pk in sorted({v["persona"] for v in good}):
        pw = [obs_win(v) for v in good if v["persona"] == pk]
        per_persona[pk] = round(mean(pw), 4) if pw else None

    return {"pair": items_doc["forms"][form]["pair"], "distance": DIST[form],
            "n_obs": len(fv), "n_usable": len(good), "n_bad": bad,
            "win_mean": round(m, 4), "win_sd": round(s, 4),
            "t": (round(t, 4) if math.isfinite(t) else None),
            "t_infinite": (not math.isfinite(t)), "p": round(p, 5), "df": n - 1,
            "mde": round(mde, 4),
            "win_side_a": (round(w0, 4) if w0 == w0 else None),
            "win_side_b": (round(w1, 4) if w1 == w1 else None),
            "pos_gap_pp": (round(pos_gap, 2) if pos_gap == pos_gap else None),
            "flip_pairs": len(flippable), "flip_same_arm": same,
            "per_persona": per_persona, "items": rows}


def main() -> int:
    if not VOTES.exists():
        print("!! 没有 results/qq_votes_score.json，先跑 code/qq_judge.py")
        return 2
    vd = json.loads(VOTES.read_text(encoding="utf-8"))
    items_doc = json.loads(ITEMS.read_text(encoding="utf-8"))
    votes = vd["votes"]
    st = vd["stats"]
    print(f"== R343 阶段A 打分（双向打分）==  观测 {len(votes)} 条 ｜ "
          f"input {st.get('prompt_tokens',0):,} / output {st.get('completion_tokens',0):,} / "
          f"reasoning {st.get('reasoning_tokens',0):,} tok"
          + ("" if SCIPY else "  ⚠ scipy 缺失，p 用正态近似"))

    report = {"tag": "qq_score", "protocol": "v2 双向打分", "n_votes": len(votes),
              "model": vd["meta"].get("model"), "forms": {}}
    for form in FORMS:
        stt = form_stats(votes, items_doc, form)
        if stt:
            report["forms"][form] = stt

    print("\n== 预注册判定（plans/207 §五）==")
    w = {f: report["forms"].get(f, {}).get("win_mean") for f in FORMS}
    t_ = {f: report["forms"].get(f, {}).get("t") for f in FORMS}

    def sh(f):
        return (f"{f} {w[f]:.3f}" if w.get(f) is not None else f"{f} n/a")

    def sht(f):
        if t_.get(f) is None:
            return f"{f} n/a"
        return f"{f} {t_[f]:.2f}"

    print("   胜率：" + " ｜ ".join(sh(f) for f in FORMS))
    print("   t(5)：" + " ｜ ".join(sht(f) for f in FORMS))

    def sig(f):
        return w.get(f) is not None and w[f] > 0.5 and t_.get(f) is not None and t_[f] > T_CRIT

    prim, sec = sig("qq_mid"), sig("qq_nq")
    have = all(w.get(f) is not None for f in FORMS)
    mono = have and w["qq_mid"] >= w["qq_nq"] and w["qq_mid"] >= w["qq_rep"]
    if have:
        print(f"      实测 mid {w['qq_mid']:.3f} ｜ nq {w['qq_nq']:.3f} ｜ rep {w['qq_rep']:.3f}")

    print(f"   主判据 win(q,mid) > .5 且 t>2.57 → {'成立' if prim else '不成立'}")
    print(f"   次判据 win(q,nq)  > .5 且 t>2.57 → {'成立' if sec else '不成立'}")
    print(f"   单调性 mid ≥ nq 且 mid ≥ rep → {'成立' if mono else ('不成立' if have else '缺数据')}")

    if prim and mono:
        verdict = "指标距离可被人感知 ⇒ 指标路线获得构造效度支持"
    elif prim and not mono:
        verdict = "判官只对明显机器腔敏感、不对指标距离敏感（阈值效应）"
    elif w.get("qq_mid") is not None and w["qq_mid"] > 0.5:
        verdict = "不可判（>50% 但未过 2.57 或 <66%）⇒ 需更大 n，不许报『无差异』"
    else:
        verdict = "指标与人的感知脱钩 ⇒ 指标路线降级为『内部一致性工具』，需转向"
    print(f"   ⇒ 结论：{verdict}")
    if not sec:
        print("     次判据不显著 ⇒ 只能说『细差异低于 MDE』，不能说『无差异』。")

    report.update({"verdict": verdict, "primary": prim, "secondary": sec,
                   "monotone": mono, "t_crit": T_CRIT, "mde_assumed_sd": MDE_SD})
    OUT.write_text(json.dumps(report, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"\n→ {OUT}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
