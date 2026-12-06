"""P91 判定（`plans/352`）：场景 3 vs 场景 1（同配置 lean6+state）的 AUC 差异。"""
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
OUT = ROOT / "results" / "qq_p91.json"
AX = ["O3c", "O3", "S1", "C2", "C", "Bc", "ci"]
REF = ["p64L_200", "p72L_200", "lean6_b2_200", "lean6_b3_200"]
NEW = "p91_sc3_200"
REF_AUC = 0.8086
CJK = re.compile(r"[\u4e00-\u9fff]")
SENT = re.compile(r"[。！？]+")
QUOTE = re.compile(r"[「『“\"]([^」』”\"]{1,400})[」』”\"]")


def form(tag: str) -> dict:
    files = sorted((POOL / tag).glob("*.md"))
    sents, cjk_t, dial, paras = 0, 0, 0, []
    for f in files:
        t = f.read_text(encoding="utf-8-sig")
        sents += len([s for s in SENT.split(t) if CJK.search(s)])
        cjk_t += len(CJK.findall(t))
        dial += sum(len(CJK.findall(q)) for q in QUOTE.findall(t))
        paras.append(len([p for p in t.split("\n") if CJK.search(p)]))
    n = max(len(files), 1)
    return dict(n=len(files), sents=sents / n, paras=float(np.mean(paras)),
                dial=100.0 * dial / max(cjk_t, 1),
                med=float(np.median([len(CJK.findall(f.read_text(encoding="utf-8-sig"))) for f in files])))


def main() -> int:
    d = json.loads(HUMAN.read_text(encoding="utf-8"))
    byw = defaultdict(list)
    for r in d["human"]:
        byw[r["w"]].append(r["x"])
    H = np.vstack([np.array(v, float) for v in byw.values()])
    mu, sd = H.mean(0), H.std(0, ddof=1)

    print("=== 1. 形式门 ===")
    fr, fn = form("p64L_200"), form(NEW)
    print("%-12s %6s %6s %6s %6s %6s" % ("批", "n", "句数", "段数", "对话%", "中位字"))
    for tag, m in (("场景1(p64L)", fr), ("场景3", fn)):
        print("%-12s %6d %6.1f %6.1f %6.1f %6.0f"
              % (tag, m["n"], m["sents"], m["paras"], m["dial"], m["med"]))
    p1 = abs(fn["med"] - fr["med"]) / max(fr["med"], 1) <= 0.30
    p2 = 8 <= fn["paras"] <= 12 and 30 <= fn["sents"] <= 45 and fn["dial"] >= 5.0
    print("P1 长度门 ⇒ %s ｜ P2 形式门 ⇒ %s" % ("✅" if p1 else "❌", "✅" if p2 else "❌"))

    print("\n=== 2. 指标 ===")
    Mr = np.vstack([feats_tag(t) for t in REF])
    Mn = feats_tag(NEW)
    zr = (Mr.mean(0) - mu) / sd
    zn = (Mn.mean(0) - mu) / sd
    auc_n = half_auc(H, Mn, 30, seed=83)
    auc_r = float(np.mean([half_auc(H, feats_tag(t), 30, seed=83) for t in REF]))
    print("场景1 四批 AUC=%.4f ｜ 场景3 AUC=%.4f ｜ |d|=%.3f"
          % (auc_r, auc_n, np.linalg.norm(zn)))
    print("Δz（场景3 − 场景1）：%s"
          % " ".join("%s%+.2f" % (a, v) for a, v in zip(AX, zn - zr)))

    print("\n=== 3. 判据（`plans/352 §二`）===")
    delta = float(auc_n) - REF_AUC
    if not (p1 and p2):
        v = "不可判（前提门未过）"
    elif abs(delta) < 0.03:
        v = "SC1 ✅ 场景稳定（|Δ|<0.03）⇒ 既有结论可外推到科幻类场景"
    elif abs(delta) < 0.08:
        v = "SC2 ⚠️ 有场景效应（0.03≤|Δ|<0.08）⇒ 结论须加\"场景1\"限定"
    else:
        v = "SC3 ❌ 场景是第一阶变量（|Δ|≥0.08）⇒ 本线结论降级为场景1专属"
    print("ΔAUC = %+.4f ⇒ %s" % (delta, v))

    OUT.write_text(json.dumps({
        "form_ref": fr, "form_new": fn, "premise_len": p1, "premise_form": p2,
        "auc_ref": auc_r, "auc_new": float(auc_n), "delta": delta,
        "l2_new": float(np.linalg.norm(zn)),
        "z_sc3": [round(float(v), 3) for v in zn],
        "z_delta_vs_sc1": [round(float(v), 3) for v in (zn - zr)],
        "verdict": v,
    }, ensure_ascii=False, indent=1), encoding="utf-8")
    print("\n已写 %s" % OUT.name)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
