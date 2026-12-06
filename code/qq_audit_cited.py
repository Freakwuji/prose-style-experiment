"""**引用面可重算审计**：把 `plans/267` 里被反复引用的关键数字，从缓存工件重算一遍并判过/不过。

动机：本线有 60+ 节结论，全靠"我记得那个数是 X"。
任何一条被引用时，都应当能一条命令验证它还是 X。

用法：
    python -X utf8 code/qq_audit_cited.py
退出码 0 = 全部通过；1 = 有数字对不上。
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
AX = ["O3c", "O3", "S1", "C2", "C", "Bc", "ci"]
CJK = re.compile(r"[\u4e00-\u9fff]")
SENT = re.compile(r"[。！？]+")

ROWS: list[tuple[str, float, float, str]] = []


def chk(name: str, got: float, exp: float, tol: float, where: str) -> None:
    ok = abs(got - exp) <= tol
    ROWS.append((name, got, exp, ("✅" if ok else "❌ ") + where))


def human_matrix() -> np.ndarray:
    d = json.loads(HUMAN.read_text(encoding="utf-8"))
    byw: dict[str, list] = defaultdict(list)
    for r in d["human"]:
        byw[r["w"]].append(r["x"])
    return np.vstack([np.array(v, float) for v in byw.values()])


def shape(tag: str) -> dict:
    lens, head40, tail8, npara = [], 0, 0, 0
    for f in sorted((POOL / tag).glob("*.md")):
        t = f.read_text(encoding="utf-8-sig")
        for p in t.split("\n"):
            ss = [s for s in SENT.split(p) if CJK.search(s)]
            if not ss:
                continue
            npara += 1
            n = [len(CJK.findall(s)) for s in ss]
            lens.extend(n)
            head40 += int(n[0] >= 40)
            tail8 += int(n[-1] <= 8)
    a = np.array(lens, float)
    return dict(long=100.0 * float((a >= 40).mean()), short=100.0 * float((a <= 8).mean()),
                head40=100.0 * head40 / max(npara, 1), tail8=100.0 * tail8 / max(npara, 1))


def main() -> int:
    H = human_matrix()
    byw: dict[str, list] = defaultdict(list)
    d = json.loads(HUMAN.read_text(encoding="utf-8"))
    for r in d["human"]:
        byw[r["w"].split("/")[0]].append(r["x"])

    # 1. 人类七轴均值（plans/267 §零 口径）
    exp_mu = [46.82, 744.80, 35.94, 172.56, 2.06, 3.72, 78.04]
    mu = H.mean(0)
    for i, a in enumerate(AX):
        chk("人类均值 %s" % a, float(mu[i]), exp_mu[i], 0.06, "§零")

    # 2. 人类作者两两 AUC（§六十三）
    from itertools import combinations
    exp_pair = {"何夕/王晋康": 0.7939, "何夕/韩松": 0.8314, "王晋康/韩松": 0.8426}
    for a, b in combinations(byw, 2):
        v = half_auc(np.array(byw[a], float), np.array(byw[b], float), 30, seed=71)
        chk("作者对 %s/%s" % (a, b), float(v), exp_pair["%s/%s" % (a, b)], 0.003, "§六十三")

    # 3. lean6 四批 AUC（§六十六）
    exp_b = {"p64L_200": 0.8161, "p72L_200": 0.8210,
             "lean6_b2_200": 0.7883, "lean6_b3_200": 0.8096}
    per = []
    for t, e in exp_b.items():
        v = float(half_auc(H, feats_tag(t), 240, seed=777))
        per.append(v)
        chk("AUC %s" % t, v, e, 0.003, "§六十六")

    # 4. 估计器噪声（§六十六）
    M3 = feats_tag("lean6_b3_200")
    est = [half_auc(H, M3, 30, seed=1000 + s) for s in range(12)]
    chk("估计器 SD（12 seed）", float(np.std(est, ddof=1)), 0.0015, 0.0008, "§六十六")
    chk("批间 SD（4 批）", float(np.std(per, ddof=1)), 0.0144, 0.002, "§六十六")

    # 5. 机器侧 O3c 留一轴（§六十五）
    REF = ["p64L_200", "p72L_200", "lean6_b2_200", "lean6_b3_200"]
    M = np.vstack([feats_tag(t) for t in REF])
    full = float(half_auc(H, M, 30, seed=91))
    drop0 = float(half_auc(H[:, 1:], M[:, 1:], 30, seed=91))
    chk("机器联合 AUC", full, 0.8135, 0.004, "§六十五")
    chk("去掉 O3c 后", drop0, 0.7458, 0.006, "§六十五")

    # 6. 句长分布（§六十二）
    s90, s89, s88 = shape("p90_pos_200"), shape("p89_tail_200"), shape("p88_slen_200")
    chk("p90 ≥40字%", s90["long"], 15.3, 0.4, "§六十二")
    chk("p90 段首≥40%", s90["head40"], 27.0, 0.6, "§六十二")
    chk("p90 段末≤8%", s90["tail8"], 18.2, 0.6, "§六十二")
    chk("p89 ≥40字%", s89["long"], 6.2, 0.4, "§六十二")
    chk("p88 ≤8字%", s88["short"], 3.4, 0.4, "§六十二")

    # 7. O3c 跨配置先验（§六十五）
    chk("p91_sc3 O3c", float(feats_tag("p91_sc3_200")[:, 0].mean()), 49.04, 0.08, "§六十五")
    chk("p88_slen O3c", float(feats_tag("p88_slen_200")[:, 0].mean()), 48.50, 0.08, "§六十五")

    # 8. 场景对照（§六十四）
    chk("场景3 AUC", float(half_auc(H, feats_tag("p91_sc3_200"), 240, seed=777)),
        0.8096, 0.004, "§六十四")

    # 9. 编码完整性（`plans/364`）：评测/呈现面不得含乱码
    for pack, nm in ((ROOT / "results" / "qq_blind_pack2.json", "盲评包24条"),
                     (ROOT / "results" / "qq_blind_pilot_pack.json", "试点包8条")):
        if not pack.exists():
            continue
        pj = json.loads(pack.read_text(encoding="utf-8"))
        pitems = pj["items"] if isinstance(pj, dict) else pj
        nbad = sum(1 for i in pitems if i["text"].count("\ufffd") > 0)
        chk("%s 乱码条数" % nm, float(nbad), 0.0, 0.0, "§七十")

    w1 = max(len(n) for n, _, _, _ in ROWS)
    print("=== 引用面可重算审计（%d 项）===" % len(ROWS))
    for name, got, exp, flag in ROWS:
        print("%-*s  重算 %8.4f  台账 %8.4f  %s" % (w1, name, got, exp, flag))
    bad = [r for r in ROWS if r[3].startswith("❌")]
    print("\n%d/%d 通过" % (len(ROWS) - len(bad), len(ROWS)))
    if bad:
        print("对不上的：%s" % "、".join(r[0] for r in bad))
    return 0 if not bad else 1


if __name__ == "__main__":
    raise SystemExit(main())
