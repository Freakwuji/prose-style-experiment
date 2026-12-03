# -*- coding: utf-8 -*-
"""辅助侧 R194：绝对分的漂移是「请求级噪声」还是「运行级偏移」？

已知三个数据点（同一提示词、同一抽取逻辑）：
  真人-s1：R166 9.00 → 本轮自检 9.00（零漂移）
  真人-s3：R166 5.67 → 本轮自检 6.33（+0.66）
  R101-s2：R166 6.67 → 本轮自检 7.00（+0.33）

本轮在**同一次运行内交替**重复（s1、s3 各 6 次，逐次穿插），使时间因素在两者间被中和，测：
  (a) 运行内极差（max-min）与标准差 —— 这是请求级噪声；
  (b) 运行内均值 vs 两个历史值 —— 判断 s3 的 6.33 是新稳定态还是随机偏离。

判读：
  若 s3 运行内 sd ≤0.4 且均值 ≈6.33 ⇒ **运行级/状态级偏移**（绝对分在同一次运行内可信，跨运行不可比）；
  若 s3 运行内极差就有 1.0+ ⇒ 请求级噪声大，绝对分本身只值 ±0.7，缺口估计需更多重复。
"""
from __future__ import annotations

import statistics as st
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
import program_r53 as P  # noqa: E402
import aux_accept as A  # noqa: E402

P.STORE = ROOT / "results" / "aux_r194.json"
HIST = {"真人-s1": (9.00, 9.00), "真人-s3": (5.67, 6.33), "R101-s2": (6.67, 7.00)}
FILES = {
    "真人-s1": ROOT / "evals/blind/r6/src/s1.txt",
    "真人-s3": ROOT / "evals/blind/r6/src/s3.txt",
    "R101-s2": ROOT / "results/samples_r97/s2n12.md",
}
REPS = 6


def main() -> None:
    doc = P.load()
    body = {k: p.read_text(encoding="utf-8") for k, p in FILES.items()}
    vals = {k: [] for k in FILES}

    # 交替：s1 与 s3 逐次穿插，中和时间因素；R101-s2 追加 3 次
    for i in range(REPS):
        for k in ("真人-s1", "真人-s3"):
            v = A.abs_score(doc, k, body[k], 1) if False else None
            key = f"{k}|alt|{i}"
            if P.get(doc, "ALT", key) is None:
                raw = P.ask(f"{A.Q_ABS}\n\n{body[k]}", cap=600, effort="none")
                P.put(doc, "ALT", key, {"raw": raw, "v": A.parse_int(raw)})
            got = P.get(doc, "ALT", key).get("v")
            if isinstance(got, int):
                vals[k].append(got)
    for i in range(3):
        k = "R101-s2"
        key = f"{k}|alt|{i}"
        if P.get(doc, "ALT", key) is None:
            raw = P.ask(f"{A.Q_ABS}\n\n{body[k]}", cap=600, effort="none")
            P.put(doc, "ALT", key, {"raw": raw, "v": A.parse_int(raw)})
        got = P.get(doc, "ALT", key).get("v")
        if isinstance(got, int):
            vals[k].append(got)

    print(f"{'文本':8s} {'n':>2s}  逐次取值             均值    sd    极差   R166  自检")
    for k, vs in vals.items():
        if not vs:
            continue
        m, sd = st.mean(vs), (st.pstdev(vs) if len(vs) > 1 else 0.0)
        print(f"{k:8s} {len(vs):2d}  {str(vs):20s} {m:5.2f}  {sd:4.2f}  {max(vs) - min(vs):4.1f}   "
              f"{HIST[k][0]:5.2f} {HIST[k][1]:5.2f}")

    s1, s3 = vals.get("真人-s1", []), vals.get("真人-s3", [])
    if s1 and s3:
        print(f"\n运行内 s1 均值 {st.mean(s1):.2f}（史 9.00/9.00）、s3 均值 {st.mean(s3):.2f}（史 5.67/6.33）")
        print(f"运行内配对缺口均值 = {st.mean(s1) - st.mean(s3):.2f}（史 3.33 / 2.67）")
        sd3 = st.pstdev(s3) if len(s3) > 1 else 0.0
        print("\n判读：")
        if sd3 <= 0.4 and abs(st.mean(s3) - 6.33) <= 0.5:
            print("  s3 运行内稳定且贴合上一轮 6.33 ⇒ **运行级/状态级偏移**：同一次运行内可信，跨运行不可比。")
        elif max(s3) - min(s3) >= 1.0:
            print("  s3 运行内极差 ≥1.0 ⇒ **请求级噪声大**：绝对分本身只值 ±0.7，缺口估计需更多重复。")
        else:
            print("  介于两者之间，见上表逐值。")


if __name__ == "__main__":
    main()
