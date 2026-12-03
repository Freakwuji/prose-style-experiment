# -*- coding: utf-8 -*-
"""辅助侧 R193：规程自检——六个已知缺口水平是否漂移？

§36 建立了「L 帧分辨率约 2 分」的六水平单调分界：
  4.00 / 3.67 / 3.33 / 2.00 有信号；1.67 / 0.67 零翻。
本轮**全部重测**（新会话、新调用），检查：
  (a) 绝对分是否仍复现 R166 数值（漂移 ⇒ 阈值也漂移）；
  (b) 按新测缺口走规程，判定是否与历史一致。

为省调用：每篇文本只打一次绝对分（6 篇 ×3 = 18 次），再按新缺口决定哪些水平要配对（4 个 ×6 = 24 次）。

【预注册】
  期望：L1–L4 有信号（@A>0 且 @B>0，合计 ≥5/6）；L5–L6 零翻默认（@B==0）。
  判据：六水平全符合 ⇒ 规程稳定、无漂移；任一不符 ⇒ 报漂移并定位。
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
import program_r53 as P  # noqa: E402
import aux_accept as A  # noqa: E402

P.STORE = ROOT / "results" / "aux_selfcheck.json"
L = P.FRAMES["L"]
TEXTS = {
    "真人-s1": ROOT / "evals/blind/r6/src/s1.txt",
    "真人-s2": ROOT / "evals/blind/r6/src/s2.txt",
    "真人-s3": ROOT / "evals/blind/r6/src/s3.txt",
    "真人-s4": ROOT / "evals/blind/r6/src/s4.txt",
    "R101-s1": ROOT / "results/samples_r97/s1n12.md",
    "R101-s2": ROOT / "results/samples_r97/s2n12.md",
}
HIST = {"真人-s1": 9.00, "真人-s2": 4.67, "真人-s3": 5.67, "真人-s4": 5.00, "R101-s1": 5.33, "R101-s2": 6.67}
LEVELS = [
    ("L1", "真人-s1", "真人-s4", 4.00, "signal"),
    ("L2", "真人-s1", "R101-s1", 3.67, "signal"),
    ("L3", "真人-s1", "真人-s3", 3.33, "signal"),
    ("L4", "R101-s2", "真人-s2", 2.00, "signal"),
    ("L5", "R101-s2", "真人-s4", 1.67, "null"),
    ("L6", "真人-s3", "真人-s4", 0.67, "null"),
]
GAP_MIN = 2.0


def main() -> None:
    print("【预注册】L1–L4 有信号（≥5/6 且两侧>0）；L5–L6 零翻默认（@B==0）\n")
    doc = P.load()
    body = {}
    print("=== ① 绝对分重测（各 3 次）===")
    for k, p in TEXTS.items():
        body[k] = p.read_text(encoding="utf-8")
        s = A.abs_score(doc, k, body[k], 3)
        h = HIST[k]
        d = "—" if s is None else f"{s - h:+.2f}"
        print(f"  {k:8s} 新 {s:5.2f}  史 {h:5.2f}  差 {d}")

    print("\n=== ② 按新缺口走规程 ===")
    fresh = {k: A.abs_score(doc, k, body[k], 3) for k in TEXTS}
    res = []
    for lid, a, b, hist_gap, expect in LEVELS:
        gap = abs(fresh[a] - fresh[b])
        if gap < GAP_MIN:
            res.append((lid, a, b, hist_gap, gap, expect, "止损（不配对）", None, expect == "null"))
            print(f"  {lid} {a} vs {b}: 史缺口 {hist_gap:.2f} → 新缺口 {gap:.2f} ⇒ 止损")
            continue
        pairs = [(f"{lid}|r{rep}", body[a], body[b]) for rep in range(3)]
        P.run(doc, "SC", pairs, {"L": L}, "deepseek-flash", "左臂=预期高质量")
        rows = {k: v for k, v in doc["data"].get("SC", {}).items() if isinstance(v, dict) and k.startswith(f"{lid}|")}
        x = [v for v in rows.values() if v.get("left_is_A") and v.get("pick") in ("A", "B")]
        y = [v for v in rows.values() if not v.get("left_is_A") and v.get("pick") in ("A", "B")]
        wa, wb = sum(1 for v in x if v["pick"] == "A"), sum(1 for v in y if v["pick"] == "B")
        got = "signal" if (wa > 0 and wb > 0) else "null"
        ok = got == expect
        res.append((lid, a, b, hist_gap, gap, expect, f"@A {wa}/{len(x)} @B {wb}/{len(y)}", f"{wa + wb}/{len(x) + len(y)}", ok))
        print(f"  {lid} {a} vs {b}: 史缺口 {hist_gap:.2f} → 新缺口 {gap:.2f} ⇒ @A {wa}/{len(x)}、@B {wb}/{len(y)}"
              f" = {wa + wb}/{len(x) + len(y)} ⇒ 实测 {got} / 预期 {expect} {'✅' if ok else '❌'}")

    print("\n=== ③ 汇总 ===")
    bad = [r[0] for r in res if not r[-1]]
    drift = [f"{k}:{fresh[k] - HIST[k]:+.2f}" for k in TEXTS if abs(fresh[k] - HIST[k]) > 0.6]
    print(f"六水平一致：{len(res) - len(bad)}/6" + (f"，不符 {bad}" if bad else "（全部符合）"))
    print(f"绝对分漂移 >0.6 的文本：{drift or '无'}")
    out = {"fresh_abs": fresh, "levels": [{"id": r[0], "pair": [r[1], r[2]], "hist_gap": r[3], "new_gap": r[4],
                                           "expect": r[5], "verdict": r[6], "ok": r[-1]} for r in res]}
    (ROOT / "results" / "aux_selfcheck_summary.json").write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print("→ results/aux_selfcheck_summary.json")


if __name__ == "__main__":
    main()
