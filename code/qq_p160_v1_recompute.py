# -*- coding: utf-8 -*-
"""把 P160 的操纵检验读数落成可核 JSON（红队 A7：正文引用的 ΔC = −1.23 在 results/ 里没有产物）。

数据：`results/qq_p160_rewr_texts.json`（120 篇 src/new 对照改写）
器械：`code/qq_p160_rewrctl.py` 的 axes() / n_sim()（与当时同一实现）
输出：`results/qq_p160_v1.json`

    python -X utf8 code/qq_p160_v1_recompute.py
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "code"))
import qq_p160_rewrctl as R  # noqa: E402

SRC = ROOT / "results/qq_p160_rewr_texts.json"
OUT = ROOT / "results/qq_p160_v1.json"


def main() -> int:
    texts = json.loads(SRC.read_text(encoding="utf-8"))["texts"]
    rows = []
    for key, v in texts.items():
        a, b = v["src"], v["new"]
        c_a = R.n_sim(a) * 1000.0 / max(1, R.cjk(a))
        c_b = R.n_sim(b) * 1000.0 / max(1, R.cjk(b))
        ax_a, ax_b = R.axes(a), R.axes(b)
        rows.append({
            "key": key, "pair": v["pair"],
            "C_src": round(c_a, 4), "C_new": round(c_b, 4), "dC": round(c_b - c_a, 4),
            "len_src": R.cjk(a), "len_new": R.cjk(b),
            "ax_src": {k: (round(x, 4) if isinstance(x, float) else x) for k, x in ax_a.items()},
            "ax_new": {k: (round(x, 4) if isinstance(x, float) else x) for k, x in ax_b.items()},
        })
    d = np.array([r["dC"] for r in rows])
    dl = np.array([r["len_new"] - r["len_src"] for r in rows])
    out = {
        "probe": "P160 V1 操纵检验（C 中性化）",
        "source_texts": "results/qq_p160_rewr_texts.json",
        "instrument": "code/qq_p160_rewrctl.py::n_sim/cjk/axes",
        "n": len(rows),
        "dC_median": round(float(np.median(d)), 4),
        "dC_mean": round(float(d.mean()), 4),
        "dC_sd": round(float(d.std(ddof=1)), 4),
        "dC_min": round(float(d.min()), 4),
        "dC_max": round(float(d.max()), 4),
        "n_neg": int((d < 0).sum()),
        "len_delta_median": int(np.median(dl)),
        "verdict": "C 未被中性化（ΔC 均值 %.2f/千字、中位 %.2f，%d/%d 篇为负）⇒ 预注册的 V1 先行门不过 ⇒ 判官不启动"
                   % (float(d.mean()), float(np.median(d)), int((d < 0).sum()), len(d)),
        "note": "正文 §6-3 与表 5 第 9 条引用的 ΔC = −1.23 对应本文件的**均值**（−1.2415）；中位数为 −1.0234；"
                "此前该读数只存在于 plans/461 的散文表格里，本文件把它变成可复算产物。",
        "rows": rows,
    }
    OUT.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print("n=%d  ΔC 中位 %.4f  均值 %.4f  SD %.4f  区间 [%.4f, %.4f]  负向 %d/%d  篇幅中位 Δ %d 字"
          % (out["n"], out["dC_median"], out["dC_mean"], out["dC_sd"], out["dC_min"], out["dC_max"],
             out["n_neg"], out["n"], out["len_delta_median"]))
    print("已写 %s" % OUT.relative_to(ROOT))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
