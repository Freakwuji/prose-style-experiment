# -*- coding: utf-8 -*-
"""辅助侧 R169：闸门阈值校准（把 A>0 改成 A>2.5，量化误报下降）。

R168 实测（300 个刘慈欣 800 字窗口）：
  A  P50=0 P95=1.25 P99=1.25 max=**2.50**，>0 的占 6.0%
  Bc P95=7.50 P99=11.25 max=13.75，>10 的占 1.7%
  Dc P99=2.50 max=6.25，>3 的占 0.7%
⇒ 「A>0」对 800 字窗口就有 6% 误报；对 4000 字长文（约 5 个窗口）误报会接近 27%。
⇒ 把 A 闸门改成 **A>2.5/千**（真人 300 窗口的最大值），目标侧不受损（R101-s2 = 5.34 > 2.5，R101-s1 = 0 本来就不触发）。

本轮量化：
  1) 800 字 / 2400 字两种窗口长度下，旧配置（A>0）与新配置（A>2.5）的「任一闸门触发」假阳性率；
  2) 确认新配置仍 100% 抓住 R101 两篇。
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
from aux_defects import detect, corpus_windows  # noqa: E402

OLD = {"A": 0.0, "Bc": 10.0, "Dc": 3.0}
NEW = {"A": 2.5, "Bc": 10.0, "Dc": 3.0}


def dens(r: dict, k: str) -> float:
    return r["n"][k] * 1000 / max(r["hanzi"], 1)


def fired(r: dict, gate: dict) -> list[str]:
    return [f"{k}>{th}" for k, th in gate.items() if dens(r, k) > th]


def fp_rate(win: int, n: int, gate: dict) -> tuple[float, dict]:
    ws = corpus_windows(n=n, win=win)
    rows = [detect(w) for w in ws]
    out = [r for r in rows if fired(r, gate)]
    from collections import Counter
    c = Counter(f.split(">")[0] for r in out for f in fired(r, gate))
    return len(out) / len(rows), dict(c)


def main() -> None:
    res = {}
    for win, n in ((800, 300), (2400, 150)):
        for tag, gate in (("旧 A>0", OLD), ("新 A>2.5", NEW)):
            rate, comp = fp_rate(win, n, gate)
            res[f"{win}_{tag}"] = {"fp": rate, "n": n, "comp": comp}
            print(f"{win:4d} 字窗口 ×{n:3d}  [{tag:9s}] 任一闸门触发 {rate:6.1%}  构成 {comp}")

    print("\n目标侧是否仍被抓住（新配置）：")
    for name, p in (("R101-s1", ROOT / "results/samples_r97/s1n12.md"),
                    ("R101-s2", ROOT / "results/samples_r97/s2n12.md")):
        r = detect(p.read_text(encoding="utf-8"))
        f = fired(r, NEW)
        print(f"  {name}: A={dens(r, 'A'):.2f} Bc={dens(r, 'Bc'):.2f} Dc={dens(r, 'Dc'):.2f}"
              f"  ⇒ {'❌ 触发 ' + ','.join(f) if f else '✅ 通过（漏网）'}")
    print("\n真人 r6 四篇（新配置，应全部通过）：")
    for i in (1, 2, 3, 4):
        r = detect((ROOT / f"evals/blind/r6/src/s{i}.txt").read_text(encoding="utf-8"))
        print(f"  s{i}: {'❌ ' + ','.join(fired(r, NEW)) if fired(r, NEW) else '✅ 通过'}")
    (ROOT / "results" / "aux_gate_calib.json").write_text(
        json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
    print("\n→ results/aux_gate_calib.json")


if __name__ == "__main__":
    main()
