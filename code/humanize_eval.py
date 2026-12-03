# -*- coding: utf-8 -*-
"""R272/R273 人化管线验收（零模型指纹，数据与 R266 完全同一批 24 段）。

管线：merge(40,2.6) → dilute(0.32) → psplit(55) → clause_repeat(6,5)
另报「代价指标」：最长无句号片段、超长句（≥70 字）占比、逗号连缀数。

用法：python -X utf8 code/humanize_eval.py --json
"""
from __future__ import annotations

import json
import statistics as st
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import humanize_ops as H              # noqa: E402
from cohesion import hz, split_sents  # noqa: E402
from style_fingerprint import feats   # noqa: E402

KEYS = ("sent_mean", "four_gram", "punct_dens", "para_len")


def clause_repeat(t: str, k: int = 6, ln: int = 5) -> str:
    body = "".join(ch for ch in t if "\u4e00" <= ch <= "\u9fff")
    cands = []
    for i in range(len(body) - ln):
        g = body[i:i + ln]
        if body.count(g) >= 2 and g not in cands:
            cands.append(g)
    ss = split_sents(t)
    done = 0
    for i, s in enumerate(ss):
        if done >= k:
            break
        for g in cands:
            if g in s and len(hz(s)) > 2 * ln:
                ss[i] = s.replace(g, g + "，" + g, 1)
                done += 1
                break
    return "".join(ss)


def humanize2(t: str) -> str:
    x = H.merge(t, 40.0, 2.6)
    x = H.dilute(x, 0.32)
    x = H.psplit(x, 55.0)
    return clause_repeat(x, 6, 5)


def cost_feats(t: str) -> dict:
    ss = split_sents(t) or [t]
    lens = [len(hz(s)) for s in ss]
    longest = 0
    cur = 0
    for ch in t:
        if ch in "。！？\n":
            longest = max(longest, cur)
            cur = 0
        elif "\u4e00" <= ch <= "\u9fff":
            cur += 1
    longest = max(longest, cur)
    return {"long_share": sum(1 for x in lens if x >= 70) / max(1, len(lens)),
            "longest_run": longest,
            "comma_per_hz": t.count("，") / max(1, len(hz(t)))}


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
    hum_t = [x["text"] for x in items if x["queue"] == "human"]
    mac_t = [x["text"] for x in items if x["queue"] == "machine"]
    hf = [feats(t) for t in hum_t]
    before = [feats(t) for t in mac_t]
    after = [feats(humanize2(t)) for t in mac_t]

    print("== R272 人化前后 vs 人类（12 / 12 / 12）")
    print("   %-11s %8s %8s %8s｜%7s %7s" % ("指标", "人类", "机器前", "机器后", "AUC前", "AUC后"))
    out = {"metric": {}}
    for k in KEYS:
        h = [x[k] for x in hf]
        b = [x[k] for x in before]
        af = [x[k] for x in after]
        ab, aa = auc(b, h), auc(af, h)
        print("   %-11s %8.3f %8.3f %8.3f｜%7.3f %7.3f"
              % (k, st.mean(h), st.mean(b), st.mean(af), ab, aa))
        out["metric"][k] = {"human": round(st.mean(h), 3), "before": round(st.mean(b), 3),
                            "after": round(st.mean(af), 3), "auc_before": round(ab, 3),
                            "auc_after": round(aa, 3)}
    out["auc_mean"] = {"before": round(st.mean([v["auc_before"] for v in out["metric"].values()]), 3),
                       "after": round(st.mean([v["auc_after"] for v in out["metric"].values()]), 3)}

    mu = {k: st.mean([x[k] for x in hf]) for k in KEYS}
    sd = {k: (st.pstdev([x[k] for x in hf]) or 1.0) for k in KEYS}

    def dist(x):
        return sum(((x[k] - mu[k]) / sd[k]) ** 2 for k in KEYS) ** 0.5

    print("\n== R273 到人类质心的标准化距离")
    print("   人类 %.2f｜机器前 %.2f｜机器后 %.2f"
          % (st.mean([dist(x) for x in hf]), st.mean([dist(x) for x in before]),
             st.mean([dist(x) for x in after])))
    out["dist"] = {"human": round(st.mean([dist(x) for x in hf]), 3),
                   "before": round(st.mean([dist(x) for x in before]), 3),
                   "after": round(st.mean([dist(x) for x in after]), 3)}

    print("\n== R274 代价指标（改坏了吗）")
    cb = [cost_feats(t) for t in mac_t]
    ca = [cost_feats(humanize2(t)) for t in mac_t]
    chh = [cost_feats(t) for t in hum_t]
    out["cost"] = {}
    for k in ("long_share", "longest_run", "comma_per_hz"):
        print("   %-13s 人类 %.3f｜机器前 %.3f｜机器后 %.3f"
              % (k, st.mean([x[k] for x in chh]), st.mean([x[k] for x in cb]),
                 st.mean([x[k] for x in ca])))
        out["cost"][k] = {"human": round(st.mean([x[k] for x in chh]), 3),
                          "before": round(st.mean([x[k] for x in cb]), 3),
                          "after": round(st.mean([x[k] for x in ca]), 3)}
    if a.json:
        (ROOT / "results" / "humanize.json").write_text(
            json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8", newline="")
        print("\n→ results/humanize.json")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
