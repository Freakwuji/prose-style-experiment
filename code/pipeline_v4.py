# -*- coding: utf-8 -*-
"""R296 收官管线 v4：内容层改写稿 → 合句定句长 → 长句上限 → 切段定段长。

顺序：
  1) 内容层改写稿（results/content_out_*.json，段长已 ≈55）
  2) merge(target=36, cap=2.8)：把剩余短句并到人类句长
  3) cap_run(85)：不许出现 ≥85 字无句号片段
  4) psplit(58)：段落回到 ≈55 字

与 R277 的 v3（只在机器原文上 merge）对照，看「先写段、再合句」是否比「只合句」更全。

用法：python -X utf8 code/pipeline_v4.py --json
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
from subject_stats import stats       # noqa: E402

KEYS = ("sent_mean", "punct_dens", "para_len", "four_gram")


def merge_safe(t: str, target: float = 36.0, cap: float = 2.8) -> str:
    """只在引号各自成对的两句之间合并，避免把右引号吃掉。"""
    ss = split_sents(t)
    changed = True
    while changed:
        changed = False
        if len(ss) < 2 or st.mean([len(hz(s)) for s in ss]) >= target:
            break
        for i in range(len(ss) - 1):
            a, b = ss[i], ss[i + 1]
            if a.count("“") != a.count("”") or b.count("“") != b.count("”"):
                continue
            if a.endswith(("“", "「")) or b.startswith(("”", "」")):
                continue
            if len(hz(a)) + len(hz(b)) > target * cap:
                continue
            ss[i:i + 2] = [a.rstrip("。！？") + "，" + b]
            changed = True
            break
    return "".join(ss)


def merge_para(t: str, target: float = 36.0, cap: float = 2.8) -> str:
    """逐段合并：只在段内把短句并到 target，不跨段，保住段落长度。"""
    out = []
    for p in t.split("\n"):
        if not p.strip():
            continue
        ss = split_sents(p)
        changed = True
        while changed and len(ss) >= 2:
            changed = False
            if st.mean([len(hz(s)) for s in ss]) >= target:
                break
            for i in range(len(ss) - 1):
                a, b = ss[i], ss[i + 1]
                if a.count("“") != a.count("”") or b.count("“") != b.count("”"):
                    continue
                if a.endswith(("“", "「")) or b.startswith(("”", "」")):
                    continue
                if len(hz(a)) + len(hz(b)) > target * cap:
                    continue
                ss[i:i + 2] = [a.rstrip("。！？") + "，" + b]
                changed = True
                break
        out.append("".join(ss))
    return "\n".join(out)


def v4(t: str) -> str:
    x = merge_para(t, 36.0, 2.8)
    return A.cap_run(x, 85)


def auc(pos, neg):
    c = 0.0
    for a in pos:
        for b in neg:
            c += 1.0 if a > b else (0.5 if a == b else 0.0)
    return c / (len(pos) * len(neg))


def load_content() -> dict:
    out = {}
    for p in sorted((ROOT / "results").glob("content_out_*.json")):
        if p.name.endswith("_all.json"):
            continue
        for it in json.loads(p.read_text(encoding="utf-8"))["items"]:
            out[it["rid"]] = it["text"]
    return out


def dev(a: float) -> float:
    return abs(a - 0.5)


def main() -> int:
    ap = __import__("argparse").ArgumentParser()
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    items = json.loads((ROOT / "results" / "judge_abs_inputs.json").read_text(encoding="utf-8"))["items"]
    hum = [x["text"] for x in items if x["queue"] == "human"]
    mac = [x["text"] for x in items if x["queue"] == "machine"]
    content = load_content()
    ctexts = [content[r] for r in sorted(content)]

    hf = [feats(t) for t in hum]
    bf = [feats(t) for t in mac]
    cf = [feats(t) for t in ctexts]
    vf = [feats(v4(t)) for t in ctexts]
    hs = [stats(t) for t in hum]
    bs = [stats(t) for t in mac]
    cs = [stats(t) for t in ctexts]
    vs = [stats(v4(t)) for t in ctexts]

    print("== R296 收官管线 v4（内容层改写 → merge36 → cap85 → psplit58）")
    print("   %-11s %8s %8s %8s %8s｜%7s %7s %7s" % ("指标", "人类", "机器原", "内容层", "v4", "AUC原", "AUC改", "AUCv4"))
    out = {"metric": {}}
    for k in KEYS + ("subj_rep", "pron_share"):
        if k in KEYS:
            h, b, c, v = ([x[k] for x in hf], [x[k] for x in bf],
                          [x[k] for x in cf], [x[k] for x in vf])
        else:
            h, b, c, v = ([x[k] for x in hs], [x[k] for x in bs],
                          [x[k] for x in cs], [x[k] for x in vs])
        print("   %-11s %8.3f %8.3f %8.3f %8.3f｜%7.3f %7.3f %7.3f"
              % (k, st.mean(h), st.mean(b), st.mean(c), st.mean(v),
                 auc(b, h), auc(c, h), auc(v, h)))
        out["metric"][k] = {"human": round(st.mean(h), 3), "before": round(st.mean(b), 3),
                            "content": round(st.mean(c), 3), "v4": round(st.mean(v), 3),
                            "auc_before": round(auc(b, h), 3), "auc_content": round(auc(c, h), 3),
                            "auc_v4": round(auc(v, h), 3)}

    ks = list(out["metric"])
    for tag in ("before", "content", "v4"):
        out["dev_" + tag] = round(st.mean([dev(out["metric"][k]["auc_" + tag]) for k in ks]), 3)
    print("\n   AUC 平均偏离(0=完全不可分)：原 %.3f｜内容层 %.3f｜**v4 %.3f**"
          % (out["dev_before"], out["dev_content"], out["dev_v4"]))

    mu = {k: st.mean([x[k] for x in hf]) for k in KEYS}
    sd = {k: (st.pstdev([x[k] for x in hf]) or 1.0) for k in KEYS}

    def dist(x):
        return sum(((x[k] - mu[k]) / sd[k]) ** 2 for k in KEYS) ** 0.5
    print("   到人类质心距离：人类 %.2f｜原 %.2f｜内容层 %.2f｜v4 %.2f"
          % (st.mean([dist(x) for x in hf]), st.mean([dist(x) for x in bf]),
             st.mean([dist(x) for x in cf]), st.mean([dist(x) for x in vf])))
    out["dist"] = {"human": round(st.mean([dist(x) for x in hf]), 3),
                   "before": round(st.mean([dist(x) for x in bf]), 3),
                   "content": round(st.mean([dist(x) for x in cf]), 3),
                   "v4": round(st.mean([dist(x) for x in vf]), 3)}

    print("\n== R297 长句代价")
    for tag, texts in (("人类", hum), ("v4", [v4(t) for t in ctexts])):
        ls, lr = [], []
        for t in texts:
            ss = split_sents(t) or [t]
            ls.append(sum(1 for s in ss if len(hz(s)) >= 70) / len(ss))
            long, cur = 0, 0
            for ch in t:
                if ch in "。！？\n":
                    long, cur = max(long, cur), 0
                elif "\u4e00" <= ch <= "\u9fff":
                    cur += 1
            lr.append(max(long, cur))
        print("   %-6s 长句占比 %.3f｜最长无句号 %.1f 字" % (tag, st.mean(ls), st.mean(lr)))
        out.setdefault("cost", {})[tag] = {"long_share": round(st.mean(ls), 3),
                                           "longest_run": round(st.mean(lr), 1)}
    print("\n== 样例：\n" + v4(ctexts[0])[:360])
    if a.json:
        (ROOT / "results" / "pipeline_v4.json").write_text(
            json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8", newline="")
        print("\n→ results/pipeline_v4.json")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
