"""P88 判定（`plans/345`）：先看句长约束是否执行（S1/S2/S3），再看 AUC。"""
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
OUT = ROOT / "results" / "qq_p88.json"
AX = ["O3c", "O3", "S1", "C2", "C", "Bc", "ci"]
REF_TAGS = ["p64L_200", "p72L_200", "lean6_b2_200", "lean6_b3_200"]
NEW = "p88_slen_200"
REF_AUC = 0.8086
CJK = re.compile(r"[\u4e00-\u9fff]")
SENT = re.compile(r"[。！？]+")
QUOTE = re.compile(r"[「『“\"]([^」』”\"]{1,400})[」』”\"]")


def form(tag: str) -> dict:
    sents = cjk_total = dial = 0
    paras = []
    for f in sorted((POOL / tag).glob("*.md")):
        t = f.read_text(encoding="utf-8-sig")
        ss = [s for s in SENT.split(t) if CJK.search(s)]
        sents += len(ss)
        cjk_total += len(CJK.findall(t))
        dial += sum(len(CJK.findall(q)) for q in QUOTE.findall(t))
        paras.append(len([p for p in t.split("\n") if CJK.search(p)]))
    return dict(sents=sents / max(len(sorted((POOL / tag).glob("*.md"))), 1),
                lmean=cjk_total / max(sents, 1),
                dial=100.0 * dial / max(cjk_total, 1),
                paras=float(np.mean(paras)))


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

    print("=== 1. 形式（约束执行）===")
    print("%-14s %7s %7s %7s %7s" % ("批", "平均句长", "句数", "段数", "对话%"))
    fr = form(REF_TAGS[0])
    fn = form(NEW)
    for tag, m in (("lean6(p64L)", fr), (NEW, fn)):
        print("%-14s %7.1f %7.1f %7.1f %7.1f"
              % (tag, m["lmean"], m["sents"], m["paras"], m["dial"]))
    print("人类参照：平均句长 30.7 ／ 句数 24.9 ／ 段数 12.3 ／ 对话 8.1%(机器)")
    lr, ln = med("p64L_200"), med(NEW)
    p1 = abs(ln - lr) / max(lr, 1) <= 0.30
    print("P1 长度门：%.0f vs %.0f ⇒ %s" % (ln, lr, "✅" if p1 else "❌"))
    p2 = 8 <= fn["paras"] <= 12 and 4 <= fn["dial"] <= 12
    print("P2 未破坏其他形式 ⇒ %s" % ("✅" if p2 else "❌"))

    print("\n=== 2. 指标 ===")
    Mr = np.vstack([feats_tag(t) for t in REF_TAGS])
    Mn = feats_tag(NEW)
    zr = (Mr.mean(0) - mu) / sd
    zn = (Mn.mean(0) - mu) / sd
    auc_r = float(np.mean([half_auc(H, feats_tag(t), 30, seed=53) for t in REF_TAGS]))
    auc_n = half_auc(H, Mn, 30, seed=53)
    print("参照 lean6 四批 AUC 均值 = %.4f ｜ 本批 AUC = %.4f" % (auc_r, auc_n))
    print("本批 |d|=%.3f  z: %s" % (np.linalg.norm(zn),
                                    " ".join("%s%+.2f" % (a, v) for a, v in zip(AX, zn))))
    print("相对参照 z 变化：%s" % " ".join("%s%+.2f" % (a, v) for a, v in zip(AX, zn - zr)))

    print("\n=== 3. 判据（`plans/345 §三`）===")
    L = fn["lmean"]
    if not p1:
        v1 = "不可判（长度门未过）"
    elif L >= 26:
        v1 = "S1 ✅ 局部约束可执行 ⇒ P85 机制假说成立（局部能、全局不能）"
    elif L >= 23:
        v1 = "S2 ⚠️ 部分执行"
    else:
        v1 = "S3 ❌ 局部约束也不能执行"
    print("S 判据（平均句长 %.1f 字，机器参照 21.0，人类 30.7）：%s" % (L, v1))
    d_auc = auc_n - REF_AUC
    if d_auc <= -0.03:
        v2 = "ΔAUC %+.4f ≤ −0.03 ⇒ 附加发现：句长可能是有效杠杆（需下一轮预注册确认）" % d_auc
    elif d_auc < 0.03:
        v2 = "ΔAUC %+.4f ⇒ 句长不影响可分性（记录）" % d_auc
    else:
        v2 = "ΔAUC %+.4f ≥ +0.03 ⇒ 变长有害" % d_auc
    print("AUC 层：%s" % v2)

    OUT.write_text(json.dumps({
        "form_ref": fr, "form_new": fn, "len_ref": lr, "len_new": ln,
        "len_gate": p1, "form_ok": p2,
        "auc_ref": auc_r, "auc_new": float(auc_n), "delta_auc": float(d_auc),
        "l2_new": float(np.linalg.norm(zn)),
        "z_new": [round(float(v), 3) for v in zn],
        "z_delta": [round(float(v), 3) for v in (zn - zr)],
        "verdict_form": v1, "verdict_auc": v2,
    }, ensure_ascii=False, indent=1), encoding="utf-8")
    print("\n已写 %s" % OUT.name)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
