# -*- coding: utf-8 -*-
"""C1 结算前的自查（零调用）：器械、配对、correct 语义、判据输入四项各自独立复核一遍。

跑法：python -X utf8 code/qq_c1_selfcheck.py
"""
from __future__ import annotations

import collections
import json
import re
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
TRIG = re.compile(r"(?:好像|如同|仿佛|宛如|像)")
fail = []

tx = json.loads((ROOT / "results/qq_c1_texts.json").read_text(encoding="utf-8"))["texts"]
off = json.loads((ROOT / "results/qq_p161_simoff_texts.json").read_text(encoding="utf-8"))["texts"]

# 1) 器械：① ctrl 必须是「simoff 只删虚词」；② treat 必须 = ctrl **只插入触发词**；
#    ③ treat 的可数触发词数必须严格多于 ctrl。（第一版这里写错了：拿去虚词后的全文比全文，
#    忘了 treat 里还多着插入的触发词，于是 84 篇全判违规——是**检查写错**，不是器械错。）
import difflib

n_bad_trig = n_bad_ctrl = n_bad_treat = 0
for k, v in tx.items():
    base = off[k]["new"]
    if re.sub("[的了着]", "", v["ctrl"]) != re.sub("[的了着]", "", base):
        n_bad_ctrl += 1
    for tag, word in [
            (t, v["treat"][j1:j2])
            for t, _i1, _i2, j1, j2 in difflib.SequenceMatcher(a=v["ctrl"], b=v["treat"],
                                                               autojunk=False).get_opcodes()
            if t != "equal"]:          # 只看差异段；equal 段当然不是触发词，第一版把它也算进去了
        if not (tag == "insert" and TRIG.fullmatch(word)):
            n_bad_treat += 1
            break
    if len(TRIG.findall(v["treat"])) <= len(TRIG.findall(v["ctrl"])):
        n_bad_trig += 1
print("[1] 器械：%d/%d 篇 ctrl＝simoff 减虚词；%d/%d 篇 treat＝ctrl 只插触发词；"
      "%d/%d 篇 treat 触发词更多"
      % (len(tx) - n_bad_ctrl, len(tx), len(tx) - n_bad_treat, len(tx),
         len(tx) - n_bad_trig, len(tx)))
if n_bad_ctrl or n_bad_treat or n_bad_trig:
    fail.append("器械")

# 2) 长度：两臂字数差必须很小（等长是本批的核心承诺）
dl = [len(v["treat"]) - len(v["ctrl"]) for v in tx.values()]
print("[2] 两臂字数差：min %+d / max %+d / 中位 %+.1f" % (min(dl), max(dl), float(np.median(dl))))
if max(abs(x) for x in dl) > 8:
    fail.append("等长")

# 3) 配对平衡：每条件在 MH/HM 两侧各半，且 treat/ctrl 都覆盖了全部 84 篇
rec = json.loads((ROOT / "results/qq_c1_judge.json").read_text(encoding="utf-8"))["records"]
cnt = collections.Counter((r["cond"], r["order"]) for r in rec.values())
print("[3] 设计格平衡：%s" % dict(cnt))
if len(set(cnt.values())) != 1:
    fail.append("格不平衡")
items = {(r["cond"]) for r in rec.values()}
per_item = collections.Counter((r["pair"], r["item"], r["cond"]) for r in rec.values())
if set(per_item.values()) != {10}:
    fail.append("每篇每条件不是 10 次：%s" % sorted(set(per_item.values())))
print("    每篇每条件次数集合：%s（应 {10}）；覆盖篇对 %d"
      % (sorted(set(per_item.values())), len({(r["pair"], r["item"]) for r in rec.values()})))

# 4) correct 语义：MH 时甲=机稿 ⇒ 正确=选乙；HM 时甲=真人 ⇒ 正确=选甲。逐条重推，不许信字段
bad = 0
for r in rec.values():
    want = "乙" if r["order"] == "MH" else "甲"
    if bool(r["pick"] == want) != bool(r["correct"]):
        bad += 1
print("[4] correct 字段逐条重推：违规 %d/%d（0 才说明「正确=选真人侧」这条语义没写反）"
      % (bad, len(rec)))
if bad:
    fail.append("correct 语义")

# 5) raw_head 覆盖率（第 18 道闸的要求）
no_raw = sum(1 for r in rec.values() if not r.get("raw_head"))
print("[5] raw_head 缺失 %d/%d" % (no_raw, len(rec)))
if no_raw:
    fail.append("raw_head")

# 6) 判据输入：Δ 与 canonical 逐位、族符号与 report 一致
can = json.loads((ROOT / "results/ci_canonical.json").read_text(encoding="utf-8"))["C1"]
res = json.loads((ROOT / "results/qq_c1_judge.json").read_text(encoding="utf-8"))["result"]
same = all([abs(res["delta"] - can["delta"]) < 1e-12,
            res["ci_item"] == can["ci_item"], res["ci_twoway"] == can["ci_twoway"]])
print("[6] Δ/CI 与 canonical 逐位一致：%s（Δ %+.4f，篇 %s，双向 %s）"
      % (same, can["delta"], can["ci_item"], can["ci_twoway"]))
if not same:
    fail.append("CI 不同源")

# 7) 独立重算 Δ（不读 result 字段，从 records 现算）
acc = {}
for c in ("treat", "ctrl"):
    acc[c] = float(np.mean([r["correct"] for r in rec.values() if r["cond"] == c]))
print("[7] 现算 acc(treat) %.4f / acc(ctrl) %.4f ⇒ Δ %+.4f（result 里是 %+.4f）"
      % (acc["treat"], acc["ctrl"], acc["treat"] - acc["ctrl"], res["delta"]))
if abs((acc["treat"] - acc["ctrl"]) - res["delta"]) > 5e-5:
    fail.append("Δ 复算不符")

print("\n%s" % ("✅ 自查通过：器械/等长/平衡/语义/raw/CI/复算 七项无违例"
                if not fail else "❌ 自查发现问题：%s" % ", ".join(fail)))
raise SystemExit(1 if fail else 0)
