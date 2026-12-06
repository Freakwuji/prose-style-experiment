"""P76：换基座模型的判定（`plans/332`）——长度门 + `|d|` + AUC + M1/M2/M3。"""
from __future__ import annotations

import json
import re
import sys
from collections import defaultdict
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
from qq_feat_cache import feats_tag  # noqa: E402
from qq_author_auc import half_auc  # noqa: E402

HUMAN = ROOT / "results" / "qq_human_vs_gen2.json"
POOL = ROOT / "results" / "pool_n19"
OUT = ROOT / "results" / "qq_model_lever.json"
AX = ["O3c", "O3", "S1", "C2", "C", "Bc", "ci"]
REF = {"name": "deepseek-flash + lean6", "auc": 0.809, "batches": ["p64L_200", "p72L_200", "lean6_b2_200", "lean6_b3_200"]}
NEW = [("qwen-flash", "p76_qwen_200"), ("glm", "p76_glm_200")]
REPS = 30


def cjk_len(tag: str) -> np.ndarray:
    out = []
    for f in sorted((POOL / tag).glob("*.md")):
        t = f.read_text(encoding="utf-8-sig")
        out.append(len(re.findall(r"[\u4e00-\u9fff]", t)))
    return np.array(out, float)


def main() -> int:
    d = json.loads(HUMAN.read_text(encoding="utf-8"))
    byw = defaultdict(list)
    for r in d["human"]:
        byw[r["w"]].append(r["x"])
    H = np.vstack([np.array(v, float) for v in byw.values()])
    mu, sd = H.mean(0), H.std(0, ddof=1)

    print("=== 长度门（plans/332 §四）===")
    refL = np.concatenate([cjk_len(t) for t in REF["batches"]])
    print("参照 %-22s 中位 %.0f" % (REF["name"], np.median(refL)))
    ok_len = {}
    for mod, tag in NEW:
        L = cjk_len(tag)
        if len(L) == 0:
            print("⚠ 缺 %s" % tag)
            ok_len[mod] = None
            continue
        ratio = abs(np.median(L) - np.median(refL)) / max(np.median(refL), 1)
        ok_len[mod] = bool(ratio <= 0.30)
        print("%-8s %-16s n=%3d 中位 %.0f  与参照差 %.0f%%  %s"
              % (mod, tag, len(L), np.median(L), 100 * ratio,
                 "✅ 过门" if ok_len[mod] else "❌ 长度混淆"))

    print("\n=== 指标 ===")
    print("%-14s %-16s %6s %8s  %s" % ("模型", "批", "|d|", "AUC", "七轴 z"))
    rows = {}
    for mod, tag in NEW:
        try:
            M = feats_tag(tag)
        except FileNotFoundError:
            continue
        if len(M) == 0:
            continue
        z = (M.mean(0) - mu) / sd
        auc = half_auc(H, M, REPS, seed=11)
        rows[mod] = {"tag": tag, "n": int(len(M)), "l2": float(np.linalg.norm(z)),
                     "auc": float(auc), "z": [round(float(v), 3) for v in z]}
        print("%-14s %-16s %6.3f %8.4f  %s" % (mod, tag, np.linalg.norm(z), auc,
                                               " ".join("%s%+.2f" % (a, v) for a, v in zip(AX, z))))
    print("%-14s %-16s %6.3f %8.4f  （参照组均值）" % ("deepseek-flash", "4 批", 1.08, REF["auc"]))

    print("\n=== 判据（plans/332 §三）===")
    for mod, v in rows.items():
        d_auc = v["auc"] - REF["auc"]
        if ok_len.get(mod) is False:
            verdict = "不可判（长度混淆，只报数字）"
        elif abs(d_auc) >= 0.05:
            verdict = "M1 模型是大杠杆（比配方微调大一个量级）"
        elif abs(d_auc) >= 0.015:
            verdict = "M2 模型有可测影响但不大"
        else:
            verdict = "M3 模型无关"
        v["delta_auc"] = float(d_auc)
        v["verdict"] = verdict
        print("%-8s ΔAUC = %+.4f  ⇒ %s" % (mod, d_auc, verdict))
    OUT.write_text(json.dumps({"reference": REF, "models": rows}, ensure_ascii=False, indent=1),
                   encoding="utf-8")
    print("\n已写 %s" % OUT.name)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
