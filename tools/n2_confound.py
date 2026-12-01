#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""N2 混杂检查：b 臂句长变长，会不会只是"对白变少"？

对白句天然短。若 b 只是把叙述里的对白挤掉，句长就会自己变长，与"句长控制"无关。
做法：把三种引号里的内容整段删掉，只对剩下的叙述算均句长与 ≤12 字句占比，再比 a/b/c。

输出 results/n2_confound.json
"""
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
from metrics import n_chars, sentences  # noqa: E402
from stats import cohens_d, mean, perm_tests  # noqa: E402

R = ROOT / "results"
RES = json.loads((R / "results_n2.json").read_text(encoding="utf-8"))

STRIP = [
    re.compile(r"“[^”]*”"), re.compile(r"「[^」]*」"), re.compile(r"『[^』]*』"),
    re.compile(r'"[^"]*"'),
]


def narration_only(t):
    for p in STRIP:
        t = p.sub("", t)
    return t


def nar_metrics(text):
    t = narration_only(text)
    ss = [s for s in sentences(t) if n_chars(s) >= 2]
    L = [n_chars(s) for s in ss]
    if not L:
        return None
    return {"n_sent": len(L), "mean_sent_len": sum(L) / len(L),
            "share_le12": 100.0 * sum(1 for x in L if x <= 12) / len(L),
            "chars": n_chars(t)}


def main():
    rows = []
    for s in RES["samples"]:
        f = ROOT / s["sample_file"]
        full = f.read_text(encoding="utf-8")
        nm = nar_metrics(full)
        if nm is None:
            continue
        rows.append({"id": s["id"], "arm": s["arm"], "scene": s["scene"],
                     "quote_any_per1k": s["metrics"]["quote_any_per1k"],
                     "full_mean_sent_len": s["metrics"]["mean_sent_len"],
                     "full_share_le12": s["metrics"]["share_le12"],
                     **{f"nar_{k}": round(v, 3) if isinstance(v, float) else v
                        for k, v in nm.items()}})

    out = {"note": "nar_* = 删掉引号内对白后，仅叙述句的指标", "rows": rows, "by_arm": {}}
    print(f"{'臂/场景':16s}{'对白密度':>9s}{'全文句长':>9s}{'叙述句长':>9s}{'叙述≤12':>9s}")
    for arm in ("a", "b", "c"):
        for scene in ("dialogue", "combat"):
            g = [r for r in rows if r["arm"] == arm and r["scene"] == scene]
            agg = {
                "quote_any_per1k": round(mean([r["quote_any_per1k"] for r in g]), 3),
                "full_mean_sent_len": round(mean([r["full_mean_sent_len"] for r in g]), 3),
                "nar_mean_sent_len": round(mean([r["nar_mean_sent_len"] for r in g]), 3),
                "nar_share_le12": round(mean([r["nar_share_le12"] for r in g]), 3),
                "n": len(g)}
            out["by_arm"][f"{arm}/{scene}"] = agg
            print(f"{arm+'/'+scene:16s}{agg['quote_any_per1k']:9.2f}"
                  f"{agg['full_mean_sent_len']:9.2f}{agg['nar_mean_sent_len']:9.2f}"
                  f"{agg['nar_share_le12']:9.2f}")

    # 叙述句上的 a vs b 对比（去掉对白后还在不在）
    out["narration_contrasts"] = []
    for scene in ("dialogue", "combat"):
        va = [r["nar_mean_sent_len"] for r in rows if r["arm"] == "a" and r["scene"] == scene]
        vb = [r["nar_mean_sent_len"] for r in rows if r["arm"] == "b" and r["scene"] == scene]
        obs, p_left, p_right, p_two, min_one, sep = perm_tests(va, vb)
        c = {"scene": scene, "metric": "nar_mean_sent_len（仅叙述）",
             "mean_a": round(mean(va), 3), "mean_b": round(mean(vb), 3),
             "obs_b_minus_a": round(obs, 3), "d": round(cohens_d(va, vb), 3),
             "p_onesided_right": round(p_right, 4), "p_twosided": round(p_two, 4),
             "separated": bool(sep)}
        out["narration_contrasts"].append(c)
        print(f"  [仅叙述] {scene}: {c['mean_a']:.2f} → {c['mean_b']:.2f}  d {c['d']:+.3f} "
              f"p2 {c['p_twosided']:.3f}{'  完全分离' if sep else ''}")

    (R / "n2_confound.json").write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print("写入", R / "n2_confound.json")


if __name__ == "__main__":
    main()
