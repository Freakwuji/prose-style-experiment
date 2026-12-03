# -*- coding: utf-8 -*-
"""T13-② 留一场景自查：用 4 个场景的装置排序，去预测第 5 个场景的胜负方向。

为什么做：5 个场景既用于调装置又用于评测。若「装置排序」只在见过的场景成立，
之前所有「哪个装置更像人」的结论都不能外推。做法是标准的 leave-one-scene-out：

  对每个场景 s：
    1. 只用**其它 4 个场景**的票，按装置（N13/N14）算机器胜率，得到排序；
    2. 在 s 上读同一对装置的观测排序；
    3. 两边都 n≥MIN_VOTES（6）才算「可判」，方向一致记命中、相反记落空；
       任一侧 n<6 记「无法判」（pilot，不记命中也不记落空）。

口径：只报命中/落空/无法判的计数，**不**把无法判当命中。票不足时本脚本的价值是
先把方法与验收摆好，票到了直接跑。

用法：
  python -X utf8 code/leave_one_scene.py            # 打印
  python -X utf8 code/leave_one_scene.py --json      # 写 results/controls_leave_one_scene.json
"""
from __future__ import annotations

import argparse
import json
import sys
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

from h6_summary import resolve      # noqa: E402  甲/乙 + ord → 臂名 的唯一权威实现
from make_board import rows_of     # noqa: E402

MIN_VOTES = 6
WAVES = {"1": ("eval_keys", "pool_index.json", "pool_v*.json"),
         "2": ("eval_keys_v2", "pool_index_v2.json", "pool2_v*.json"),
         "3": ("eval_keys_v3", "pool_index_v3.json", "pool3_v*.json")}


def load() -> tuple[dict, dict, list[dict]]:
    keys, idx = {}, {}
    for kdir, ifile, pat in WAVES.values():
        f = ROOT / "results" / ifile
        if f.exists():
            idx.update(json.loads(f.read_text(encoding="utf-8"))["index"])
        for kf in (ROOT / "results" / kdir).glob(pat):
            keys.update(json.loads(kf.read_text(encoding="utf-8")))
    rows = rows_of("select uid,item,pick,ord from eval_answers where tag like 'pool%' order by id")
    return keys, idx, rows


def decode(keys: dict, idx: dict, rows: list[dict]) -> list[dict]:
    out = []
    for r in rows:
        it = r["item"]
        if it not in keys or idx.get(it, {}).get("instrument") == "h7":
            continue
        try:
            arm = resolve(keys, it, (r.get("pick") or "").strip(), int(r.get("ord") or 0))
        except (KeyError, ValueError):
            continue
        m = idx.get(it, {})
        out.append({"side": "机器" if arm != "人类" else "人类",
                    "scene": m.get("scene", "?"), "device": m.get("device", "?"), "item": it})
    return out


def cell_rate(rows: list[dict]) -> dict:
    c = defaultdict(Counter)
    for r in rows:
        c[(r["scene"], r["device"])][r["side"]] += 1
    return {k: {"k": v["机器"], "n": v["机器"] + v["人类"]} for k, v in c.items()}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()

    keys, idx, raw = load()
    dec = decode(keys, idx, raw)
    cells = cell_rate(dec)
    scenes = sorted({r["scene"] for r in dec} - {"?"})
    devices = sorted({r["device"] for r in dec} - {"?"})
    print("票 %d 条，场景 %d 个，装置 %s" % (len(dec), len(scenes), "/".join(devices)))
    if len(devices) < 2:
        print("装置不足 2 个，无法做排序预测。")
        return 0

    res, hit, miss, undec = [], 0, 0, 0
    print("\n== 留一场景（held-out = 该场景；训练 = 其余场景的合并胜率）")
    print("%-10s %-22s %-22s %s" % ("留出场景", "训练排序（机器胜率）", "该场景观测排序", "判定"))
    for s in scenes:
        train = [r for r in dec if r["scene"] != s]
        tc = cell_rate(train)
        tr_rate = {}
        for d in devices:
            k = sum(v["k"] for (sc, dd), v in tc.items() if dd == d)
            n = sum(v["n"] for (sc, dd), v in tc.items() if dd == d)
            if n:
                tr_rate[d] = (k / n, n)
        usable = [d for d in devices if tr_rate.get(d, (0, 0))[1] >= MIN_VOTES]
        if len(usable) < 2:
            print("%-10s %-22s %-22s %s" % (s, "训练样本不足", "—", "无法判（pilot）"))
            undec += 1
            res.append({"held_out": s, "verdict": "无法判", "reason": "训练侧 n<6"})
            continue
        pred = sorted(usable, key=lambda d: -tr_rate[d][0])
        obs = {d: cells.get((s, d), {"k": 0, "n": 0}) for d in usable}
        obs_usable = [d for d in usable if obs[d]["n"] >= MIN_VOTES]
        if len(obs_usable) < 2:
            print("%-10s %-22s %-22s %s"
                  % (s, " > ".join(pred), "/".join("%s %d/%d" % (d, obs[d]["k"], obs[d]["n"]) for d in usable),
                     "无法判（留出场景 n<6）"))
            undec += 1
            res.append({"held_out": s, "verdict": "无法判", "reason": "留出场景 n<6",
                        "train_rank": pred, "obs": obs})
            continue
        obs_order = sorted(obs_usable, key=lambda d: -obs[d]["k"] / obs[d]["n"])
        # 只看两两方向：pred 排序与 obs 排序是否一致（同一对装置的相对关系）
        same = all((pred.index(x) < pred.index(y)) == (obs_order.index(x) < obs_order.index(y))
                   for i, x in enumerate(usable) for y in usable[i + 1:]
                   if x in obs_order and y in obs_order)
        verdict = "命中" if same else "落空"
        hit += same
        miss += (not same)
        print("%-10s %-22s %-22s %s"
              % (s, " > ".join("%s %.0f%%" % (d, 100 * tr_rate[d][0]) for d in pred),
                 " > ".join("%s %d/%d" % (d, obs[d]["k"], obs[d]["n"]) for d in obs_order),
                 verdict + "（pilot，n 小）"))
        res.append({"held_out": s, "verdict": verdict, "train_rank": pred,
                    "obs": {d: obs[d] for d in usable}})

    print("\n== 汇总：命中 %d / 落空 %d / 无法判 %d（共 %d 个场景）" % (hit, miss, undec, len(scenes)))
    if hit + miss < 2:
        print("   可判场景不足 2 个 ⇒ **本轮不给外推结论**，方法与验收已就绪，票到了重跑。")
    else:
        print("   可判场景 %d 个，命中率 %.0f%%（仅登记，不作判决：票仍远低于预注册门槛）。"
              % (hit + miss, 100 * hit / (hit + miss)))

    if a.json:
        p = ROOT / "results" / "controls_leave_one_scene.json"
        p.write_text(json.dumps({"votes": len(dec), "scenes": scenes, "devices": devices,
                                 "cells": {"%s/%s" % k: v for k, v in cells.items()},
                                 "result": res, "hit": hit, "miss": miss, "undecidable": undec},
                                ensure_ascii=False, indent=1), encoding="utf-8")
        print("\n→ results/controls_leave_one_scene.json")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
