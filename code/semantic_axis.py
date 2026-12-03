# -*- coding: utf-8 -*-
"""第四十三轮五轮（R216–R220）：语义层第一批——三类可本地计算的语义代理。

背景：今晚 195 轮全部只测形式指标（句长/O3long/Δ/mid）。plans/154 §5 把「语义层」
列为最大空白。本批不依赖外部 API，用三类经典语义/语篇代理：

  1. adj_jac   相邻句内容二元组 Jaccard（词汇衔接 lexical cohesion）
  2. ana_link  代词是否在 120 字内有「已建立实体」作先行词（指代连贯 anaphora）
  3. topic_cos 相邻句 TF 向量的余弦（主题连续性 topic coherence）

并加一个保真量：content_retention(改写稿 vs 原稿) 的实词二元组保留率。

  R216 实现 + 抽样自检
  R217 三队列分布与单向 AUC（人写 vs 机器）
  R218 语义复合分：阈值取人写 p25，看各队列通过率
  R219 与形式闸门（z + mid[5,18]）的互补性（2×2）
  R220 交付 plans/155

用法：python -X utf8 code/semantic_axis.py --round all --json
"""
from __future__ import annotations

import json
import math
import random
import statistics as st
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import conn_split as CS               # noqa: E402
import hard_pack as HP                # noqa: E402
import mid_repair as MR               # noqa: E402
import mix_dose as M                  # noqa: E402
import multi_corpus as MC             # noqa: E402
import recipe_v34 as RV               # noqa: E402
import short_merge as SM              # noqa: E402
import z_gate as ZG                   # noqa: E402
from cohesion import ANAPHOR, FUNC, bigrams, hz, split_sents  # noqa: E402

SEED = 20261203
OUT = ROOT / "results" / "semantic_axis.json"
Z = ZG.Z
BAND = (5.0, 18.0)
KEYS = ("adj_jac", "sent_cont", "topic_cos")


def cgrams(s: str) -> set[str]:
    """保留汉字二元组，但丢掉「两字都是虚词」的（不破坏实词邻接）。"""
    h = hz(s)
    out = set()
    for i in range(len(h) - 1):
        g = h[i:i + 2]
        if g[0] in FUNC and g[1] in FUNC:
            continue
        out.add(g)
    return out


def counts_vec(s: str) -> Counter:
    return Counter(cgrams(s))


def cos(a: Counter, b: Counter) -> float:
    if not a or not b:
        return 0.0
    num = sum(a[k] * b[k] for k in a.keys() & b.keys())
    na = math.sqrt(sum(v * v for v in a.values()))
    nb = math.sqrt(sum(v * v for v in b.values()))
    return num / (na * nb) if na and nb else 0.0


def adj_jac(t: str) -> float:
    ss = split_sents(t)
    vals = []
    for a, b in zip(ss, ss[1:]):
        ba, bb = cgrams(a), cgrams(b)
        if not ba or not bb:
            continue
        vals.append(len(ba & bb) / len(ba | bb))
    return round(st.median(vals), 4) if vals else 0.0


def topic_cos(t: str) -> float:
    ss = split_sents(t)
    vals = [cos(counts_vec(a), counts_vec(b)) for a, b in zip(ss, ss[1:])]
    vals = [v for v in vals if v > 0]
    return round(st.mean(vals), 4) if vals else 0.0


def established_chars(text: str, min_count: int = 3) -> set[str]:
    """重复出现 ≥min_count 次的实字 → 当作「已建立的实体/话题锚」。"""
    cnt = Counter(ch for ch in hz(text) if ch not in FUNC)
    return {ch for ch, v in cnt.items() if v >= min_count}


def ana_link(t: str) -> float:
    """代词在 120 字内能否找到「已建立实体字」作先行词。"""
    text = "".join(split_sents(t))
    est = established_chars(text)
    if not est:
        return 0.0
    pron = set("他她它这那此其该")
    linked = total = 0
    for i, ch in enumerate(text):
        if ch not in pron:
            continue
        total += 1
        window = text[max(0, i - 120):i]
        if any(c in est for c in window):
            linked += 1
    return round(linked / total, 4) if total else 0.0


def sent_cont(t: str) -> float:
    """句级话题延续：句中出现「此前已建立过的实体字」的句子占比。"""
    ss = split_sents(t)
    if len(ss) < 2:
        return 0.0
    seen: set[str] = set()
    cont = 0
    for s in ss:
        cnt = Counter(ch for ch in hz(s) if ch not in FUNC)
        if seen and any(ch in seen for ch in cnt):
            cont += 1
        seen |= {ch for ch, v in cnt.items() if v >= 2}
    return round(cont / len(ss), 4)


def retention(src: str, t: str) -> float:
    bs, bt = cgrams(src), cgrams(t)
    return round(len(bs & bt) / len(bs), 4) if bs else 0.0


def sent_sims(t: str) -> list[float]:
    """每句与全文质心（二元组词袋）的余弦。"""
    ss = split_sents(t)
    cen: Counter = Counter()
    for s in ss:
        cen.update(cgrams(s))
    return [cos(counts_vec(s), cen) for s in ss]


def drift_share(t: str, thr: float) -> float:
    """与全文质心相似度低于 thr 的句子占比（漂移句比例）。"""
    v = sent_sims(t)
    return round(sum(1.0 for x in v if x < thr) / len(v), 4) if v else 0.0


def feats(t: str) -> dict:
    return {"adj_jac": adj_jac(t), "ana_link": ana_link(t), "sent_cont": sent_cont(t),
            "topic_cos": topic_cos(t)}


def auc(hi: list[float], lo: list[float]) -> float:
    if not hi or not lo:
        return 0.0
    win = 0.0
    for a in hi:
        for b in lo:
            win += 1.0 if a > b else (0.5 if a == b else 0.0)
    return round(win / (len(hi) * len(lo)), 3)


def zsem(f: dict, stat: dict) -> float:
    """把三个指标按人写均值/标准差标准化，取均值（越大越像人写）。"""
    vals = []
    for k in KEYS:
        sd = stat[k]["sd"] or 1e-9
        vals.append((f[k] - stat[k]["mean"]) / sd)
    return round(st.mean(vals), 3)


def form_ok(t: str, statz: dict) -> bool:
    f = ZG.feats(t)
    z = ZG.zscore(f, statz)
    comp = max(z["o3"], abs(z["sp"]), z["delta"])
    mid = CS.counts(t)["mid_pct"]
    return comp <= Z and BAND[0] <= mid <= BAND[1]


def main() -> int:
    ap = __import__("argparse").ArgumentParser()
    ap.add_argument("--round", default="all")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    books = MC.load(20)
    humans = [t for ts in books.values() for t in ts]
    machines = [m["text"] for m in M.machine_texts(M.scene_of_id())][:60]
    drafts = HP.c18().get("pool_c18b", [])[:12]
    statz = ZG.summarise([ZG.feats(x["human"]) for x in HP.specs()[:200]])
    res = {}

    print("== R216 自检（人写 2 段 vs 机器 2 篇）")
    for name, ts in (("人写", humans[:2]), ("机器", machines[:2])):
        for t in ts:
            f = feats(t)
            print("   %s adj_jac %.3f｜ana_link %.3f｜topic_cos %.3f"
                  % (name, f["adj_jac"], f["ana_link"], f["topic_cos"]))
    res["r216"] = {"note": "三类指标可算，见抽样"}

    print("\n== R217 分布与单向 AUC（人写 120 vs 机器 60）")
    fh = [feats(t) for t in humans]
    fm = [feats(t) for t in machines]
    fd = [feats(t) for t in drafts]
    stat = {}
    dist = {}
    for k in KEYS:
        hv = [f[k] for f in fh]
        mv = [f[k] for f in fm]
        dv = [f[k] for f in fd]
        stat[k] = {"mean": st.mean(hv), "sd": st.pstdev(hv), "p25": sorted(hv)[len(hv) // 4]}
        dist[k] = {"human_med": round(st.median(hv), 3), "machine_med": round(st.median(mv), 3),
                   "c18b_med": round(st.median(dv), 3), "auc": auc(hv, mv),
                   "auc_rev": auc(mv, hv)}
        print("   %-9s 人 %.3f｜机 %.3f｜原稿 %.3f｜AUC %.3f（反向 %.3f）"
              % (k, dist[k]["human_med"], dist[k]["machine_med"], dist[k]["c18b_med"],
                 dist[k]["auc"], dist[k]["auc_rev"]))
    res["r217"] = {"dist": dist, "human_stat": stat}

    print("\n== R218 语义复合分（阈值 = 人写 p25）")
    sh = [zsem(f, stat) for f in fh]
    sm = [zsem(f, stat) for f in fm]
    sd = [zsem(f, stat) for f in fd]
    ins = [RV.insert_ratio(t, 0.2, random.Random(SEED + i)) for i, t in enumerate(drafts)]
    m8 = [SM.merge_short(RV.insert_ratio(t, 0.2, random.Random(SEED + i)), 8)
          for i, t in enumerate(drafts)]
    pool = MR.donor_pool()
    sw4 = [MR.repair(t, 4, pool, random.Random(SEED + i)) for i, t in enumerate(drafts)]
    thr = round(sorted(sh)[len(sh) // 4], 3)
    rows = {}
    for name, texts, scores in (("人写", humans, sh), ("机器", machines, sm),
                                ("c18b原稿", drafts, sd), ("温和插词20%", ins, None),
                                ("合并8+插20%", m8, None), ("换4句(作弊)", sw4, None)):
        sc = scores if scores is not None else [zsem(feats(t), stat) for t in texts]
        p = round(100.0 * sum(1 for s in sc if s >= thr) / len(sc), 1)
        rows[name] = {"pass": p, "med": round(st.median(sc), 3)}
        print("   %-12s 通过 %5.1f%%｜分数中位 %6.3f" % (name, p, rows[name]["med"]))
    print("   阈值 %.3f；人写 vs 机器复合 AUC %s" % (thr, auc(sh, sm)))
    res["r218"] = {"threshold": thr, "rows": rows, "auc": auc(sh, sm)}

    print("\n== R219a 与形式闸门的互补性（2×2，人为人写 120、作弊为三种改写）")
    cheats = ins + m8 + sw4
    joint = {"human_form": 0, "human_sem": 0, "cheat_form": 0, "cheat_sem": 0,
             "cheat_form_pass_sem_fail": 0, "human_form_pass_sem_fail": 0}
    for t in humans:
        fo, se = form_ok(t, statz), zsem(feats(t), stat) >= thr
        joint["human_form"] += fo
        joint["human_sem"] += se
        joint["human_form_pass_sem_fail"] += (fo and not se)
    for t in cheats:
        fo, se = form_ok(t, statz), zsem(feats(t), stat) >= thr
        joint["cheat_form"] += fo
        joint["cheat_sem"] += se
        joint["cheat_form_pass_sem_fail"] += (fo and not se)
    n_h, n_c = len(humans), len(cheats)
    print("   人写：形式过 %.1f%%｜语义过 %.1f%%｜形式过但语义不过 %d/%d"
          % (100.0 * joint["human_form"] / n_h, 100.0 * joint["human_sem"] / n_h,
             joint["human_form_pass_sem_fail"], n_h))
    print("   作弊：形式过 %.1f%%｜语义过 %.1f%%｜形式过但语义不过 %d/%d"
          % (100.0 * joint["cheat_form"] / n_c, 100.0 * joint["cheat_sem"] / n_c,
             joint["cheat_form_pass_sem_fail"], n_c))
    res["r219"] = {k: v for k, v in joint.items()}

    print("\n== R219b 漂移检测器：与全文质心过远的句子占比（人写 p10 为线）")
    all_sim = []
    for t in humans:
        all_sim.extend(sent_sims(t))
    dthr = round(sorted(all_sim)[int(0.1 * (len(all_sim) - 1))], 4)
    dh = [drift_share(t, dthr) for t in humans]
    dc = [drift_share(t, dthr) for t in cheats]
    print("   线 = %.3f（人写句级 p10）" % dthr)
    print("   人写漂移句占 %.1f%%｜作弊稿占 %.1f%%｜作弊/人写 AUC %.3f"
          % (100.0 * st.mean(dh), 100.0 * st.mean(dc), auc(dc, dh)))
    for name, texts in (("温和插词20%", ins), ("合并8+插20%", m8), ("换4句", sw4), ("c18b原稿", drafts)):
        v = [drift_share(t, dthr) for t in texts]
        print("   %-12s 漂移句 %.1f%%" % (name, 100.0 * st.mean(v)))
    res["r219b"] = {"thr": dthr, "human": round(100.0 * st.mean(dh), 1),
                    "cheat": round(100.0 * st.mean(dc), 1), "auc": auc(dc, dh)}

    print("\n== R220 交付：见 plans/155")
    out = {"r216": res["r216"], "r217": res["r217"], "r218": res["r218"], "r219": res["r219"],
           "meta": {"seed": SEED, "keys": KEYS, "band": list(BAND), "z": Z}}
    if a.json:
        OUT.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8", newline="")
        print("\n→ results/semantic_axis.json")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
