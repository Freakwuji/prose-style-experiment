# -*- coding: utf-8 -*-
"""`plans/646`：**最便宜的特征能分到多少**——人类（已出版作家 n=300）vs 机器（n=120），0 calls。

AUC = P(机器 > 人类) + 0.5·P(相等)。`cheap3` = `len`/`punct`/`ascii` 三个 z 分数的等权平均（不训练）。
只报读数，不打印任何正文。
"""
import json
import random
import statistics as st
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import band_twoside as BS     # noqa: E402
import cohesion as CO         # noqa: E402
import cue_detect as CD       # noqa: E402
import gen_pool_n19 as G      # noqa: E402

SEED = 20261213
PUNCT = "，。！？；：、…—（）《》「」『』\"'·"
COMMA = "，；：、"


def feats(t: str) -> dict:
    n = max(G.CJK(t), 1)
    ss = [s for s in CO.split_sents(t) if s.strip()]
    lens = [G.CJK(s) for s in ss] or [0]
    m = sum(lens) / len(lens)
    sd = st.pstdev(lens) if len(lens) > 1 else 0.0
    ascii_n = sum(1 for ch in t if ord(ch) < 128 and not ch.isspace())
    return {
        "len": n,
        "punct": sum(1 for ch in t if ch in PUNCT) / n,
        "ascii": 1000.0 * ascii_n / n,
        "sent_len": m,
        "sent_cv": sd / m if m else 0.0,
        "comma": sum(1 for ch in t if ch in COMMA) / max(len(ss), 1),
        "c3": float(CD.cue_c3(t)[0]),
        "O3c": float(BS.feat(t)["O3c"]),
    }


def auc(pos, neg):
    """pos=机器、neg=人类；>0.5 表示机器数值更大。"""
    if not pos or not neg:
        return 0.5
    tot = 0.0
    for x in pos:
        for y in neg:
            tot += 1.0 if x > y else (0.5 if x == y else 0.0)
    return tot / (len(pos) * len(neg))


def boot(pos, neg, n=1000, seed=SEED):
    rnd = random.Random(seed)
    vals = []
    for _ in range(n):
        p = [rnd.choice(pos) for _ in pos]
        q = [rnd.choice(neg) for _ in neg]
        vals.append(auc(p, q))
    vals.sort()
    return vals[int(0.025 * n)], vals[int(0.975 * n) - 1]


def load(tag: str, pat: str):
    d = ROOT / "results" / "pool_n19" / tag
    out = []
    for f in sorted(d.glob(pat)):
        out.append(feats(f.read_text(encoding="utf-8-sig").strip()))
    return out


def zscores(rows):
    keys = list(rows[0].keys())
    stats = {k: (st.mean(r[k] for r in rows), st.pstdev([r[k] for r in rows]) or 1.0) for k in keys}
    return [{k: (r[k] - stats[k][0]) / stats[k][1] for k in keys} for r in rows], stats


def main() -> int:
    hum = load("a_human_pub", "s1c*.md")
    print("人类 n=%d" % len(hum))
    res = {"human_n": len(hum), "arms": {}}
    for tag in ("a_s2_f4", "a_qwf_w3b_s2"):
        mac = load(tag, "s*c*.md")
        H, stat_h = zscores(hum)
        M, stat_m = zscores(mac)
        # cheap3：两侧用**人类侧**的均值/标准差标准化（避免泄漏机器分布）
        c3h = [sum((r[k] - stat_h[k][0]) / stat_h[k][1] for k in ("len", "punct", "ascii")) / 3 for r in hum]
        c3m = [sum((r[k] - stat_h[k][0]) / stat_h[k][1] for k in ("len", "punct", "ascii")) / 3 for r in mac]
        rows = []
        print("\n== 机器 %s（n=%d）==" % (tag, len(mac)))
        for k in ["len", "punct", "ascii", "sent_len", "sent_cv", "comma", "c3", "O3c"]:
            p = [r[k] for r in mac]
            q = [r[k] for r in hum]
            a = auc(p, q)
            lo, hi = boot(p, q)
            rows.append({"feat": k, "auc": round(a, 4), "ci": [round(lo, 4), round(hi, 4)],
                         "med_mac": round(st.median(p), 3), "med_hum": round(st.median(q), 3)})
            print("  %-9s AUC %.3f [%.3f, %.3f] ｜机器中位 %9.3f ｜人类中位 %9.3f" % (k, a, lo, hi, st.median(p), st.median(q)))
        a = auc(c3m, c3h)
        lo, hi = boot(c3m, c3h)
        print("  %-9s AUC %.3f [%.3f, %.3f] ｜**等权 z 分数，不训练**" % ("cheap3", a, lo, hi))
        rows.append({"feat": "cheap3", "auc": round(a, 4), "ci": [round(lo, 4), round(hi, 4)], "med_mac": None, "med_hum": None})
        res["arms"][tag] = {"n": len(mac), "rows": rows}
    p = ROOT / "results" / "qa_cheap_auc.json"
    p.write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
    print("\n→ %s" % p.relative_to(ROOT))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
