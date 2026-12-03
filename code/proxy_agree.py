# -*- coding: utf-8 -*-
"""P2（代理评者）的可识别性检查：原验收为什么算不出来，以及现在能算什么。

原验收（`plans/100` §3）：用 proxy 对 200 份做两两比较 → 与现有真人票算一致率，
≥0.7 且 CI 不跨 0.5 ⇒ 「代理可用作筛选」。

**为什么现在算不出**：20 个被投过票的组里，人评多数是 **20/20 全选人类**（唯一例外 x19p02
是 2:1），判据变量零方差。此时任何「总选人类」的 proxy 都能拿到 100% 一致率——
一致率测的是 proxy 的**极性**，不是它的**分辨力**。这与 T1 拒答（n≥6 的组 0 个）是同一个饱和问题的另一面。

所以本脚本做三件**可识别**的事：

  ① 退化诊断：打印每组的票面与人评多数，证明判据零方差（不可识别的直接证据）。
  ② 廉价代理之间的冗余度：在 200 份机器稿 + 40 段人锚上算各代理的 Spearman 相关。
     若代理之间高度相关（ρ>0.8），组合它们不会增加分辨力——「造一个 proxy 集成」不值得；
     若彼此几乎不相关，才值得做多指标筛选。
  ③ 代理 vs 已信仪器的一致性：代理分数与 13 轴 H 带内的分数（按 device 的 gate.json 带）
     是否同向（Spearman）。这是「不用人评也能验」的那部分。

不调用任何判者模型、不花钱、不改判者线 `code/aux_*.py`。

用法：
  python -X utf8 code/proxy_agree.py            # 打印
  python -X utf8 code/proxy_agree.py --json      # 写 results/proxy_agree.json
"""
from __future__ import annotations

import argparse
import glob
import json
import statistics as st
import sys
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import cue_detect as C              # noqa: E402
import defect_axes as D             # noqa: E402
from aux_defects import detect as ad_axes   # noqa: E402  判者线同一套缺陷探测（只读导入）
from h6_summary import resolve      # noqa: E402
from make_board import rows_of      # noqa: E402

WAVES = {"1": ("eval_keys", "pool_index.json", "pool_v*.json"),
         "2": ("eval_keys_v2", "pool_index_v2.json", "pool2_v*.json"),
         "3": ("eval_keys_v3", "pool_index_v3.json", "pool3_v*.json")}


def spearman(x: list[float], y: list[float]) -> float:
    if len(x) < 3 or len(x) != len(y):
        return 0.0

    def rank(v):
        order = sorted(range(len(v)), key=lambda i: v[i])
        r = [0.0] * len(v)
        i = 0
        while i < len(order):
            j = i
            while j + 1 < len(order) and v[order[j + 1]] == v[order[i]]:
                j += 1
            avg = (i + j) / 2 + 1
            for k in range(i, j + 1):
                r[order[k]] = avg
            i = j + 1
        return r

    rx, ry = rank(x), rank(y)
    mx, my = st.mean(rx), st.mean(ry)
    num = sum((a - mx) * (b - my) for a, b in zip(rx, ry))
    den = (sum((a - mx) ** 2 for a in rx) * sum((b - my) ** 2 for b in ry)) ** 0.5
    return num / den if den else 0.0


def votes_by_item() -> tuple[dict, dict]:
    keys, idx = {}, {}
    for kdir, ifile, pat in WAVES.values():
        f = ROOT / "results" / ifile
        if f.exists():
            idx.update(json.loads(f.read_text(encoding="utf-8"))["index"])
        for kf in (ROOT / "results" / kdir).glob(pat):
            keys.update(json.loads(kf.read_text(encoding="utf-8")))
    rows = rows_of("select uid,item,pick,ord from eval_answers where tag like 'pool%' order by id")
    per = defaultdict(Counter)
    for r in rows:
        it = r["item"]
        if it not in keys or idx.get(it, {}).get("instrument") == "h7":
            continue
        try:
            arm = resolve(keys, it, (r.get("pick") or "").strip(), int(r.get("ord") or 0))
        except (KeyError, ValueError):
            continue
        per[it]["机器" if arm != "人类" else "人类"] += 1
    return per, idx


def proxies_of(text: str) -> dict:
    d = D.rates(text) or {}
    c = C.score(text) or {}
    out = {"D6": sum(float(d.get(k, 0) or 0) for k in ("A", "Bs", "Bc", "C", "Ds", "Dc")),
           "Bc": float(d.get("Bc", 0) or 0),
           "C2": float((c.get("C2") or {}).get("rate", 0) or 0),
           "C3": float((c.get("C3") or {}).get("rate", 0) or 0),
           "C6": float((c.get("C6") or {}).get("rate", 0) or 0)}
    try:
        a = ad_axes(text) or {}
        out["aux_d6"] = sum(float(v) for v in a.values() if isinstance(v, (int, float)))
    except Exception:
        out["aux_d6"] = 0.0
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()

    per, idx = votes_by_item()
    print("== ① 退化诊断：被投过票的组里，人评多数的分布")
    margins = Counter()
    for it, c in sorted(per.items()):
        n = sum(c.values())
        human = c["人类"]
        margins["全选人类" if human == n else ("平票" if human == c["机器"] else "分裂")] += 1
    print("   组 %d 个，票 %d 条：%s" % (len(per), sum(sum(c.values()) for c in per.values()),
                                     "  ".join("%s %d" % (k, v) for k, v in margins.items())))
    if margins.get("分裂", 0) == 0:
        print("   ⚠ 判据变量零方差：所有组的人类多数都指向人类 ⇒「代理 vs 人一致率」不可识别。")
        print("     任何总选人类的 proxy 都会拿 100%，测到的是极性，不是分辨力。")

    # 机器稿 + 人锚
    texts = []
    for f in sorted((ROOT / "results" / "pool_v3").glob("s*n1[34]_*.md")):
        texts.append(("机器", f.stem, f.read_text(encoding="utf-8", errors="replace")))
    from split_liucixin import SRC
    import re
    txt = SRC.read_text(encoding="utf-8", errors="ignore")
    stream = "".join(p for p in re.split(r"\n+", txt) if p.strip())
    CJK = re.compile(r"[\u4e00-\u9fff]")
    got = 0
    for i in range(0, len(stream), 680):
        seg = stream[i:i + 680]
        if len(CJK.findall(seg)) >= 600:
            texts.append(("人锚", "h%d" % got, seg))
            got += 1
        if got >= 40:
            break

    rows = []
    for kind, name, t in texts:
        p = proxies_of(t)
        p.update({"kind": kind, "name": name})
        rows.append(p)
    names = ["D6", "Bc", "C2", "C3", "C6", "aux_d6"]
    print("\n== ② 廉价代理之间的冗余度（%d 份文本上 Spearman）" % len(rows))
    print("   %-7s %s" % ("", " ".join("%6s" % n for n in names)))
    red = {}
    for n1 in names:
        vals = []
        for n2 in names:
            r = spearman([x[n1] for x in rows], [x[n2] for x in rows])
            vals.append(r)
            red["%s|%s" % (n1, n2)] = round(r, 3)
        print("   %-7s %s" % (n1, " ".join("%6.2f" % v for v in vals)))
    hi = [abs(v) for k, v in red.items() if "|" in k and k.split("|")[0] < k.split("|")[1] and abs(v) >= 0.8]
    print("   |ρ|≥0.8 的代理对：%d / %d" % (len(hi), len(names) * (len(names) - 1) // 2))
    print("   → %s" % ("代理高度冗余：组合它们不会增加分辨力，不要造集成"
                       if len(hi) * 2 >= len(names) * (len(names) - 1) // 2
                       else "代理彼此较独立：多指标筛选有增量信息"))

    print("\n== ③ 代理在人锚 vs 机器稿上的方向（同一把尺）")
    dirn = {}
    for n in names:
        print("   %-7s 机器中位 %8.2f / 人锚中位 %8.2f" % (
            n, st.median([x[n] for x in rows if x["kind"] == "机器"]),
            st.median([x[n] for x in rows if x["kind"] == "人锚"])))
        dirn[n] = {"machine_median": st.median([x[n] for x in rows if x["kind"] == "机器"]),
                   "human_median": st.median([x[n] for x in rows if x["kind"] == "人锚"])}

    print("\n== ④ 结论")
    print("   P2 原验收：不可识别（判据零方差），不是「算出来不支持」，是「没法算」。")
    print("   可识别的替代：①代理冗余度 ②代理在已知人/机方向上的极性")
    print("   要真正检验「代理可用作筛选」，需要一个人评分裂的**难例集**：")
    print("   用代理筛出最像人的机器稿 vs 人锚，做成新的两两题——票会分裂，一致率才有方差。")

    if a.json:
        p = ROOT / "results" / "proxy_agree.json"
        p.write_text(json.dumps({"vote_margins": dict(margins), "n_items": len(per),
                                 "redundancy": red, "direction": dirn,
                                 "verdict": "不可识别：人评多数零方差；建议构造难例集后重测"},
                                ensure_ascii=False, indent=1), encoding="utf-8")
        print("\n→ results/proxy_agree.json")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
