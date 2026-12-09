# -*- coding: utf-8 -*-
"""`plans/930` 附带：**结构混淆审计**（0 calls）。

glm 在 929 上三档 acc 全 1.000 ⇒ 必须先排除「它其实看见了排版/长度破绽」这一混淆：
人类侧来自 `a_human_pub_3a`（切窗口的出版文本），机器侧是管道产物 ⇒ 段落结构可能天然不同。

对每对（同 `qa_judge929` 的 mapping）算结构量，再算**单特征 AUC**（人类>机器 的比例）。
若某单特征 AUC ≥ 0.90 ⇒ acc=1.000 可被排版解释，必须写进结论边界。
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import qa_adaptive as AD          # noqa: E402
from qa_banscrub import scrub     # noqa: E402

AD.CAP[0] = 60
POOL = ROOT / "results" / "pool_n19"
d = json.loads((ROOT / "results" / "qa_judge929.json").read_text(encoding="utf-8"))

FEATS = ["段数", "段长SD", "最长段占比", "首段占比", "汉字数", "标点密度", "对话行占比", "空行占比"]


def feats(t: str):
    paras = [p for p in re.split(r"\n\s*\n|\n", t.strip()) if p.strip()]
    lens = [len(re.sub(r"[^\u4e00-\u9fff]", "", p)) for p in paras]
    n = sum(lens) or 1
    mean = sum(lens) / len(lens)
    sd = (sum((x - mean) ** 2 for x in lens) / len(lens)) ** 0.5
    dial = sum(1 for p in paras if p.strip().startswith(("“", "「", "「"))) / max(len(paras), 1)
    pun = len(re.findall(r"[，。！？；：、]", t)) / n
    blank = t.count("\n\n") / max(len(paras), 1)
    return dict(zip(FEATS, [len(paras), round(sd, 1), round(max(lens) / n, 3),
                            round(lens[0] / n, 3), n, round(pun, 4), round(dial, 3), round(blank, 2)]))


rows = []
hi = 0
humans = sorted((POOL / "a_human_pub_3a").glob("*.md"))
for tier, tag in [("high", "a_m2_p1m2"), ("mid", "a_m2_p2m2"), ("low", "a_mat2_p2")]:
    mach = sorted(p for p in (POOL / tag).glob("m*.md") if "_r2" not in p.name)[:4]
    for i, mf in enumerate(mach, 1):
        ht = humans[hi % len(humans)].read_text(encoding="utf-8-sig").strip()
        hi += 1
        mt = scrub(AD.pipe(mf.read_text(encoding="utf-8-sig").strip()))[0]
        rows.append((tier, i, feats(ht), feats(mt)))

print("=== 三档 × 4 对：结构量（人类 / 机器）===\n")
print("档 对  " + "  ".join("%-10s" % f for f in FEATS))
for tier, i, hf, mf in rows:
    print("%s %d  " % (tier, i) + "  ".join("%-10s" % ("%s/%s" % (hf[f], mf[f])) for f in FEATS))

print("\n=== 单特征可分性（AUC = 人类 > 机器的对数比例，0.5 = 无信息）===\n")
out = {}
for f in FEATS:
    hi_ct = tie = tot = 0
    for tier, _i, hf, mf in rows:
        tot += 1
        if hf[f] > mf[f]:
            hi_ct += 1
        elif hf[f] == mf[f]:
            tie += 1
    auc = (hi_ct + 0.5 * tie) / tot
    out[f] = round(auc, 3)
    print("  %-12s AUC=%.3f（人类更大 %d/%d，平 %d）%s" %
          (f, auc, hi_ct, tot, tie, "  ⚠️ 可单独破案" if max(auc, 1 - auc) >= 0.90 else ""))
best = max(out, key=lambda k: abs(out[k] - 0.5))
print("\n最强单特征：%s AUC=%.3f ⇒ %s" %
      (best, out[best],
       "acc=1.000 **可被该排版特征单独解释**，判官结论只能算排版判别"
       if abs(out[best] - 0.5) >= 0.40 else
       "无单特征达 0.90 ⇒ 排版破绽不足以单独解释 acc=1.000（但不排除多特征组合）"))
(ROOT / "results" / "qa_judge929_confounds.json").write_text(
    json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
