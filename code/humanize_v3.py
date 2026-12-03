# -*- coding: utf-8 -*-
"""R277 最终 v3 管线验收（12/12/12，与 R266 同批数据）。

v3 = merge(38, cap2.8) → psplit(70) → cap_run(85)
（R276 的 anaphora 因会拆人名/语义不合，未进 v3；其失败单独记录）

用法：python -X utf8 code/humanize_v3.py --json
"""
from __future__ import annotations

import json
import statistics as st
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import anaphora_ops as A              # noqa: E402
import humanize_ops as H              # noqa: E402
from cohesion import hz, split_sents  # noqa: E402
from style_fingerprint import feats   # noqa: E402

KEYS = ("sent_mean", "four_gram", "punct_dens", "para_len")


def v3(t: str) -> str:
    x = H.merge(t, 38.0, 2.8)
    x = H.psplit(x, 70.0)
    return A.cap_run(x, 85)


def cost(t: str) -> dict:
    ss = split_sents(t) or [t]
    lens = [len(hz(s)) for s in ss]
    longest, cur = 0, 0
    for ch in t:
        if ch in "。！？\n":
            longest, cur = max(longest, cur), 0
        elif "\u4e00" <= ch <= "\u9fff":
            cur += 1
    longest = max(longest, cur)
    return {"long_share": sum(1 for x in lens if x >= 70) / max(1, len(lens)),
            "longest_run": longest}


def auc(pos, neg):
    c = 0.0
    for a in pos:
        for b in neg:
            c += 1.0 if a > b else (0.5 if a == b else 0.0)
    return c / (len(pos) * len(neg))


def main() -> int:
    ap = __import__("argparse").ArgumentParser()
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    items = json.loads((ROOT / "results" / "judge_abs_inputs.json").read_text(encoding="utf-8"))["items"]
    hum = [x["text"] for x in items if x["queue"] == "human"]
    mac = [x["text"] for x in items if x["queue"] == "machine"]
    hf, bf, af = [feats(t) for t in hum], [feats(t) for t in mac], [feats(v3(t)) for t in mac]
    out = {"metric": {}}
    print("== R277 v3 管线（merge38 + psplit70 + cap85）")
    print("   %-11s %8s %8s %8s｜%7s %7s" % ("指标", "人类", "机器前", "机器后", "AUC前", "AUC后"))
    for k in KEYS:
        h, b, f = [x[k] for x in hf], [x[k] for x in bf], [x[k] for x in af]
        ab, aa = auc(b, h), auc(f, h)
        print("   %-11s %8.3f %8.3f %8.3f｜%7.3f %7.3f"
              % (k, st.mean(h), st.mean(b), st.mean(f), ab, aa))
        out["metric"][k] = {"human": round(st.mean(h), 3), "before": round(st.mean(b), 3),
                            "after": round(st.mean(f), 3), "auc_before": round(ab, 3),
                            "auc_after": round(aa, 3)}
    out["auc_mean"] = {
        "before": round(st.mean([v["auc_before"] for v in out["metric"].values()]), 3),
        "after": round(st.mean([v["auc_after"] for v in out["metric"].values()]), 3)}
    print("\n== 代价（长句约束是否生效）")
    ch = [cost(t) for t in hum]
    cb = [cost(t) for t in mac]
    ca = [cost(v3(t)) for t in mac]
    out["cost"] = {}
    for k in ("long_share", "longest_run"):
        print("   %-13s 人类 %.3f｜前 %.3f｜后 %.3f"
              % (k, st.mean([x[k] for x in ch]), st.mean([x[k] for x in cb]),
                 st.mean([x[k] for x in ca])))
        out["cost"][k] = {"human": round(st.mean([x[k] for x in ch]), 3),
                          "before": round(st.mean([x[k] for x in cb]), 3),
                          "after": round(st.mean([x[k] for x in ca]), 3)}
    mu = {k: st.mean([x[k] for x in hf]) for k in KEYS}
    sd = {k: (st.pstdev([x[k] for x in hf]) or 1.0) for k in KEYS}

    def dist(x):
        return sum(((x[k] - mu[k]) / sd[k]) ** 2 for k in KEYS) ** 0.5
    print("   到人类质心距离：人类 %.2f｜前 %.2f｜后 %.2f"
          % (st.mean([dist(x) for x in hf]), st.mean([dist(x) for x in bf]),
             st.mean([dist(x) for x in af])))
    out["dist"] = {"human": round(st.mean([dist(x) for x in hf]), 3),
                   "before": round(st.mean([dist(x) for x in bf]), 3),
                   "after": round(st.mean([dist(x) for x in af]), 3)}
    print("\n== 样例：\n" + v3(mac[0])[:340])
    if a.json:
        (ROOT / "results" / "humanize_v3.json").write_text(
            json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8", newline="")
        print("\n→ results/humanize_v3.json")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
