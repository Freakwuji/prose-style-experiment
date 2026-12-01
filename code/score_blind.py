# -*- coding: utf-8 -*-
"""R5 盲测计分（v2 协议：6 题含人类段 + 2 题全机器对照）。

用法：python code/score_blind.py [v2]
读 evals/blind/<tag>/_key.json 与 ans_*.json
产出 results/r5_blind_<tag>.json

必须分开报三件事，混在一起会得出相反的结论：
 1. **有人的题命中率**（随机 25%）——判者能不能分出人和机器
 2. **对照题误报率**——四段全机器时，判者照样会挑一个；这个数说明"挑得出来"本身不构成证据
 3. **逐题方向**——错在把谁当成了人
"""
from __future__ import annotations

import json
import math
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RES = ROOT / "results"
TAG = sys.argv[1] if len(sys.argv) > 1 else "v2"
BL = ROOT / "evals" / "blind" / TAG

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass


def wilson(k: int, n: int, z: float = 1.96) -> tuple[float, float]:
    if n == 0:
        return (0.0, 0.0)
    p = k / n
    d = 1 + z * z / n
    c = p + z * z / (2 * n)
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n))
    return ((c - h) / d, (c + h) / d)


def main() -> int:
    key = json.loads((BL / "_key.json").read_text(encoding="utf-8"))
    files = sorted(BL.glob("ans_*.json"))
    if not files:
        print(f"!! {BL} 里没有答案文件", file=sys.stderr)
        return 1
    human_qs = [q for q in sorted(key) if not key[q]["control"]]
    ctrl_qs = [q for q in sorted(key) if key[q]["control"]]

    print("=" * 92)
    print(f"R5 盲测（{TAG}）：{len(human_qs)} 题含人类段 + {len(ctrl_qs)} 题全机器对照｜随机期望 25%")
    print("=" * 92)
    hk = hn = ck = cn = 0
    misattr: dict[str, int] = {}
    for f in files:
        ans = json.loads(f.read_text(encoding="utf-8"))
        k = sum(1 for q in human_qs if ans.get(q) == key[q]["human_label"])
        n = sum(1 for q in human_qs if q in ans)
        fa = sum(1 for q in ctrl_qs if ans.get(q) in ("甲", "乙", "丙", "丁"))
        fn = sum(1 for q in ctrl_qs if q in ans)
        hk, hn, ck, cn = hk + k, hn + n, ck + fa, cn + fn
        lo, hi = wilson(k, n)
        print(f"\n{f.stem}：有人的题 {k}/{n} = {100 * k / max(n, 1):.0f}%"
              f"（95% CI {100 * lo:.0f}–{100 * hi:.0f}%）｜"
              f"对照题误报 {fa}/{fn}")
        for q in sorted(key):
            if q not in ans:
                continue
            if key[q]["control"]:
                print(f"  {q} 【对照·全机器】判 {ans[q]} → 误报")
                misattr[ans[q]] = misattr.get(ans[q], 0) + 1
            else:
                ok = ans[q] == key[q]["human_label"]
                if not ok:
                    misattr[ans[q]] = misattr.get(ans[q], 0) + 1
                print(f"  {q} 判 {ans[q]} / 人 {key[q]['human_label']}"
                      f"({key[q].get('human_src') or key[q].get('scene')}) "
                      f"{'✓' if ok else '✗'}")

    print("\n" + "-" * 92)
    lo, hi = wilson(hk, hn)
    rate = hk / max(hn, 1)
    se = math.sqrt(0.25 * 0.75 / max(hn, 1))
    z = (rate - 0.25) / se if se else 0.0
    print(f"有人的题合计 {hk}/{hn} = {100 * rate:.1f}%（95% CI {100 * lo:.1f}–{100 * hi:.1f}%）；"
          f"相对 25% 的 z = {z:.2f}")
    print(f"对照题误报合计 {ck}/{cn} = {100 * ck / max(cn, 1):.0f}%"
          f"（全机器时也会挑一个 → 这个数就是「自信度」的水分）")
    if misattr:
        print(f"判错/误报时选中的标签分布：{misattr}")

    print("\n怎么读：")
    if rate <= 0.40:
        print("  · 命中率接近随机 → 判者分不出人机 → **D 在 P99 不能当作「不像」的证据**（指标层面问题）")
    elif rate >= 0.60:
        print("  · 命中率明显高于随机 → **能识破** → D 的高分是真的，配方只调了表面轴")
    else:
        print("  · 命中率介于两者之间 → 弱可分；需扩样本或换判者族（本机只有同一族模型，是已知限制）")
    if ck / max(cn, 1) >= 0.9:
        print("  · 对照题几乎必挑一个 → 判者的「我看出这是人写的」不可信，别把逐题理由当证据")

    out = {"tag": TAG, "judges": [f.stem for f in files],
           "human_hits": hk, "human_n": hn, "human_rate": round(rate, 4),
           "human_ci95": [round(lo, 4), round(hi, 4)], "z_vs_25": round(z, 2),
           "control_false_alarm": ck, "control_n": cn, "misattr": misattr, "key": key}
    p = RES / f"r5_blind_{TAG}.json"
    p.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"\n写入 {p}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
