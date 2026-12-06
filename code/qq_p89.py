"""P89 判定（`plans/347`）：先看分布形状（T1/T2/T3），再判 AUC（U1/U2/U3）。"""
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
OUT = ROOT / "results" / "qq_p89.json"
AX = ["O3c", "O3", "S1", "C2", "C", "Bc", "ci"]
REF_TAGS = ["p64L_200", "p72L_200", "lean6_b2_200", "lean6_b3_200"]
NEW = "p89_tail_200"
REF_AUC = 0.8061
CJK = re.compile(r"[\u4e00-\u9fff]")
SENT = re.compile(r"[。！？]+")
QUOTE = re.compile(r"[「『“\"]([^」』”\"]{1,400})[」』”\"]")


def shape(tag: str) -> dict:
    lens, paras, cjk_t, dial = [], [], 0, 0
    nfile = 0
    for f in sorted((POOL / tag).glob("*.md")):
        t = f.read_text(encoding="utf-8-sig")
        nfile += 1
        cjk_t += len(CJK.findall(t))
        dial += sum(len(CJK.findall(q)) for q in QUOTE.findall(t))
        paras.append(len([p for p in t.split("\n") if CJK.search(p)]))
        for s in SENT.split(t):
            n = len(CJK.findall(s))
            if n >= 2:
                lens.append(n)
    a = np.array(lens, float)
    return dict(nfile=nfile, sents=a.mean(), lmean=float(a.mean() * 0 + a.mean() and a.mean()),
                short=100.0 * float((a <= 8).mean()),
                long=100.0 * float((a >= 40).mean()),
                mid=100.0 * float(((a > 8) & (a < 40)).mean()),
                meanlen=float(a.mean()), paras=float(np.mean(paras)),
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

    print("=== 1. 句长分布形状 ===")
    print("%-14s %7s %7s %7s %7s %7s %7s" %
          ("批", "均值", "句数", "≤8字%", "9-39%", "≥40字%", "对话%"))
    sr = shape("p64L_200")
    sn = shape(NEW)
    for tag, m in (("lean6(p64L)", sr), (NEW, sn)):
        print("%-14s %7.1f %7.1f %7.1f %7.1f %7.1f %7.1f"
              % (tag, m["meanlen"], m["sents"], m["short"], m["mid"], m["long"], m["dial"]))
    print("人类：均值 29.7 ／ ≤8字 8.6%% ／ ≥40字 23.1%% ／ 对话 8.1%%(机器基线)")
    lr, ln = med("p64L_200"), med(NEW)
    p1 = abs(ln - lr) / max(lr, 1) <= 0.30
    p2 = sn["dial"] >= 6.0
    print("P1 长度门：%.0f vs %.0f ⇒ %s" % (ln, lr, "✅" if p1 else "❌"))
    print("P2 对话 ≥6%%：%.1f%% ⇒ %s" % (sn["dial"], "✅" if p2 else "❌"))

    print("\n=== 2. 指标 ===")
    Mr = np.vstack([feats_tag(t) for t in REF_TAGS])
    Mn = feats_tag(NEW)
    zr = (Mr.mean(0) - mu) / sd
    zn = (Mn.mean(0) - mu) / sd
    auc_r = float(np.mean([half_auc(H, feats_tag(t), 30, seed=59) for t in REF_TAGS]))
    auc_n = half_auc(H, Mn, 30, seed=59)
    print("参照 AUC=%.4f ｜ 本批 AUC=%.4f ｜ |d|=%.3f" % (auc_r, auc_n, np.linalg.norm(zn)))
    print("z：%s" % " ".join("%s%+.2f" % (a, v) for a, v in zip(AX, zn)))
    print("Δz：%s" % " ".join("%s%+.2f" % (a, v) for a, v in zip(AX, zn - zr)))

    print("\n=== 3. 判据（`plans/347 §三`）===")
    if not p1 or not p2:
        tver = "不可判（前提未过）"
    elif sn["long"] >= 18 and sn["short"] >= 7:
        tver = "T1 ✅ 形状补上"
    elif sn["long"] >= 18:
        tver = "T2 ⚠️ 又吃掉短句（与 P88 同错）"
    else:
        tver = "T3 ❌ 分布形状类指令也执行不了"
    print("形状层：≥40字 %.1f%%（门槛18）／≤8字 %.1f%%（门槛7）⇒ %s"
          % (sn["long"], sn["short"], tver))
    d_auc = auc_n - REF_AUC
    if tver.startswith("T1"):
        if d_auc <= -0.03:
            uver = "U1 ✅ 本线第一个优于 lean6 的配置（需第二批确认）"
        elif d_auc < 0.03:
            uver = "U2 ⚠️ 形状补上但不改变可分性 ⇒ 句长维度无用"
        else:
            uver = "U3 ❌ 形状补上仍变差 ⇒ 句长维度彻底关闭"
    else:
        uver = "（AUC 层不判）"
    print("AUC 层：ΔAUC=%+.4f ⇒ %s" % (d_auc, uver))

    OUT.write_text(json.dumps({
        "shape_ref": sr, "shape_new": sn, "len_ref": lr, "len_new": ln,
        "premise_len": p1, "premise_dial": p2,
        "auc_ref": auc_r, "auc_new": float(auc_n), "delta_auc": float(d_auc),
        "l2_new": float(np.linalg.norm(zn)),
        "z_new": [round(float(v), 3) for v in zn],
        "z_delta": [round(float(v), 3) for v in (zn - zr)],
        "verdict_shape": tver, "verdict_auc": uver,
    }, ensure_ascii=False, indent=1), encoding="utf-8")
    print("\n已写 %s" % OUT.name)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
