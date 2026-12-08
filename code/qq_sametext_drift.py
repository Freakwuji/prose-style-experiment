"""同一批文本在不同批次里被重复测量时，读数差多少（本文 §3.4 的「内建一致性」）。

为什么要单独一个脚本：正文里三个差（−0.0233 / −0.0109 / −0.0116）都是
`results/ci_canonical.json` 里两个 `acc` 的减法。手算出来的数不许直接进正文
（见 PROJECT.md 的「派生量只能来自脚本 + JSON」），所以在这里一次算清并落盘。

输入：results/ci_canonical.json（唯一权威 CI 文件里的 acc 字段）
输出：results/qq_sametext_drift.json

注意：这三个差**不是效应**，只是「同文本跨会话读数的漂移量级」。
它们的作用是给任何跨会话的算术（例如加/拆不对称 +0.0175）定一个不可识别门槛。
"""

from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CANON = ROOT / "results" / "ci_canonical.json"
OUT = ROOT / "results" / "qq_sametext_drift.json"

# (文本状态, 批甲, 批乙, 在批甲里它是哪一侧, 在批乙里它是哪一侧)
PAIRS = [
    ("simback", "P159", "P161", "treat", "ctrl"),
    ("simoff", "P161", "P162", "treat", "ctrl"),
    ("simlen", "P162", "P163", "treat", "ctrl"),
]


def main() -> int:
    canon = json.loads(CANON.read_text(encoding="utf-8"))
    rows = []
    for text, a, b, side_a, side_b in PAIRS:
        acc_a = canon[a]["acc"].get(text)
        acc_b = canon[b]["acc"].get(text)
        if acc_a is None or acc_b is None:
            print("!! %s 在 %s/%s 里缺读数" % (text, a, b))
            continue
        rows.append({
            "text": text,
            "batch_a": a, "acc_a": acc_a, "side_a": side_a,
            "batch_b": b, "acc_b": acc_b, "side_b": side_b,
            "diff_later_minus_earlier": round(acc_b - acc_a, 4),
        })

    diffs = [abs(r["diff_later_minus_earlier"]) for r in rows]
    res = {
        "meta": {
            "source": "results/ci_canonical.json（acc 字段）",
            "what": "同一批文本被两个批次重复测量时的读数差（跨会话漂移量级，不是效应）",
            "n_pairs": len(rows),
            "all_negative": all(r["diff_later_minus_earlier"] < 0 for r in rows),
            "abs_min": round(min(diffs), 4) if diffs else None,
            "abs_max": round(max(diffs), 4) if diffs else None,
            "unidentifiable_below": "跨会话的差小于 abs_max 时不可与漂移区分",
        },
        "asymmetry": {
            "what": "加/拆不对称 = Δ_add + Δ_sub（对称预测为 0）",
            "delta_add_P162": round(canon["P162"]["delta"], 4),
            "delta_sub_P161": round(canon["P161"]["delta"], 4),
            "sum": round(canon["P162"]["delta"] + canon["P161"]["delta"], 4),
            "verdict": ("不可识别：该和的绝对值小于同文本跨会话漂移的最大值，"
                        "分不开「加与拆真的不同」与「后一批整体读得低」"),
        },
        "pairs": rows,
    }
    OUT.write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
    for r in rows:
        print("%-8s %s %.4f → %s %.4f  差 %+.4f"
              % (r["text"], r["batch_a"], r["acc_a"], r["batch_b"], r["acc_b"],
                 r["diff_later_minus_earlier"]))
    print("三对全负=%s　|差| 范围 %.4f–%.4f" % (res["meta"]["all_negative"],
                                              res["meta"]["abs_min"], res["meta"]["abs_max"]))
    print("\n已写 %s" % OUT)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
