# -*- coding: utf-8 -*-
"""刘慈欣参照池的分场景基线（等长窗口口径，与 metrics.window_baseline 一致）。

为什么要分场景：全篇 para_mean_len 77 字是"大段叙述"的特征；
对话密集段落的段落长度天然更短，拿全篇均值去要求对话场景会逼出怪排版。
所以按 quote / action 密度切出对白密集、动作密集两个口径，各自给目标。

窗口 700–1300 字，按段落累积，与作者旧基线的建法相同（可直接对比）。
输出 results/lc_scene.json。
"""
import json
import statistics as st
import sys
from pathlib import Path

ROOT = Path(r"D:\My World\Study\项目\文风")
sys.path.insert(0, str(ROOT / "code"))

import corpus_pools as cp                      # noqa: E402
from split_liucixin import SRC, split_works     # noqa: E402
from metrics import metrics, paragraphs, n_chars  # noqa: E402
from style_dims import BASE_DIMS, NEW_DIMS      # noqa: E402

DIMS = BASE_DIMS + NEW_DIMS
OUT = ROOT / "results" / "lc_scene.json"
LO, HI = 700, 1300


def windows(text: str):
    buf = ""
    for p in paragraphs(text):
        buf = (buf + "\n" + p) if buf else p
        if n_chars(buf) >= LO:
            if n_chars(buf) <= HI:
                yield buf
            buf = ""


def agg(rows):
    out = {}
    for k in DIMS:
        xs = [r[k] for r in rows if k in r]
        if not xs:
            continue
        out[k] = {"mean": round(sum(xs) / len(xs), 3), "sd": round(st.pstdev(xs), 3)}
    return out


def main() -> int:
    text = SRC.read_text(encoding="utf-8-sig", errors="replace")
    _, works, _ = split_works(text)
    by = {w["num"]: w for w in works}
    pools = json.loads((ROOT / "results" / "corpus_pools.json").read_text(encoding="utf-8"))
    nums = pools["pools"]["reference"]["nums"]

    all_w, dlg, act = [], [], []
    for n in nums:
        body, _ = cp.clean(by[n]["body"], n)
        for w in windows(body):
            m = metrics(w)
            m.update({
                "empty_bigword_per1k": 0, "connective_per1k": 0, "translationese_per1k": 0,
                "cliche_metaphor_per1k": 0, "not_but_per1k": 0, "omni_verb_per1k": 0,
                "colon_enum_per1k": 0, "paren_ru_per1k": 0, "quote_combo_per1k": 0,
                "adj_para_sim": 0, "para_head_repeat": 0,
            })
            all_w.append(m)
            if m["quote_any_per1k"] >= 15.0:
                dlg.append(m)
            if m["action_per1k"] >= 6.0:
                act.append(m)

    payload = {"window": [LO, HI], "all": {"n": len(all_w), **agg(all_w)},
               "dialogue_dense": {"n": len(dlg), **agg(dlg)},
               "action_dense": {"n": len(act), **agg(act)}}
    OUT.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")

    keys = ["mean_sent_len", "sent_len_cv", "share_le12", "share_gt35",
            "para_mean_len", "quote_any_per1k", "dash_per1k", "share_short_para"]
    print(f"windows: all={len(all_w)} dialogue_dense={len(dlg)} action_dense={len(act)}")
    print(f"{'口径':<16}" + "".join(f"{k[:12]:>14}" for k in keys))
    for name, rows in (("all", all_w), ("dialogue_dense", dlg), ("action_dense", act)):
        a = agg(rows)
        print(f"{name:<16}" + "".join(f"{a[k]['mean']:>9.2f}({a[k]['sd']:.2f})"[:14] for k in keys))
    print(f"\n-> {OUT}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
