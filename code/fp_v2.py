# -*- coding: utf-8 -*-
"""A1 + B3：在 42/42 新语料上重算指纹，并给出 bootstrap CI、马氏距离与随机森林可分性。

对照：n=12 旧样本的点估计（results/style_fingerprint.json）与本轮 42/42。
长度匹配：人写 1300–1401 汉字，机器 803–1944，故同时报告
  all（全部 42）与 lm（长度匹配子集：机器限 1200–1500 汉字）。

用法：python -X utf8 code/fp_v2.py [--json]
"""
from __future__ import annotations

import json
import random
import statistics as st
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

from style_fingerprint import feats   # noqa: E402
from subject_stats import stats       # noqa: E402

R = ROOT / "results"
KEYS = ("sent_mean", "punct_dens", "para_len", "four_gram", "mattr")
SUB = ("subj_rep", "pron_share")
N_BOOT = 2000
SEED = 20261204


def auc(pos, neg):
    c = 0.0
    for a in pos:
        for b in neg:
            c += 1.0 if a > b else (0.5 if a == b else 0.0)
    return c / (len(pos) * len(neg))


def boot_ci(h, b, rng):
    boots = []
    for _ in range(N_BOOT):
        hh = [h[rng.randrange(len(h))] for _ in h]
        bb = [b[rng.randrange(len(b))] for _ in b]
        boots.append(auc(bb, hh))
    boots.sort()
    return boots[int(0.025 * N_BOOT)], boots[int(0.975 * N_BOOT) - 1]


def mahal(h_rows, b_rows, keys):
    """人类组质心与协方差（对角近似，避免奇异），算平均马氏距离。"""
    mu = [st.mean(r[k] for r in h_rows) for k in keys]
    sd = [(st.pstdev([r[k] for r in h_rows]) or 1e-9) for k in keys]

    def d(r):
        return sum(((r[k] - m) / s) ** 2 for k, m, s in zip(keys, mu, sd)) ** 0.5
    return st.mean([d(r) for r in h_rows]), st.mean([d(r) for r in b_rows])


def main() -> int:
    ap = __import__("argparse").ArgumentParser()
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    rng = random.Random(SEED)
    corp = json.loads((R / "corpus_v2.json").read_text(encoding="utf-8"))
    hum = corp["human"]
    mac = corp["machine"]
    lm = [m for m in mac if 1200 <= m["n_cjk"] <= 1500]
    old = json.loads((R / "style_fingerprint.json").read_text(encoding="utf-8"))["summary"]
    oldsub = json.loads((R / "subject_stats.json").read_text(encoding="utf-8"))["summary"]
    for k, v in oldsub.items():
        old.setdefault(k, v)

    out = {"n": {"human": len(hum), "machine": len(mac), "machine_lm": len(lm)},
           "old_n12": {}, "new": {}, "lm": {}}
    for k in KEYS:
        out["old_n12"][k] = old[k]

    def run(tag, macs):
        hf = [feats(x["text"]) for x in hum]
        bf = [feats(x["text"]) for x in macs]
        hs = [stats(x["text"]) for x in hum]
        bs = [stats(x["text"]) for x in macs]
        rows = {}
        print("\n[%s] 人 %d / 机 %d" % (tag, len(hf), len(bf)))
        print("   %-12s %8s %8s %7s  %-16s %8s" % ("指标", "人类", "机器", "AUC", "95% CI", "旧n12"))
        for k in KEYS + SUB:
            src_h, src_b = (hf, bf) if k in KEYS else (hs, bs)
            h = [x[k] for x in src_h]
            b = [x[k] for x in src_b]
            p = auc(b, h)
            lo, hi = boot_ci(h, b, rng)
            print("   %-12s %8.3f %8.3f %7.3f  [%.3f, %.3f]   %7.3f"
                  % (k, st.mean(h), st.mean(b), p, lo, hi, old[k]["auc"]))
            rows[k] = {"human": round(st.mean(h), 4), "machine": round(st.mean(b), 4),
                       "auc": round(p, 3), "lo": round(lo, 3), "hi": round(hi, 3),
                       "auc_n12": old[k]["auc"]}
        keys4 = ("sent_mean", "punct_dens", "para_len", "four_gram")
        mh, mb = mahal(hf, bf, keys4)
        print("   马氏距离（对角近似，4 维）：人类自距 %.2f｜机器 %.2f" % (mh, mb))
        rows["_mahal"] = {"human": round(mh, 2), "machine": round(mb, 2)}
        # 随机森林可分性：留一交叉验证的 AUC（弱模型即可，树数 200）
        try:
            from sklearn.ensemble import RandomForestClassifier
            X = [[x[k] for k in keys4] for x in hf] + [[x[k] for k in keys4] for x in bf]
            y = [1] * len(hf) + [0] * len(bf)
            correct = 0
            for i in range(len(X)):
                tr = [j for j in range(len(X)) if j != i]
                clf = RandomForestClassifier(n_estimators=200, random_state=SEED)
                clf.fit([X[j] for j in tr], [y[j] for j in tr])
                correct += int(clf.predict([X[i]])[0] == y[i])
            acc = correct / len(X)
            print("   随机森林留一准确率：%.3f（0.5=不可分）" % acc)
            rows["_rf_loocv_acc"] = round(acc, 3)
        except Exception as e:
            print("   随机森林跳过：%s" % e)
        return rows

    out["new"] = run("A1 新语料 42/42（全部）", mac)
    if len(lm) >= 20:
        out["lm"] = run("A1 长度匹配子集", lm)
    else:
        print("\n[长度匹配] 子集仅 %d 篇，样本不足，跳过" % len(lm))

    print("\n== 结论")
    for k in ("sent_mean", "punct_dens", "para_len", "four_gram"):
        o, n, lo, hi = old[k]["auc"], out["new"][k]["auc"], out["new"][k]["lo"], out["new"][k]["hi"]
        verdict = "方向一致" if (o - 0.5) * (n - 0.5) > 0 else "**方向翻转**"
        print("   %-11s n12 %.3f → n42 %.3f [%.3f, %.3f]  %s" % (k, o, n, lo, hi, verdict))
    if a.json:
        (R / "fp_v2.json").write_text(json.dumps(out, ensure_ascii=False, indent=1),
                                      encoding="utf-8", newline="")
        print("\n→ results/fp_v2.json")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
