# -*- coding: utf-8 -*-
"""R282 零主语合并：把「他做X。他做Y。」改成「他做X，做Y。」——人类最常用的承前省略。

规则（严格）：
  仅当相邻两句的主语**同一**（或后句是代词、前句是具名），且两句都不含引号，
  才把后句主语删掉、用逗号并到前句。

用法：python -X utf8 code/zero_subject.py --json
"""
from __future__ import annotations

import json
import statistics as st
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

from cohesion import hz, split_sents  # noqa: E402
from style_fingerprint import feats   # noqa: E402
from subject_stats import NAMES, PRON, head_subject  # noqa: E402

KEYS = ("sent_mean", "punct_dens", "para_len", "four_gram")


def strip_subject(s: str, head: str) -> str:
    if head == "PRON":
        for p in PRON:
            if s.startswith(p):
                return s[len(p):].lstrip("，")
    if s.startswith(head):
        return s[len(head):].lstrip("，")
    return s


def merge_zero(t: str, target: float = 38.0, cap: float = 2.8, max_merges: int = 40) -> tuple[str, int]:
    ss = split_sents(t)
    done = 0
    changed = True
    while changed and done < max_merges:
        changed = False
        if len(ss) < 2:
            break
        if sum(len(hz(s)) for s in ss) / len(ss) >= target and done > 0:
            break
        for i in range(len(ss) - 1):
            a, b = ss[i], ss[i + 1]
            # 允许含引号，但要求两句各自引号成对（不在对话中途合并）
            if a.count("“") != a.count("”") or b.count("“") != b.count("”"):
                continue
            if "\n" in a or "\n" in b:
                continue
            ha = head_subject(a)
            hb = head_subject(b)
            if ha is None or hb is None or ha == "PRON":
                continue
            same = (hb == ha) or (hb == "PRON")
            if not same:
                continue
            comb = len(hz(a)) + len(hz(b))
            if comb > target * cap:
                continue
            b2 = strip_subject(b, hb)
            if len(hz(b2)) < 4:
                continue
            ss[i:i + 2] = [a.rstrip("。！？") + "，" + b2]
            done += 1
            changed = True
            break
    return "".join(ss), done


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
    from subject_stats import stats
    items = json.loads((ROOT / "results" / "judge_abs_inputs.json").read_text(encoding="utf-8"))["items"]
    hum = [x["text"] for x in items if x["queue"] == "human"]
    mac = [x["text"] for x in items if x["queue"] == "machine"]
    hf = [feats(t) for t in hum]
    hs = [stats(t) for t in hum]

    results, merges = [], []
    for t in mac:
        x, n = merge_zero(t)
        results.append(x)
        merges.append(n)

    print("== R282 零主语合并（12 机器稿，平均合并 %.1f 处）" % st.mean(merges))
    out = {"merges": round(st.mean(merges), 2), "metric": {}}
    mf = [feats(x) for x in results]
    ms = [stats(x) for x in results]
    bf = [feats(t) for t in mac]
    bs = [stats(t) for t in mac]
    print("   %-11s %8s %8s %8s｜%7s %7s" % ("指标", "人类", "机器前", "机器后", "AUC前", "AUC后"))
    for k in KEYS:
        h = [x[k] for x in hf]
        b = [x[k] for x in bf]
        f = [x[k] for x in mf]
        ab, aa = auc(b, h), auc(f, h)
        print("   %-11s %8.3f %8.3f %8.3f｜%7.3f %7.3f" % (k, st.mean(h), st.mean(b), st.mean(f), ab, aa))
        out["metric"][k] = {"human": round(st.mean(h), 3), "before": round(st.mean(b), 3),
                            "after": round(st.mean(f), 3), "auc_before": round(ab, 3),
                            "auc_after": round(aa, 3)}
    for k in ("subj_rep", "pron_share"):
        h = [x[k] for x in hs]
        b = [x[k] for x in bs]
        f = [x[k] for x in ms]
        ab, aa = auc(b, h), auc(f, h)
        print("   %-11s %8.3f %8.3f %8.3f｜%7.3f %7.3f" % (k, st.mean(h), st.mean(b), st.mean(f), ab, aa))
        out["metric"][k] = {"human": round(st.mean(h), 3), "before": round(st.mean(b), 3),
                            "after": round(st.mean(f), 3), "auc_before": round(ab, 3),
                            "auc_after": round(aa, 3)}
    allkeys = list(out["metric"])
    out["auc_mean"] = {
        "before": round(st.mean([abs(out["metric"][k]["auc_before"] - 0.5) + 0.5 for k in allkeys]), 3),
        "after": round(st.mean([abs(out["metric"][k]["auc_after"] - 0.5) + 0.5 for k in allkeys]), 3)}
    print("   样例：\n" + results[0][:300])
    if a.json:
        (ROOT / "results" / "zero_subject.json").write_text(
            json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8", newline="")
        print("\n→ results/zero_subject.json")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
