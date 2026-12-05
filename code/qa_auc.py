# -*- coding: utf-8 -*-
"""B2：指标的人机判别力 AUC（只读，零调用）。

问题：我们一直在用的这些轴（`O3c`/`S1`/`C`/`ci`/`C2`/`Bc`/`C3`/`len`），
**到底能不能区分人类文本与模型生成文本**？还是只在对配方变化作反应？

做法：
  · 人类：`results/anchors/anchors.md` 按 `---` 切段的刘慈欣原文（n=8）
  · 生成：指定臂的全部文档（默认 `a_p20_s1_base`）
  · AUC = P(x_人 > x_生成) + 0.5·P(相等)（Mann–Whitney 统计量 / n1n2）
  · bootstrap 置信区间（固定 SEED，分别重采人/生成两侧）
  · **长度匹配版**：只保留人类 len ∈ [min,max] 与生成 len ∈ 人类 len 区间的文档，
    用来看"长度对上之后还有哪些轴能分"

**功效声明**：n_人=8 ⇒ AUC 的零假设 SE ≈ √((n1+n2+1)/(12·n1·n2)) ≈ 0.106，
即 **CI 半宽约 ±0.21**。所以本表只能识别 **AUC ≳ 0.75** 的强判别力，弱判别力一律"未能证明"。

用法：
  python -X utf8 code/qa_auc.py
  python -X utf8 code/qa_auc.py --tag a_p33b_s4_nodense --json qa_auc
"""
from __future__ import annotations

import argparse
import json
import pathlib
import random
import re
import statistics as st
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import band_twoside as BS  # noqa: E402

SEED = 20261205
AXES = ["len", "O3c", "S1", "C2", "C", "Bc", "ci", "C3"]


def load_human() -> list[str]:
    p = ROOT / "results" / "anchors" / "anchors.md"
    raw = p.read_text(encoding="utf-8-sig")
    chunks = []
    for part in raw.split("---"):
        lines = [ln for ln in part.splitlines() if ln.strip() and not ln.strip().startswith(("<!--", "#"))]
        text = "\n".join(lines).strip()
        if len(text) > 200:
            chunks.append(text)
    return chunks


def load_arm(tag: str) -> list[str]:
    d = ROOT / "results" / "pool_n19" / tag
    out = []
    for f in sorted(d.glob("s*c*.md")):
        if ".skel" in f.name or ".meta" in f.name:
            continue
        out.append(f.read_text(encoding="utf-8-sig"))
    return out


def auc(xs: list[float], ys: list[float]) -> float:
    """P(x>y) + 0.5 P(x==y)。"""
    n1, n2 = len(xs), len(ys)
    tot = 0.0
    for x in xs:
        for y in ys:
            tot += 1.0 if x > y else (0.5 if x == y else 0.0)
    return tot / (n1 * n2)


def boot_ci(xs, ys, reps=2000):
    rng = random.Random(SEED)
    vals = []
    for _ in range(reps):
        a = [rng.choice(xs) for _ in xs]
        b = [rng.choice(ys) for _ in ys]
        vals.append(auc(a, b))
    vals.sort()
    return vals[int(0.025 * len(vals))], vals[int(0.975 * len(vals))]


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--tag", default="a_p20_s1_base")
    ap.add_argument("--human-json", default="results/qa_human_strict.json",
                    help="真人类语料逐份读数（默认 qa_human_strict.json，n=399，只含 len/C3/O3c）")
    ap.add_argument("--json", default="")
    a = ap.parse_args()

    hp = ROOT / a.human_json
    axes = AXES
    if hp.exists():
        hj = json.loads(hp.read_text(encoding="utf-8"))
        hf = [{k: float(r[k]) for k in ("len", "C3", "O3c")} for r in hj["rows"]]
        axes = ["len", "O3c", "C3"]          # 该文件只有这三轴
        src = "人类 %s（n=%d，varlen=%s）" % (hp.name, len(hf), hj.get("varlen"))
    else:
        hf = [BS.feat(t) for t in load_human()]
        src = "anchors.md 短摘录"
        print("!! 注意：--human-json 不存在，回退到 anchors.md —— 那是**生成参考摘录**，"
              "其 O3c 中位 98.75 与项目锚值 H 的 55.9 不符，**不可当评测语料**。")

    gf = [BS.feat(t) for t in load_arm(a.tag)]
    print("%s ／ 生成 n=%d（%s）" % (src, len(gf), a.tag))
    hmin = min(f["len"] for f in hf)
    hmax = max(f["len"] for f in hf)
    gm = [f for f in gf if hmin <= f["len"] <= hmax]
    print("人类 len %d–%d；长度匹配子集：生成 n=%d\n" % (hmin, hmax, len(gm)))

    rows = []
    print("%-5s %8s %20s   %8s %20s" % ("轴", "AUC全", "CI全", "AUC匹配", "CI匹配"))
    for k in axes:
        xs = [f[k] for f in hf]
        ys = [f[k] for f in gf]
        a1 = auc(xs, ys)
        lo1, hi1 = boot_ci(xs, ys, reps=600)
        if len(gm) >= 10:
            ys2 = [f[k] for f in gm]
            a2 = auc(xs, ys2)
            lo2, hi2 = boot_ci(xs, ys2, reps=600)
        else:
            a2, lo2, hi2 = float("nan"), float("nan"), float("nan")
        rows.append(dict(axis=k, auc_all=a1, ci_all=[lo1, hi1],
                         auc_matched=a2, ci_matched=[lo2, hi2],
                         n_gen_matched=len(gm)))
        print("%-5s %8.3f [%5.2f,%5.2f]   %8.3f [%5.2f,%5.2f]"
              % (k, a1, lo1, hi1, a2, lo2, hi2))
    print("\n注：AUC=0.5 表示该轴分不出人机；CI 含 0.5 即「未能证明有判别力」。")
    if a.json:
        o = ROOT / "results" / (a.json.replace(".json", "") + ".json")
        o.write_text(json.dumps(dict(tag=a.tag, human=a.human_json, n_human=len(hf),
                                     n_gen=len(gf), len_range=[hmin, hmax], rows=rows),
                                ensure_ascii=False, indent=2), encoding="utf-8")
        print("落盘：%s" % o)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
