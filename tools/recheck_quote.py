#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""引号口径纠错：用 quote_any_per1k 重算主实验的复合距离与对比，看结论是否改变。

背景：quote_per1k 只数 “”，51 份旧样本里有 10 份用「」或 ASCII "，被算成 0。
`quote_per1k` 是 6 个主指标之一，会污染复合距离。

输出 results/quote_correction.json（旧口径 vs 新口径，逐臂逐场景，以及 H1/H2 判定是否翻转）
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
from metrics import book_chapters, metrics  # noqa: E402
from stats import cohens_d, mean, perm_tests, psd  # noqa: E402

R = ROOT / "results"
MAIN = ["mean_sent_len", "sent_len_cv", "share_le12", "share_gt35", "dash_per1k", "quote_per1k"]
SCENES = {"dialogue": "dialogue", "combat": "action"}


def author_baseline():
    rows = [metrics(t) for _n, t in book_chapters()]
    mu_old = {k: mean([r[k] for r in rows]) for k in MAIN}
    mu_new = dict(mu_old)
    mu_new["quote_per1k"] = mean([r["quote_any_per1k"] for r in rows])
    sd = {k: psd([r[k] for r in rows]) for k in MAIN}
    sd_new = dict(sd)
    sd_new["quote_per1k"] = psd([r["quote_any_per1k"] for r in rows])
    return mu_old, mu_new, sd, sd_new


def d_of(m, mu, sd):
    return sum(abs(m[k] - mu[k]) / sd[k] for k in MAIN) / len(MAIN)


def load_all():
    out = []
    for fn in ("results.json", "results_m2.json", "results_m3.json"):
        d = json.loads((R / fn).read_text(encoding="utf-8"))
        for s in d["samples"]:
            if s.get("status") != "ok":
                continue
            f = ROOT / s["sample_file"]
            if not f.exists():
                continue
            m = metrics(f.read_text(encoding="utf-8"))
            out.append((fn, s, m))
    return out


def main():
    mu_old, mu_new, sd_old, sd_new = author_baseline()
    print(f"作者基线 引号 旧 {mu_old['quote_per1k']:.3f} → 新 {mu_new['quote_per1k']:.3f}")
    rows = load_all()
    print(f"读入样本 {len(rows)}")

    cells = {}
    for fn, s, m in rows:
        arm = s["arm"]
        scene = SCENES.get(s["scene"], s["scene"])
        key = f"{scene}/{arm}"
        cells.setdefault(key, {"old": [], "new": []})
        cells[key]["old"].append(d_of(m, mu_old, sd_old))
        cells[key]["new"].append(d_of(m, mu_new, sd_new))

    out = {"note": "quote_per1k 只数 “”；quote_any 数 “”「」ASCII\"。作者基线与复合距离两种口径都算一遍",
           "author_baseline": {"quote_old": round(mu_old["quote_per1k"], 4),
                               "quote_new": round(mu_new["quote_per1k"], 4)},
           "cells": {}, "contrasts": {}}
    print(f"\n{'场景/臂':14s}{'旧距离':>10s}{'新距离':>10s}{'变化':>10s}")
    for k in sorted(cells):
        o, n = mean(cells[k]["old"]), mean(cells[k]["new"])
        out["cells"][k] = {"d_old": round(o, 4), "d_new": round(n, 4), "delta": round(n - o, 4),
                           "n": len(cells[k]["old"])}
        print(f"{k:14s}{o:10.4f}{n:10.4f}{n-o:+10.4f}")

    # H1 = C vs B（对话，方向 C 更近）；H2 = D vs C（方向 D 更近）
    def cmp(scene, a, b):
        ka, kb = f"{scene}/{a}", f"{scene}/{b}"
        if ka not in cells or kb not in cells:
            return None
        res = {}
        for tag in ("old", "new"):
            va, vb = cells[ka][tag], cells[kb][tag]
            obs, p_left, p_right, p_two, min_one, sep = perm_tests(va, vb)
            d = cohens_d(va, vb)
            closer = b if obs < 0 else a
            res[tag] = {"obs_b_minus_a": round(obs, 4), "d": round(d, 3),
                        "p_onesided_left": round(p_left, 4), "p_twosided": round(p_two, 4),
                        "min_p": round(min_one, 4), "separated": bool(sep), "closer": closer}
        res["verdict_flipped"] = res["old"]["closer"] != res["new"]["closer"]
        return res

    for name, (scene, a, b) in {"H1 C vs B (dialogue)": ("dialogue", "B", "C"),
                                "H1 C vs B (combat)": ("action", "B", "C"),
                                "H2 D vs C (dialogue)": ("dialogue", "C", "D"),
                                "H2 D vs C (combat)": ("action", "C", "D"),
                                "post A vs B (dialogue)": ("dialogue", "A", "B"),
                                "post A vs C (dialogue)": ("dialogue", "A", "C"),
                                "post A vs B (combat)": ("action", "A", "B"),
                                "post A vs C (combat)": ("action", "A", "C")}.items():
        r = cmp(scene, a, b)
        if r:
            out["contrasts"][name] = r
            print(f"\n{name}: 旧 更近={r['old']['closer']} (d {r['old']['d']:+.3f}, p2 {r['old']['p_twosided']:.3f})"
                  f" | 新 更近={r['new']['closer']} (d {r['new']['d']:+.3f}, p2 {r['new']['p_twosided']:.3f})"
                  f"{'  ← 翻转' if r['verdict_flipped'] else ''}")

    flipped = [k for k, v in out["contrasts"].items() if v["verdict_flipped"]]
    out["summary"] = {"n_contrasts": len(out["contrasts"]), "flipped": flipped}
    (R / "quote_correction.json").write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print("\n判定翻转:", flipped or "无")
    print("写入", R / "quote_correction.json")


if __name__ == "__main__":
    main()
