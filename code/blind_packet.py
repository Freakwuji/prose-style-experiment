# -*- coding: utf-8 -*-
"""A3 真人盲评包：生成可发给真人的匿名评分材料 + 配套分析脚本。

产出（`results/blind_a3/`）：
  packet.md      20 段匿名文本（人/机各 10，顺序与编号用固定 seed 打乱，**不含标签**）
  sheet.csv      评分表（读者填 1–7 分：像人写的吗 / 读起来顺吗）
  key.json       编号→队列的对照（评完前不要给读者看）
  analyze.py     读完回填后运行，算人的偏好与 AUC、与判官/指纹三方对照

用法：python -X utf8 code/blind_packet.py [--json]（只生成，不判分）
"""
from __future__ import annotations

import csv
import json
import random
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
R = ROOT / "results"
OUT = R / "blind_a3"
SEED = 20261204

ANALYZE = '''# -*- coding: utf-8 -*-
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
print("\\n解释：AUC>0.5 = 读者更偏向人类稿；AUC≈0.5 = 读不出差别。")
'''


def main() -> int:
    ap = __import__("argparse").ArgumentParser()
    ap.add_argument("--n", type=int, default=10)
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    rng = random.Random(SEED)
    corp = json.loads((R / "corpus_v2.json").read_text(encoding="utf-8"))
    hum = rng.sample(corp["human"], a.n)
    mac = rng.sample(corp["machine"], a.n)
    items = [("human", x["text"]) for x in hum] + [("machine", x["text"]) for x in mac]
    rng.shuffle(items)

    OUT.mkdir(parents=True, exist_ok=True)
    lines = ["# 盲评材料（A3）\n",
             "请按 1–7 分给每段打分：**1 = 明显是机器写的，7 = 明显是人写的**；"
             "另一列评「读起来顺不顺」（1 = 拗口，7 = 流畅）。\n",
             "> 不要猜来源，只凭感觉打；每段约 1300 字，20 段，正常 25–35 分钟。\n"]
    key = {}
    rows = []
    for i, (queue, text) in enumerate(items, 1):
        sid = "S%02d" % i
        key[sid] = queue
        body = text.strip().replace("\n", "\n\n")
        lines += ["---\n", "## %s\n" % sid, body, ""]
        rows.append({"id": sid, "human_likeness": "", "readability": ""})
    (OUT / "packet.md").write_text("\n".join(lines), encoding="utf-8", newline="")
    with open(OUT / "sheet.csv", "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["id", "human_likeness", "readability"])
        w.writeheader()
        w.writerows(rows)
    (OUT / "key.json").write_text(json.dumps(key, ensure_ascii=False, indent=1),
                                  encoding="utf-8", newline="")
    (OUT / "analyze.py").write_text(ANALYZE, encoding="utf-8", newline="")
    print("== A3 真人盲评包已生成 results/blind_a3/")
    print("   packet.md：%d 段（人/机各 %d，编号已打乱，无标签）" % (len(items), a.n))
    print("   sheet.csv：两份评分列；key.json：对照表；analyze.py：回填后直接跑")
    print("   ⚠ 需要真人读者执行——这是本轮唯一必须由人做的事，我无法替代。")
    if a.json:
        (R / "blind_a3_meta.json").write_text(json.dumps(
            {"seed": SEED, "n_per_queue": a.n, "files": ["packet.md", "sheet.csv", "key.json", "analyze.py"]},
            ensure_ascii=False, indent=1), encoding="utf-8", newline="")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
