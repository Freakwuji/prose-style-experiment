# -*- coding: utf-8 -*-
"""辅助侧 R168：缺陷闸门的**假阳性率**（在真人文本上到底会不会误报）。

§8.3 的闸门是「Dc>3 / Bc>10 / A>0 任一触发即拒」。此前只用**均值**（刘基线 Dc 0.25、Bc 3.48、A 0.04）
论证「对真人宽松安全」，没量过**最大值与触发比例**。本轮补：
  1. 300 个刘慈欣 800 字窗口：每个指标的 P50/P95/P99/max，以及触发各闸门的窗口比例（=假阳性率）；
  2. 人评用的 4 篇真人 r6 全文（人评里排最前的那批）：逐篇是否触发；
  3. 对照：R101 两篇、N4 两篇、主要生成臂（若存在），检查闸门是否仍能把 R101 挑出来。

注意口径：窗口只有 800 字，密度估计比全文噪声大，故**窗口级假阳性率是全文假阳性率的上界**（保守）。
"""
from __future__ import annotations

import json
import statistics as st
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
from aux_defects import detect, corpus_windows  # noqa: E402

KEYS = ("A", "Bs", "Bc", "C", "Ds", "Dc")
GATE = {"Dc": 3.0, "Bc": 10.0, "A": 0.0}


def pct(xs: list[float], q: float) -> float:
    xs = sorted(xs)
    i = min(len(xs) - 1, max(0, int(round(q * (len(xs) - 1)))))
    return xs[i]


def fired(r: dict) -> list[str]:
    out = []
    for k, th in GATE.items():
        v = r["n"][k] * 1000 / max(r["hanzi"], 1)
        if (v > th) if k == "A" else (v > th):
            out.append(f"{k}={v:.2f}>{th}")
    return out


def main() -> None:
    ws = corpus_windows(n=300, win=800)
    print(f"刘慈欣窗口 {len(ws)} 个（800 字）")
    rows = [detect(w) for w in ws]
    print(f"\n{'指标':4s} {'P50':>7s} {'P95':>7s} {'P99':>7s} {'max':>7s} {'超闸门比例':>10s}")
    for k in KEYS:
        vs = [r["n"][k] * 1000 / max(r["hanzi"], 1) for r in rows]
        over = sum(1 for v in vs if v > GATE.get(k, 1e9))
        g = f"{GATE[k]:.0f}" if k in GATE else "—"
        print(f"{k:4s} {pct(vs, .5):7.2f} {pct(vs, .95):7.2f} {pct(vs, .99):7.2f} {max(vs):7.2f} "
              f"{over / len(vs):9.1%}  闸门>{g}")
    anyf = [r for r in rows if fired(r)]
    print(f"\n任一闸门触发的窗口：{len(anyf)}/{len(rows)} = {len(anyf) / len(rows):.1%}（= 窗口级假阳性率，全文上界）")
    if anyf:
        from collections import Counter
        c = Counter(f.split("=")[0] for r in anyf for f in fired(r))
        print(f"  触发构成：{dict(c)}")
        for r in anyf[:3]:
            print(f"  例：{fired(r)}  “{r.get('text', '')[:24]}…”" if r.get("text") else f"  例：{fired(r)}")

    print("\n真人 r6 全文（人评排最前的那批）：")
    for i in (1, 2, 3, 4):
        t = (ROOT / f"evals/blind/r6/src/s{i}.txt").read_text(encoding="utf-8")
        r = detect(t)
        d = {k: round(r["n"][k] * 1000 / max(r["hanzi"], 1), 2) for k in KEYS}
        f = fired(r)
        print(f"  s{i}: {d}  ⇒ {'❌ 触发 ' + ','.join(f) if f else '✅ 通过'}")

    print("\n判者/项目关心的对照文本：")
    targets = {
        "R101-s1": ROOT / "results/samples_r97/s1n12.md",
        "R101-s2": ROOT / "results/samples_r97/s2n12.md",
        "N4-s1": ROOT / "results/eval_texts_h6/n4_s1.md",
        "N4-s2": ROOT / "results/eval_texts_h6/n4_s2.md",
        "r109-ds": ROOT / "results/samples_r109/base_1.md",
        "r145-qwen": ROOT / "results/samples_r145/qwen38flash_1.md",
    }
    out = {}
    for name, p in targets.items():
        if not p.exists():
            continue
        r = detect(p.read_text(encoding="utf-8"))
        d = {k: round(r["n"][k] * 1000 / max(r["hanzi"], 1), 2) for k in KEYS}
        f = fired(r)
        out[name] = {"dens": d, "fired": f}
        print(f"  {name:11s} {d}  ⇒ {'❌ 触发 ' + ','.join(f) if f else '✅ 通过'}")
    (ROOT / "results" / "aux_gate_specificity.json").write_text(
        json.dumps({"windows_n": len(rows), "fp_rate": len(anyf) / len(rows), "targets": out},
                   ensure_ascii=False, indent=1), encoding="utf-8")
    print("\n→ results/aux_gate_specificity.json")


if __name__ == "__main__":
    main()
