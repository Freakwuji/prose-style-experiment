# -*- coding: utf-8 -*-
"""R287/R288 生成端重写验收：指纹是否到位、信息是否保真。

读 results/rewrite_inputs.json（原文）+ results/rewrite_out_{1,2,3}.json（改写稿）。
对比三组：人类 12 篇、机器原文 12 篇、机器改写 12 篇。

保真检查：
  num_keep   原文中的数字串被保留的比例
  name_keep  原文中的人名被保留的比例
  len_ratio  改写/原文字数比（应 0.9–1.15）
  quote_keep 原文对话句被整句保留的比例

用法：python -X utf8 code/rewrite_eval.py --json
"""
from __future__ import annotations

import json
import re
import statistics as st
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

from cohesion import hz, split_sents          # noqa: E402
from style_fingerprint import feats           # noqa: E402
from subject_stats import NAMES, stats        # noqa: E402

KEYS = ("sent_mean", "punct_dens", "para_len", "four_gram")


def load_out() -> dict:
    out = {}
    for i in (1, 2, 3):
        p = ROOT / "results" / ("rewrite_out_%d.json" % i)
        if not p.exists():
            continue
        for it in json.loads(p.read_text(encoding="utf-8"))["items"]:
            out[it["rid"]] = it["text"]
    return out


def auc(pos, neg):
    c = 0.0
    for a in pos:
        for b in neg:
            c += 1.0 if a > b else (0.5 if a == b else 0.0)
    return c / (len(pos) * len(neg))


def fidelity(src: str, dst: str) -> dict:
    nums = re.findall(r"\d+(?:\.\d+)?", src)
    kept = sum(1 for n in nums if n in dst)
    names = [n for n in NAMES if n in src]
    nk = sum(1 for n in names if n in dst)
    qs = [s for s in split_sents(src) if "“" in s or "「" in s]
    qk = 0
    for q in qs:
        inner = q.strip("“”「」。！？，")
        if inner and inner[:12] in dst:
            qk += 1
    return {"num_keep": kept / len(nums) if nums else 1.0,
            "name_keep": nk / len(names) if names else 1.0,
            "len_ratio": len(hz(dst)) / max(1, len(hz(src))),
            "quote_keep": qk / len(qs) if qs else 1.0}


def main() -> int:
    ap = __import__("argparse").ArgumentParser()
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    items = json.loads((ROOT / "results" / "judge_abs_inputs.json").read_text(encoding="utf-8"))["items"]
    hum = [x["text"] for x in items if x["queue"] == "human"]
    mac = [x["text"] for x in items if x["queue"] == "machine"]
    src = {x["rid"]: x for x in
           json.loads((ROOT / "results" / "rewrite_inputs.json").read_text(encoding="utf-8"))["items"]}
    out = load_out()
    pairs = [(src[r]["text"], out[r]) for r in src if r in out]
    if not pairs:
        print("尚无改写结果（rewrite_out_*.json）")
        return 0

    print("== R287 改写稿指纹（%d 篇）" % len(pairs))
    hf = [feats(t) for t in hum]
    bf = [feats(t) for t in mac]
    rf = [feats(d) for _, d in pairs]
    res = {"metric": {}}
    print("   %-11s %8s %8s %8s｜%7s %7s" % ("指标", "人类", "机器原", "改写后", "AUC原", "AUC改"))
    for k in KEYS:
        h = [x[k] for x in hf]
        b = [x[k] for x in bf]
        f = [x[k] for x in rf]
        ab, aa = auc(b, h), auc(f, h)
        print("   %-11s %8.3f %8.3f %8.3f｜%7.3f %7.3f" % (k, st.mean(h), st.mean(b), st.mean(f), ab, aa))
        res["metric"][k] = {"human": round(st.mean(h), 3), "before": round(st.mean(b), 3),
                            "after": round(st.mean(f), 3), "auc_before": round(ab, 3),
                            "auc_after": round(aa, 3)}
    for k in ("subj_rep", "pron_share"):
        h = [stats(t)[k] for t in hum]
        b = [stats(t)[k] for t in mac]
        f = [stats(x)[k] for x in (d for _, d in pairs)]
        ab, aa = auc(b, h), auc(f, h)
        print("   %-11s %8.3f %8.3f %8.3f｜%7.3f %7.3f" % (k, st.mean(h), st.mean(b), st.mean(f), ab, aa))
        res["metric"][k] = {"human": round(st.mean(h), 3), "before": round(st.mean(b), 3),
                            "after": round(st.mean(f), 3), "auc_before": round(ab, 3),
                            "auc_after": round(aa, 3)}

    print("\n== R288 保真检查")
    fs = [fidelity(s, d) for s, d in pairs]
    for k in ("num_keep", "name_keep", "len_ratio", "quote_keep"):
        vals = [x[k] for x in fs]
        print("   %-10s 均值 %.3f｜最小 %.2f｜最大 %.2f" % (k, st.mean(vals), min(vals), max(vals)))
    res["fidelity"] = {k: {"mean": round(st.mean([x[k] for x in fs]), 3),
                           "min": round(min(x[k] for x in fs), 3),
                           "max": round(max(x[k] for x in fs), 3)}
                       for k in ("num_keep", "name_keep", "len_ratio", "quote_keep")}
    bad = [(pairs[i][0][:14], fs[i]) for i in range(len(fs))
           if fs[i]["num_keep"] < 0.8 or fs[i]["name_keep"] < 0.8 or not (0.85 <= fs[i]["len_ratio"] <= 1.2)]
    print("   可疑条目（数字/人名丢失或长度越界）：%d" % len(bad))
    for tag, f in bad[:5]:
        print("     %s… num %.2f name %.2f len %.2f" % (tag, f["num_keep"], f["name_keep"], f["len_ratio"]))
    res["suspicious"] = len(bad)
    print("\n== 样例（原文 → 改写 前 200 字）")
    s0, d0 = pairs[0]
    print("   原文：" + s0[:200])
    print("   改写：" + d0[:200])
    if a.json:
        (ROOT / "results" / "rewrite_eval.json").write_text(
            json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8", newline="")
        print("\n→ results/rewrite_eval.json")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
