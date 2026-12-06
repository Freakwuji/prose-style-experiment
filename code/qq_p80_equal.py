"""P80 修正：**同一模型内两格等长**后再比填充效应（不做选择性丢弃）。

人类 chunk 中位约 765 字（p10 571 / p90 907），故本线主分析（机器全文 753–808）长度本就匹配。
唯一不匹配的是 `qwen 空fill`（955）vs `qwen lean6`（732）⇒ 本节只处理这一处。
"""
from __future__ import annotations

import json
import re
import sys
from collections import defaultdict
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
import band_twoside as B  # noqa: E402
from qq_author_auc import half_auc  # noqa: E402

POOL = ROOT / "results" / "pool_n19"
HUMAN = ROOT / "results" / "qq_human_vs_gen2.json"
OUT = ROOT / "results" / "qq_p80_equal.json"
AX = ["O3c", "O3", "S1", "C2", "C", "Bc", "ci"]
CJK = re.compile(r"[\u4e00-\u9fff]")
PAIRS = {
    "deepseek-flash": ("s1_base_n140", ["p64L_200", "p72L_200"]),
    "qwen-flash": ("p76_qwen_base_100", ["p76_qwen_200"]),
}


def cap(text: str, n: int) -> str:
    idx = [m.start() for m in CJK.finditer(text)]
    if len(idx) <= n:
        return text
    cut = idx[n - 1] + 1
    head = text[:cut]
    k = head.rfind("。")
    return head[: k + 1] if k >= int(cut * 0.8) else head


def lens(tags: list[str]) -> np.ndarray:
    out = []
    for tag in tags:
        for f in sorted((POOL / tag).glob("*.md")):
            out.append(len(CJK.findall(f.read_text(encoding="utf-8-sig"))))
    return np.array(out, float)


def feats(tags: list[str], n: int) -> np.ndarray:
    rows = []
    for tag in tags:
        for f in sorted((POOL / tag).glob("*.md")):
            ft = B.feat(cap(f.read_text(encoding="utf-8-sig"), n))
            rows.append([ft[a] for a in AX])
    return np.array(rows, float)


def main() -> int:
    d = json.loads(HUMAN.read_text(encoding="utf-8"))
    byw = defaultdict(list)
    for r in d["human"]:
        byw[r["w"]].append(r["x"])
    H = np.vstack([np.array(v, float) for v in byw.values()])
    mu, sd = H.mean(0), H.std(0, ddof=1)
    res = {}
    for model, (base_tags, lean_tags) in PAIRS.items():
        lb, ll = lens([base_tags]), lens(lean_tags)
        T = int(min(np.median(lb), np.median(ll)))
        print("=== %s ：两格等长到 %d 字（原中位 %.0f / %.0f）==="
              % (model, T, np.median(lb), np.median(ll)))
        row = {}
        for name, tags in (("空fill", [base_tags]), ("lean6", lean_tags)):
            M = feats(tags, T)
            z = (M.mean(0) - mu) / sd
            row[name] = {"n": int(len(M)), "l2": float(np.linalg.norm(z)),
                         "auc": float(half_auc(H, M, 30, seed=23)),
                         "z": [round(float(v), 2) for v in z]}
            print("  %-6s n=%3d |d|=%.3f AUC=%.4f  %s"
                  % (name, len(M), row[name]["l2"], row[name]["auc"],
                     " ".join("%s%+.2f" % (a, v) for a, v in zip(AX, z))))
        row["delta_fill"] = row["lean6"]["l2"] - row["空fill"]["l2"]
        row["T"] = T
        print("  ⇒ 填充效应 = %+.3f" % row["delta_fill"])
        res[model] = row
        print()
    ds = res["deepseek-flash"]
    qw = res["qwen-flash"]
    print("=== 结论 ===")
    print("填充效应：deepseek %+.3f ／ qwen %+.3f  ⇒ 差 %+.3f"
          % (ds["delta_fill"], qw["delta_fill"], qw["delta_fill"] - ds["delta_fill"]))
    print("模型差（lean6）：%+.3f" % (qw["lean6"]["l2"] - ds["lean6"]["l2"]))
    OUT.write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
    print("已写 %s" % OUT.name)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
