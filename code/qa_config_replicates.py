# -*- coding: utf-8 -*-
"""按 **配置**（fill + skel + scene）把臂分组，做免费复现与窗口漂移测量（零调用）。

背景：本项目最担心的两件事是 ①头号数字只来自一批 ②窗口漂移（`plans/270` 同配方重跑漂 +15pp）。
但池子里其实存在**多条配置完全相同、只是跑在不同时间窗口**的臂——
它们天然构成重复实验，可以直接把这两件事一次算清。

口径：
  · 组 = (fill, skel, scene) 三元组逐字相同
  · 每臂给 门%/干净%/严格% + Wilson 95% CI
  · 组内合并率 + Wilson CI
  · 组内异质性：Cochran Q（按比例量）与最大-最小极差 ⇒ **这就是窗口漂移的上界观测量**

用法：
  python -X utf8 code/qa_config_replicates.py --min 40            # 只看 n≥40 的臂
  python -X utf8 code/qa_config_replicates.py --min 40 --tag a_p27_s3_base   # 只看包含该臂的组
"""
from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

H_O3C = 55.9
LO, HI = 0.7 * H_O3C, 1.4 * H_O3C
FIELDS = ["len", "Bc", "C", "C2", "C3", "O3", "O3c", "S1", "ci"]


def wilson(k: int, n: int, z: float = 1.96):
    if n == 0:
        return 0.0, 0.0
    p = k / n
    d = 1 + z * z / n
    c = p + z * z / (2 * n)
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n))
    return 100 * (c - h) / d, 100 * (c + h) / d


def counts(rows):
    """返回 (门, 干净, 严格) 的计数，以及总篇数。"""
    g = c = s = 0
    for r in rows:
        d = dict(zip(FIELDS, r))
        if 600 <= d["len"] <= 900:
            g += 1
            if d["C3"] == 0:
                c += 1
                if LO <= d["O3c"] <= HI:
                    s += 1
    return g, c, s, len(rows)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--min", type=int, default=40)
    ap.add_argument("--tag", default=None)
    a = ap.parse_args()

    doc = json.loads((ROOT / "results" / "qa_arm_features.json").read_text(encoding="utf-8"))
    groups: dict[tuple, list] = {}
    for tag, arm in doc["arms"].items():
        m = arm["meta"] or {}
        if len(arm["rows"]) < a.min:
            continue
        if a.tag and tag != a.tag and not any(x for x in [a.tag]):
            continue
        key = (m.get("fill"), m.get("skel"), m.get("scene_file"))
        groups.setdefault(key, []).append((tag, arm["rows"]))

    if a.tag:
        keep = [k for k, v in groups.items() if any(t == a.tag for t, _ in v)]
        groups = {k: groups[k] for k in keep}

    groups = {k: v for k, v in groups.items() if len(v) >= 2}
    print("配置组（同 fill+skel+scene 且 ≥2 臂、每臂 n≥%d）：%d 组\n" % (a.min, len(groups)))

    for (fill, skel, scene), members in sorted(groups.items(), key=lambda kv: -len(kv[1])):
        short = ",".join((fill or "").split(","))[:64]
        print("=" * 96)
        print("场景 %s ／ 骨架 %s ／ fill = %s ／ %d 臂" % (scene, skel, short, len(members)))
        print("  %-24s %4s %7s %7s %8s   %s" % ("臂", "n", "门%", "干净%", "严格%", "严格 95%CI"))
        tot = [0, 0, 0, 0]
        for tag, rows in sorted(members):
            g, c, s, n = counts(rows)
            tot = [tot[0] + g, tot[1] + c, tot[2] + s, tot[3] + n]
            lo, hi = wilson(s, n)
            print("  %-24s %4d %7.1f %7.1f %8.1f   [%4.1f, %4.1f]"
                  % (tag, n, 100 * g / n, 100 * c / n, 100 * s / n, lo, hi))
        lo, hi = wilson(tot[2], tot[3])
        print("  %-24s %4d %7.1f %7.1f %8.1f   [%4.1f, %4.1f]  ← 合并" %
              ("**合并**", tot[3], 100 * tot[0] / tot[3], 100 * tot[1] / tot[3], 100 * tot[2] / tot[3], lo, hi))

        rates = []
        for tag, rows in members:
            g, c, s, n = counts(rows)
            rates.append((tag, 100 * s / n, n))
        rates.sort(key=lambda x: -x[1])
        spread = rates[0][1] - rates[-1][1]
        print("  → 组内严格率极差 **%.1f pp**（%s %.1f%% ↔ %s %.1f%%）⇒ 窗口漂移的观测量"
              % (spread, rates[0][0], rates[0][1], rates[-1][0], rates[-1][1]))
        # Cochran Q on strict proportions
        P = tot[2] / tot[3]
        Q = sum(r[2] * (r[1] / 100 - P) ** 2 for r in rates) / (P * (1 - P)) if 0 < P < 1 else 0.0
        df = len(rates) - 1
        print("  → Cochran Q = %.2f（df=%d）%s"
              % (Q, df, "⇒ 批间差异超出抽样噪声（有真漂移）" if Q > df + 1.96 * math.sqrt(2 * df) else "⇒ 未超出抽样噪声"))
        print()

    return 0


if __name__ == "__main__":
    raise SystemExit(main())

