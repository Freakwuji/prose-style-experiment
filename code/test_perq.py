# -*- coding: utf-8 -*-
"""逐题检验：把"七轴连续距离（均|z|）"放到**每一次判读**上测，而不是只在臂级比。

为什么必须做（外部协作方 M6 提出的挑战）：
  我在 PROGRESS §25.4 报了 Spearman ρ = −0.78（9 个臂的 均|z| vs 判者Δ）。
  但那是 9 个点，且主要由 P0 一个极端点撑起来。
  外部协作方用同一手法测"修饰密度"四根轴，逐题命中 49–51%（n=106，p≥0.92）——完全无信号。
  所以必须用同样的逐题法检验我的**连续距离**指标，否则 ρ=−0.78 可能是聚合假象。

检验的三个假设（每题两张文本，各猜一次，与判者实际选择比对）：
  H1  判者选 均|z| 更小的那份（更贴人类分布中位）
  H2  判者选 句长CV 更接近人类中位的那份
  H3  判者选 明喻密度更接近人类中位的那份

用法：python code/test_perq.py
"""
from __future__ import annotations

import json
import re
import statistics as st
import sys
from math import comb
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))

from audit_tier1 import AX, axes, human_windows, pct        # noqa: E402

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass


def binom_two_sided(k: int, n: int) -> float:
    if n == 0:
        return 1.0
    pk = comb(n, k) * 0.5 ** n
    return min(1.0, sum(comb(n, i) * 0.5 ** n for i in range(n + 1)
                       if comb(n, i) * 0.5 ** n <= pk * (1 + 1e-12)))


def main() -> int:
    H = human_windows()
    med = {a: pct([h[a] for h in H], .5) for a in AX}
    sig = {a: (st.pstdev([h[a] for h in H]) or 1e-9) for a in AX}

    cache: dict[Path, dict | None] = {}

    def zrow(p: Path):
        if p not in cache:
            cache[p] = axes(p.read_text(encoding="utf-8", errors="replace"))
        return cache[p]

    # 建立 (batch, arm, scene) → 样本文件
    def sample_path(batch: str, arm: str, scene: str) -> Path | None:
        d = ROOT / "results" / f"samples_{batch}"
        cands = sorted(d.glob(f"{scene}{arm}*.md"))
        return cands[0] if cands else None

    rows = []
    for kp in sorted((ROOT / "results" / "blind_keys").glob("*.json")):
        tag = kp.stem
        key = json.loads(kp.read_text(encoding="utf-8"))
        key.pop("_assign", None)
        bl = ROOT / "evals" / "blind" / tag
        if not bl.exists():
            continue
        ans = {}
        for p in sorted(bl.glob("ans_*.json")):
            try:
                ans[p.stem.replace("ans_", "")] = json.loads(p.read_text(encoding="utf-8"))
            except Exception:
                continue
        if not ans:
            continue
        for qid, info in key.items():
            if not isinstance(info, dict) or "variant" not in info:
                continue
            batch = tag[:2] + tag[2:4].rstrip("m") if False else None  # 占位，下面按 tag 解析
            # 变体臂所在批次：包名形如 r14m2 / r16m3 / r22m7 / r21m6 / r18m5 / r17m4 / r15p0
            m = re.match(r"(r\d+)([a-z]\d)", tag)
            if not m:
                continue
            vbatch, varm = m.group(1), m.group(2)
            scene = info["scene"]
            vp = sample_path(vbatch, varm, scene)
            ep = sample_path("r7", "e", scene)
            if not vp or not ep:
                continue
            zv, ze = zrow(vp), zrow(ep)
            if not zv or not ze:
                continue
            mz = {side: st.mean(abs(z[a] - med[a]) / sig[a] for a in AX)
                  for side, z in (("甲", zv), ("乙", ze))}
            # 变体在哪一侧
            var_side = info["var_label"]
            for jname, a in ans.items():
                pick = a.get(qid)
                if pick not in ("甲", "乙"):
                    continue
                rows.append({"tag": tag, "qid": qid, "judge": jname, "pick": pick,
                             "var_side": var_side, "mz": mz, "zv": zv, "ze": ze})

    print(f"可用判读 {len(rows)} 次（来自 {len({r['tag'] for r in rows})} 个包）\n")

    def report(name: str, chose) -> None:
        hit = sum(1 for r in rows if chose(r))
        n = len(rows)
        print(f"  {name:<34}{hit:>4}/{n:<4} {hit/n:>6.1%}  p={binom_two_sided(hit, n):.3f}")

    print("逐题方向检验（H = 我的假设；命中率 50% 表示无预测力）")
    report("H1 选 均|z| 更小的一份", lambda r: (r["mz"]["甲"] < r["mz"]["乙"]) == (r["pick"] == "甲"))
    report("H2 选 句长CV 更近中位的一份",
           lambda r: (abs(r["zv"]["sent_cv"] - med["sent_cv"]) < abs(r["ze"]["sent_cv"] - med["sent_cv"]))
           == (r["pick"] == "甲"))
    report("H3 选 明喻更近中位的一份",
           lambda r: (abs(r["zv"]["sim_per1k"] - med["sim_per1k"]) < abs(r["ze"]["sim_per1k"] - med["sim_per1k"]))
           == (r["pick"] == "甲"))
    print()

    # 分臂看 H1，避免被 P0 一个包拉起来
    print("H1 分臂：")
    for tag in sorted({r["tag"] for r in rows}):
        sub = [r for r in rows if r["tag"] == tag]
        hit = sum(1 for r in sub if (r["mz"]["甲"] < r["mz"]["乙"]) == (r["pick"] == "甲"))
        print(f"  {tag:<10}{hit:>3}/{len(sub):<3} {hit/len(sub):>6.1%}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
