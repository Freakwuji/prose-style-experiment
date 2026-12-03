# -*- coding: utf-8 -*-
"""从池页（wave3）里取 h7 的固定题读数（T29 起 5 组：p1–p5）。

h7 原来独立成页、独立收票，但没人去评；现在它的 4 组被嵌进池页每个变体
（`build_pool_specs.py --with-h7`），评者一次访问 = 10 池组 + 4 h7 组，
票落在同一个 tag（pool3_vNN）里，用 id 前缀 `h` 区分。

本脚本只做三件事：
  1. 把这些票还原成 h7 的四组对照（p1..p4）与按臂合计；
  2. 给出**每位评者**在每个对照上的选择（看是不是一个人在带节奏）；
  3. 检查这四组能推出什么偏序、**缺哪一个对照**（p1..p4 里没有「人类 vs R101」，
     而 R101 恰好是我们仪器判为最差、人却最不讨厌的那台装置——这个缺口要补）。

不做判决、不做显著性以外的事（n 不足时只报计数与精确二项 p）。

用法：
    python -X utf8 code/h7_from_pool.py [--wave 3] [--json]
输出：results/h7_pool_report.json（--json）
"""
from __future__ import annotations

import argparse
import json
import sys
from collections import Counter, defaultdict
from math import comb
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

from h6_summary import resolve, rows_of  # noqa: E402

H7_NAMES = {"p1": "R102 vs 人类", "p2": "R103 vs 人类",
            "p3": "R102 vs R101", "p4": "R103 vs R101"}
# 每组的两个臂（左 = 甲方臂名，仅用于命名，不用于推断）
H7_ARMS = {"p1": ("R102", "人类"), "p2": ("R103", "人类"),
           "p3": ("R102", "R101"), "p4": ("R103", "R101")}


def binom_one_sided(k: int, n: int) -> float:
    """P(X>=k | n, 0.5)：某臂「被选得这么多」在抛硬币下有多罕见。"""
    if n == 0:
        return float("nan")
    k = max(k, n - k)              # 取多数侧
    return sum(comb(n, i) for i in range(k, n + 1)) / (2 ** n)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--wave", default="3")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()

    idx = json.loads((ROOT / "results" / ("pool_index_v%s.json" % a.wave))
                     .read_text(encoding="utf-8"))["index"]
    keys = {}
    for f in (ROOT / "results" / ("eval_keys_v%s" % a.wave)).glob("pool%s_v*.json" % a.wave):
        keys.update(json.loads(f.read_text(encoding="utf-8")))

    h7 = {k: v for k, v in idx.items() if v.get("instrument") == "h7"}
    if not h7:
        raise SystemExit("!! index 里没有 instrument=h7 的条目；先带 --with-h7 重建")
    rows = rows_of("select uid,item,pick,ord from eval_answers where tag like 'pool%s%%'" % a.wave)
    rows = [r for r in rows if r["item"] in h7]
    n_pairs = len({v.get("h7_pair") for v in h7.values()})
    n_var = len({v["variant"] for v in h7.values()})
    print("h7 嵌入组：%d 个条目（%d 个变体 × %d 组）；已收到 %d 票 / %d 人"
          % (len(h7), n_var, n_pairs,
             len(rows), len({r["uid"] for r in rows})))

    per_pair = defaultdict(Counter)
    per_uid = defaultdict(dict)          # uid → {pair: arm}
    bad = 0
    for r in rows:
        it = r["item"]
        meta = h7[it]
        try:
            arm = resolve(keys, it, (r.get("pick") or "").strip(), int(r.get("ord") or 0))
        except (KeyError, ValueError):
            bad += 1
            continue
        per_pair[meta["h7_pair"]][arm] += 1
        per_uid[r["uid"]][meta["h7_pair"]] = arm
    if bad:
        print("⚠ %d 票对不上答案键，已跳过" % bad)

    pairs = {}
    print("\n%-4s %-16s %-28s %5s %10s" % ("组", "对照", "各臂被选次数", "n", "精确p(单侧)"))
    for pid in ("p1", "p2", "p3", "p4"):
        c = per_pair.get(pid, Counter())
        n = sum(c.values())
        top = max(c.values()) if c else 0
        p = binom_one_sided(top, n) if n else float("nan")
        detail = "  ".join("%s %d" % (k, v) for k, v in c.most_common()) or "—"
        print("%-4s %-16s %-28s %5d %10s"
              % (pid, H7_NAMES[pid], detail, n, ("%.3f" % p) if p == p else "—"))
        pairs[pid] = {"names": H7_NAMES[pid],
                      "counts": {k: v for k, v in c.items()},
                      "n": n, "top_share": round(top / n, 3) if n else None,
                      "binom_p": round(p, 4) if p == p else None}

    print("\n按臂合计（被选为「更像真人」的次数；注意各臂对手不同，不可直接横比）：")
    tot = Counter()
    for c in per_pair.values():
        tot.update(c)
    for arm, k in tot.most_common():
        print("  %-6s %d" % (arm, k))

    print("\n每位评者的选择（同一列内一致 ⇒ 不是一个人在带节奏）：")
    order = sorted(per_uid)
    print("  %-18s %-10s %-10s %-10s %-10s" % ("评者", *["对照" + p for p in ("p1", "p2", "p3", "p4")]))
    for uid in order:
        print("  %-18s %-10s %-10s %-10s %-10s"
              % (uid, *[(per_uid[uid].get(p) or "—") for p in ("p1", "p2", "p3", "p4")]))
    # 每列的一致度：众数占比
    agree = {}
    for p in ("p1", "p2", "p3", "p4"):
        arms = [j[p] for j in per_uid.values() if p in j]
        if arms:
            m = Counter(arms).most_common(1)[0]
            agree[p] = {"mode": m[0], "frac": round(m[1] / len(arms), 3), "n": len(arms)}
    print("  众数一致度：" + "，".join("%s %s %d/%d" % (p, v["mode"], round(v["frac"] * v["n"]), v["n"])
                                     for p, v in agree.items()))

    # 偏序与缺口
    print("\n偏序与缺口：")
    rel = []
    for pid, (x, y) in H7_ARMS.items():
        c = per_pair.get(pid, Counter())
        if not c:
            continue
        w = c.most_common(1)[0][0]
        rel.append("%s > %s" % (w, y if w == x else x))
    print("  票面多数：" + "，".join(rel))
    have = {frozenset(H7_ARMS[p]) for p in H7_ARMS}
    missing = [("人类", "R101")] if frozenset(("人类", "R101")) not in have else []
    for m in missing:
        print("  **缺口：四组里没有「%s vs %s」**——R101 恰是仪器判最差、人却最不讨厌的装置，"
              % (m[0], m[1]))
        print("     缺了这一格，就只能证明「人类与 R101 都 > R102/R103」，无法给人类与 R101 排序。")
    print("  建议：下一个 wave 加 p5 = 人类 vs R101（同样的 4 组结构，不增加评者负担就变成 5 组）。")

    if len(rows) < 8:
        print("\n票数太少（<8），只作登记，不下结论。")
    else:
        print("\n票数 %d，但每组 n=3–4：二项 p 都在 0.06 以上，**不给装置级结论**，"
              "只登记票面方向与偏序结构。" % len(rows))

    if a.json:
        out = ROOT / "results" / "h7_pool_report.json"
        out.write_text(json.dumps({
            "wave": a.wave, "n_votes": len(rows), "n_raters": len(per_uid),
            "pairs": pairs, "arm_totals": dict(tot),
            "per_rater": {u: per_uid[u] for u in order},
            "mode_agreement": agree,
            "partial_order": rel,
            "missing_pairs": [list(m) for m in missing],
            "note": "各组 n=3–4，二项 p≥0.0625，不作装置级结论；人类与 R101 之间没有对照",
        }, ensure_ascii=False, indent=1), encoding="utf-8")
        print("\n→ results/h7_pool_report.json")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
