"""P82 判定（`plans/338`）：**先词面复核，再看指标**；然后 C1/C2/C3。"""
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
OUT = ROOT / "results" / "qq_p82.json"
AX = ["O3c", "O3", "S1", "C2", "C", "Bc", "ci"]
REF_TAGS = ["p64L_200", "p72L_200", "lean6_b2_200", "lean6_b3_200"]
NEW = "p82_nocmp_200"
CJK = re.compile(r"[\u4e00-\u9fff]")
SIM = re.compile(r"仿佛|宛如|犹如|好似|[像似][^。！？]{0,14}(一般|一样|似的)")


def sim_rate(tag: str) -> float:
    cjk = sim = 0
    for f in sorted((POOL / tag).glob("*.md")):
        t = f.read_text(encoding="utf-8-sig")
        cjk += len(CJK.findall(t))
        sim += len(SIM.findall(t))
    return 1000.0 * sim / max(cjk, 1)


def median_len(tag: str) -> float:
    L = [len(CJK.findall(f.read_text(encoding="utf-8-sig"))) for f in sorted((POOL / tag).glob("*.md"))]
    return float(np.median(L)) if L else 0.0


def main() -> int:
    d = json.loads(HUMAN.read_text(encoding="utf-8"))
    byw = defaultdict(list)
    for r in d["human"]:
        byw[r["w"]].append(r["x"])
    H = np.vstack([np.array(v, float) for v in byw.values()])
    mu, sd = H.mean(0), H.std(0, ddof=1)

    # ---- 1. 词面复核（先做，且能一票否决） ----
    print("=== 1. 词面独立复核（先于指标）===")
    ref = np.mean([sim_rate(t) for t in REF_TAGS])
    new = sim_rate(NEW)
    print("参照 lean6 组 比喻密度 = %.3f/千字（人类基线见 §四）" % ref)
    print("nocmp  批   比喻密度 = %.3f/千字   （%.0f%% of 参照）" % (new, 100 * new / max(ref, 1e-9)))
    word_ok = new < 0.25
    print("⇒ %s" % ("✅ 禁令在文本层面生效（<0.25/千字）" if word_ok
                    else "❌ 文本层面未生效（≥0.25/千字）"))
    lr, ln = median_len("p64L_200"), median_len(NEW)
    gate = abs(ln - lr) / max(lr, 1) <= 0.30
    print("长度门：参照 %.0f ／ 新批 %.0f  ⇒ %s" % (lr, ln, "✅ 过门" if gate else "❌ 不可判"))

    # ---- 2. 指标 ----
    Mr = np.vstack([feats_tag(t) for t in REF_TAGS])
    Mn = feats_tag(NEW)
    zr = (Mr.mean(0) - mu) / sd
    zn = (Mn.mean(0) - mu) / sd
    iC = AX.index("C")
    print("\n=== 2. 指标 ===")
    print("参照 lean6 组：|d|=%.3f  C_z=%+.2f  AUC=%.4f"
          % (np.linalg.norm(zr), zr[iC], half_auc(H, Mr, 30, seed=31)))
    print("nocmp  批    ：|d|=%.3f  C_z=%+.2f  AUC=%.4f"
          % (np.linalg.norm(zn), zn[iC], half_auc(H, Mn, 30, seed=31)))
    print("七轴 z（nocmp）：%s" % " ".join("%s%+.2f" % (a, v) for a, v in zip(AX, zn)))
    print("七轴变化（nocmp − 参照）：%s"
          % " ".join("%s%+.2f" % (a, v) for a, v in zip(AX, zn - zr)))

    # ---- 3. 判据 ----
    dC = float(zn[iC] - zr[iC])
    print("\n=== 3. 判据（plans/338 §三）===")
    print("ΔC_z = %+.3f" % dC)
    if not gate:
        verdict = "不可判（长度门未过）"
    elif not word_ok:
        verdict = "❌ 作废：指标与词面矛盾（禁令未在文本层生效）"
    elif dC <= -0.35:
        verdict = "C1 ✅ 词面禁令有效（第 7 次成功）"
    elif dC < -0.10:
        verdict = "C2 ⚠️ 部分有效"
    else:
        verdict = "C3 ❌ 又失败（第 7 次）：具体词禁令也压不住"
    print("⇒ %s" % verdict)

    OUT.write_text(json.dumps({
        "sim_ref": ref, "sim_new": new, "word_ok": word_ok, "len_gate": gate,
        "len_ref": lr, "len_new": ln,
        "z_ref": [round(float(v), 3) for v in zr], "z_new": [round(float(v), 3) for v in zn],
        "l2_ref": float(np.linalg.norm(zr)), "l2_new": float(np.linalg.norm(zn)),
        "delta_C": dC, "verdict": verdict,
    }, ensure_ascii=False, indent=1), encoding="utf-8")
    print("\n已写 %s" % OUT.name)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
