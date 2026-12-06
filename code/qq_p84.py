"""P84 判定（`plans/340`）：先查配额是否落地（P1），再判 K1/K2/K3。"""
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

POOL = ROOT / "results" / "pool_n19"
HUMAN = ROOT / "results" / "qq_human_vs_gen2.json"
OUT = ROOT / "results" / "qq_p84.json"
AX = ["O3c", "O3", "S1", "C2", "C", "Bc", "ci"]
REF_TAGS = ["p64L_200", "p72L_200", "lean6_b2_200", "lean6_b3_200"]
NEW = "p84_cal_200"
REF_AUC = 0.8090
CJK = re.compile(r"[\u4e00-\u9fff]")
SIM = re.compile(r"仿佛|宛如|犹如|好似|[像似][^。！？]{0,14}(一般|一样|似的)")


def rate(tag: str) -> float:
    cjk = sim = 0
    for f in sorted((POOL / tag).glob("*.md")):
        t = f.read_text(encoding="utf-8-sig")
        cjk += len(CJK.findall(t))
        sim += len(SIM.findall(t))
    return 1000.0 * sim / max(cjk, 1)


def med(tag: str) -> float:
    L = [len(CJK.findall(f.read_text(encoding="utf-8-sig"))) for f in sorted((POOL / tag).glob("*.md"))]
    return float(np.median(L)) if L else 0.0


def main() -> int:
    d = json.loads(HUMAN.read_text(encoding="utf-8"))
    byw = defaultdict(list)
    for r in d["human"]:
        byw[r["w"]].append(r["x"])
    H = np.vstack([np.array(v, float) for v in byw.values()])
    mu, sd = H.mean(0), H.std(0, ddof=1)
    iC = AX.index("C")

    print("=== 1. 前提检查（`plans/340 §四`）===")
    r = rate(NEW)
    p1 = 1.5 <= r <= 3.0
    print("P1 比喻密度 = %.3f/千字（人类 2.06，要求 1.5–3.0）⇒ %s"
          % (r, "✅ 配额落地" if p1 else "❌ 未落地"))
    lr, ln = med("p64L_200"), med(NEW)
    p2 = abs(ln - lr) / max(lr, 1) <= 0.30
    print("P2 长度：参照 %.0f ／ 新批 %.0f ⇒ %s" % (lr, ln, "✅ 过门" if p2 else "❌ 不可判"))

    print("\n=== 2. 指标 ===")
    Mr = np.vstack([feats_tag(t) for t in REF_TAGS])
    Mn = feats_tag(NEW)
    zr = (Mr.mean(0) - mu) / sd
    zn = (Mn.mean(0) - mu) / sd
    auc_r = half_auc(H, Mr, 30, seed=37)
    auc_n = half_auc(H, Mn, 30, seed=37)
    print("参照 lean6：|d|=%.3f C_z=%+.2f AUC=%.4f" % (np.linalg.norm(zr), zr[iC], auc_r))
    print("calib 批  ：|d|=%.3f C_z=%+.2f AUC=%.4f" % (np.linalg.norm(zn), zn[iC], auc_n))
    print("七轴 z（calib）：%s" % " ".join("%s%+.2f" % (a, v) for a, v in zip(AX, zn)))

    d_auc = float(auc_n - REF_AUC)
    print("\n=== 3. 判据（`plans/340 §三`）===")
    print("ΔAUC = %+.4f（对参照组均值 %.4f）" % (d_auc, REF_AUC))
    if not p2:
        verdict = "不可判（长度门未过）"
    elif not p1:
        verdict = "不可判（干预未落地：模型未执行配额）"
    elif d_auc <= -0.03:
        verdict = "K1 ✅ 轴靶正名：做出优于 lean6 的配置"
    elif d_auc < 0.03:
        verdict = "K2 ⚠️ 无差别：配额命中但不改变可分性 ⇒ 轴靶无用"
    else:
        verdict = "K3 ❌ 轴靶有害 ⇒ 路线彻底关闭"
    print("⇒ %s" % verdict)

    OUT.write_text(json.dumps({
        "sim_rate": r, "quota_ok": p1, "len_gate": p2,
        "z_ref": [round(float(v), 3) for v in zr], "z_new": [round(float(v), 3) for v in zn],
        "l2_ref": float(np.linalg.norm(zr)), "l2_new": float(np.linalg.norm(zn)),
        "auc_ref_computed": float(auc_r), "auc_new": float(auc_n),
        "delta_auc": d_auc, "verdict": verdict,
    }, ensure_ascii=False, indent=1), encoding="utf-8")
    print("\n已写 %s" % OUT.name)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
