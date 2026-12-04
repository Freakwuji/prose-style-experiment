# -*- coding: utf-8 -*-
"""A3 结果分析：把 sheet.csv 回填的分数与 key.json 对齐，算人/机 AUC。"""
import csv, json, statistics as st
from pathlib import Path

HERE = Path(__file__).resolve().parent
key = json.loads((HERE / "key.json").read_text(encoding="utf-8"))
rows = list(csv.DictReader((HERE / "sheet.csv").read_text(encoding="utf-8").splitlines()))


def auc(pos, neg):
    c = 0.0
    for a in pos:
        for b in neg:
            c += 1.0 if a > b else (0.5 if a == b else 0.0)
    return c / (len(pos) * len(neg))

for col in ("human_likeness", "readability"):
    h, m = [], []
    for r in rows:
        v = r.get(col, "").strip()
        if not v:
            continue
        x = float(v)
        (h if key[r["id"]] == "human" else m).append(x)
    if not h or not m:
        print(f"{col}: 数据不足（人 {len(h)} / 机 {len(m)}）")
        continue
    print(f"{col}: 人 {st.mean(h):.2f} / 机 {st.mean(m):.2f} / AUC {auc(m, h):.3f}")
print("\n解释：AUC>0.5 = 读者更偏向人类稿；AUC≈0.5 = 读不出差别。")
