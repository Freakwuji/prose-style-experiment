"""P80 长度混淆的探索性处理：把四格全部**截断到等长**再算 `|d|`/AUC。

预注册 `plans/334` 的长度门（差 >30%）被 qwen 空 fill 踩到了（955 vs 732 = 30.5%），
故本节为**偏离预注册的探索性分析**，结论强度一律按"探索"计。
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
AX = ["O3c", "O3", "S1", "C2", "C", "Bc", "ci"]
CELLS = {
    "ds_空fill": ["s1_base_n140"],
    "ds_lean6": ["p64L_200", "p72L_200"],
    "qw_空fill": ["p76_qwen_base_100"],
    "qw_lean6": ["p76_qwen_200"],
}
CJK = re.compile(r"[\u4e00-\u9fff]")


def trunc(text: str, n: int) -> str:
    """按汉字数截断，尽量停在句末。"""
    idx = [m.start() for m in CJK.finditer(text)]
    if len(idx) < n:
        return text
    cut = idx[n - 1] + 1
    head = text[:cut]
    k = head.rfind("。")
    return head[: k + 1] if k >= int(cut * 0.75) else head


def cell_feats(tags: list[str], n: int) -> np.ndarray:
    rows = []
    for tag in tags:
        for f in sorted((POOL / tag).glob("*.md")):
            t = f.read_text(encoding="utf-8-sig")
            if len(CJK.findall(t)) < n:
                continue
            ft = B.feat(trunc(t, n))
            rows.append([ft[a] for a in AX])
    return np.array(rows, float)


def main() -> int:
    d = json.loads(HUMAN.read_text(encoding="utf-8"))
    byw = defaultdict(list)
    for r in d["human"]:
        byw[r["w"]].append(r["x"])
    H = np.vstack([np.array(v, float) for v in byw.values()])
    mu, sd = H.mean(0), H.std(0, ddof=1)
    for n in (150, 200, 250):
        print("=== 截断到 %d 汉字 ===" % n)
        out = {}
        for name, tags in CELLS.items():
            M = cell_feats(tags, n)
            if len(M) < 10:
                print("  %-10s 可用 %d 份（不足）" % (name, len(M)))
                continue
            z = (M.mean(0) - mu) / sd
            out[name] = dict(n=int(len(M)), l2=float(np.linalg.norm(z)),
                             auc=float(half_auc(H, M, 20, seed=17)),
                             z=[round(float(v), 2) for v in z])
            print("  %-10s n=%3d |d|=%.3f AUC=%.4f  %s"
                  % (name, len(M), out[name]["l2"], out[name]["auc"],
                     " ".join("%s%+.2f" % (a, v) for a, v in zip(AX, z))))
        if "ds_空fill" in out and "ds_lean6" in out and "qw_空fill" in out and "qw_lean6" in out:
            ds = out["ds_lean6"]["l2"] - out["ds_空fill"]["l2"]
            qw = out["qw_lean6"]["l2"] - out["qw_空fill"]["l2"]
            print("  ⇒ 填充效应：deepseek %+.3f ／ qwen %+.3f ｜ 模型差（lean6）：%+.3f"
                  % (ds, qw, out["qw_lean6"]["l2"] - out["ds_lean6"]["l2"]))
        (ROOT / "results" / ("qq_trunc_%d.json" % n)).write_text(
            json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
        print()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
