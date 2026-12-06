"""P90 判定（`plans/348 §四`）：位置规则能否执行（X1/X2/X3）→ 再判 AUC（Y1/Y2/Y3）。

除总体句长分布外，**直接测位置合规**：
- `head40` = 首句 ≥40 字的自然段占比（位置规则的核心）
- `tail8`  = 末句 ≤8 字的自然段占比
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
from qq_feat_cache import feats_tag  # noqa: E402
from qq_author_auc import half_auc  # noqa: E402

POOL = ROOT / "results" / "pool_n19"
HUMAN = ROOT / "results" / "qq_human_vs_gen2.json"
OUT = ROOT / "results" / "qq_p90.json"
AX = ["O3c", "O3", "S1", "C2", "C", "Bc", "ci"]
REF_TAGS = ["p64L_200", "p72L_200", "lean6_b2_200", "lean6_b3_200"]
NEW = "p90_pos_200"
REF_AUC = 0.8086
CJK = re.compile(r"[\u4e00-\u9fff]")
SENT = re.compile(r"[。！？]+")
QUOTE = re.compile(r"[「『“\"]([^」』”\"]{1,400})[」』”\"]")


def shape(tag: str) -> dict:
    lens, paras_len, cjk_t, dial, nfile = [], [], 0, 0, 0
    head40 = tail8 = npara = 0
    for f in sorted((POOL / tag).glob("*.md")):
        t = f.read_text(encoding="utf-8-sig")
        nfile += 1
        cjk_t += len(CJK.findall(t))
        dial += sum(len(CJK.findall(q)) for q in QUOTE.findall(t))
        for p in t.split("\n"):
            ss = [s for s in SENT.split(p) if CJK.search(s)]
            if not ss:
                continue
            npara += 1
            n = [len(CJK.findall(s)) for s in ss]
            paras_len.append(len(ss))
            lens.extend(n)
            if n[0] >= 40:
                head40 += 1
            if n[-1] <= 8:
                tail8 += 1
    a = np.array(lens, float)
    return dict(nfile=nfile, sents=float(a.mean()), meanlen=float(a.mean()),
                short=100.0 * float((a <= 8).mean()),
                mid=100.0 * float(((a > 8) & (a < 40)).mean()),
                long=100.0 * float((a >= 40).mean()),
                paras=float(np.mean(paras_len)),
                head40=100.0 * head40 / max(npara, 1),
                tail8=100.0 * tail8 / max(npara, 1),
                dial=100.0 * dial / max(cjk_t, 1))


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

    print("=== 1. 位置合规与句长分布 ===")
    print("%-14s %6s %6s %6s %6s %7s %7s %7s"
          % ("批", "均长", "≤8%", "9-39%", "≥40%", "段首40%", "段末8%", "对话%"))
    sr = shape("p64L_200")
    sn = shape(NEW)
    for tag, m in (("lean6", sr), (NEW, sn)):
        print("%-14s %6.1f %6.1f %6.1f %6.1f %7.1f %7.1f %7.1f"
              % (tag, m["meanlen"], m["short"], m["mid"], m["long"],
                 m["head40"], m["tail8"], m["dial"]))
    print("人类：≥40字 23.1% ／ ≤8字 8.6% ／ 对话 8.1%(机器基线)")
    lr, ln = med("p64L_200"), med(NEW)
    p1 = abs(ln - lr) / max(lr, 1) <= 0.30
    p2 = sn["dial"] >= 6.0
    print("P1 长度门 %.0f vs %.0f ⇒ %s ｜ P2 对话 %.1f%% ≥6 ⇒ %s"
          % (ln, lr, "✅" if p1 else "❌", sn["dial"], "✅" if p2 else "❌"))

    print("\n=== 2. 指标 ===")
    Mr = np.vstack([feats_tag(t) for t in REF_TAGS])
    Mn = feats_tag(NEW)
    zr = (Mr.mean(0) - mu) / sd
    zn = (Mn.mean(0) - mu) / sd
    auc_r = float(np.mean([half_auc(H, feats_tag(t), 30, seed=61) for t in REF_TAGS]))
    auc_n = half_auc(H, Mn, 30, seed=61)
    print("参照 AUC=%.4f ｜ 本批 AUC=%.4f ｜ |d|=%.3f" % (auc_r, auc_n, np.linalg.norm(zn)))
    print("Δz：%s" % " ".join("%s%+.2f" % (a, v) for a, v in zip(AX, zn - zr)))

    print("\n=== 3. 判据（`plans/348 §四`）===")
    if not p1 or not p2:
        x = "不可判（前提未过）"
    elif sn["long"] >= 20 and sn["short"] >= 6:
        x = "X1 ✅ 位置规则可执行（可执行性表补完整）"
    elif sn["long"] >= 20:
        x = "X2 ⚠️ 长句补上但短尾被吃"
    else:
        x = "X3 ❌ 连位置规则也不行 ⇒ 句长控制能力整体不可用，句长维度关闭"
    print("形状层：≥40字 %.1f%%（门槛20）／≤8字 %.1f%%（门槛6）⇒ %s"
          % (sn["long"], sn["short"], x))
    d_auc = auc_n - REF_AUC
    if x.startswith(("X1", "X2")):
        if d_auc <= -0.03:
            y = "Y1 ✅ 本线第一个优于 lean6 的配置（需第二批确认）"
        elif d_auc < 0.03:
            y = "Y2 ⚠️ 长尾补上但不改变可分性 ⇒ 句长维度无用，关闭"
        else:
            y = "Y3 ❌ 补长尾有害 ⇒ 句长维度彻底关闭"
    else:
        y = "（AUC 层不判）"
    print("AUC 层：ΔAUC=%+.4f ⇒ %s" % (d_auc, y))
    if x.startswith("X3"):
        print("  参照 Y2/Y3 的 AUC 数字（供记录，不作判据）：ΔAUC=%+.4f" % d_auc)

    OUT.write_text(json.dumps({
        "shape_ref": sr, "shape_new": sn, "len_ref": lr, "len_new": ln,
        "premise_len": p1, "premise_dial": p2,
        "auc_ref": auc_r, "auc_new": float(auc_n), "delta_auc": float(d_auc),
        "l2_new": float(np.linalg.norm(zn)),
        "z_delta": [round(float(v), 3) for v in (zn - zr)],
        "verdict_shape": x, "verdict_auc": y,
    }, ensure_ascii=False, indent=1), encoding="utf-8")
    print("\n已写 %s" % OUT.name)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
