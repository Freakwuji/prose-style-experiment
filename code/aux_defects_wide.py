# -*- coding: utf-8 -*-
"""辅助侧 · 缺陷密度的广谱交叉验证（零判者调用，纯本地）。

目的：检验我独立实现的四项缺陷检测能否**复现人评排序**——
  h6 人评 3 人：人类 6:0 胜 R101，R101 4:2 胜 N4（n=3，仅方向）。
若缺陷密度是「人味」的真实代理，则应 人类 < R101 ≈/vs N4，且生成臂整体高于真人。

同时给出各臂分布，供后续把「缺陷密度」当自变量做 R102 复核。
输出：results/aux_defects_wide.json + 屏幕表
"""
from __future__ import annotations

import json
import statistics as st
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
from aux_defects import corpus_windows, detect  # noqa: E402

KEYS = ("A", "Bs", "Bc", "C", "Ds", "Dc")
GROUPS = {
    "真人·刘(r6 全文)": [ROOT / "evals/blind/r6/src" / f"s{i}.txt" for i in (1, 2, 3, 4)],
    "h6·人类(截断)": [ROOT / "results/eval_texts_h6" / f"human_s{i}.md" for i in (1, 2)],
    "h6·R101": [ROOT / "results/eval_texts_h6" / f"r101_s{i}.md" for i in (1, 2)],
    "h6·N4": [ROOT / "results/eval_texts_h6" / f"n4_s{i}.md" for i in (1, 2)],
    "臂·r109 base": sorted((ROOT / "results/samples_r109").glob("*base*.md")),
    "臂·r109 quota": sorted((ROOT / "results/samples_r109").glob("*quota*.md")),
    "臂·r147 等长ds": sorted((ROOT / "results/samples_r147").glob("ds_len_*.md")),
    "臂·r145 qwen38flash": sorted((ROOT / "results/samples_r145").glob("*.md")),
    "臂·r28 d": sorted((ROOT / "results/samples_r28").glob("s*d.md")),
    "臂·r44": [p for p in sorted((ROOT / "results/samples_r44").glob("s*r44.md")) if p.stem != "s4r44"],
}


def rate_of(paths: list[Path]) -> dict:
    rows = []
    for p in paths:
        if not p.exists():
            continue
        d = detect(p.read_text(encoding="utf-8", errors="replace"))
        rows.append(d)
    if not rows:
        return {}
    return {"n": len(rows),
            "mean": {k: st.mean(r["rate"][k] for r in rows) for k in KEYS},
            "median": {k: st.median(r["rate"][k] for r in rows) for k in KEYS},
            "per_file": {str(p.name): round(detect(p.read_text(encoding="utf-8", errors="replace"))["hanzi"], 0)
                         for p in paths if p.exists()}}


def main() -> None:
    base = [detect(w) for w in corpus_windows()]
    bm = {k: st.mean(b["rate"][k] for b in base) for k in KEYS}

    out = {"baseline": {"n": len(base), "mean": bm}, "groups": {}}
    print(f"基线：刘慈欣 {len(base)} 个 800 字窗口 — " + " ".join(f"{k}={bm[k]:.2f}" for k in KEYS))
    hdr = f"\n{'组':22s} {'n':>3s} " + " ".join(f"{k:>6s}" for k in KEYS)
    print(hdr)
    for g, paths in GROUPS.items():
        r = rate_of(paths)
        if not r:
            continue
        out["groups"][g] = r
        print(f"{g:22s} {r['n']:3d} " + " ".join(f"{r['mean'][k]:6.2f}" for k in KEYS))

    # 人评三元组专表：缺陷密度是否复现 人类 < R101、R101 vs N4
    print("\n-- h6 人评三元组（逐文件，每千字）--")
    trip = ("h6·人类(截断)", "h6·R101", "h6·N4")
    for g in trip:
        for p in GROUPS[g]:
            if p.exists():
                d = detect(p.read_text(encoding="utf-8", errors="replace"))
                print(f"  {p.name:14s} 字{d['hanzi']:4d} " + " ".join(f"{k}={d['rate'][k]:5.2f}" for k in KEYS))

    # 合成指标：三项可机检缺陷的 z 和（相对刘基线）
    print("\n-- 三项可机检缺陷合成（A+Bc+Dc，相对刘基线的每千字超出）--")
    comp = {}
    for g, r in out["groups"].items():
        s = sum(r["mean"][k] - bm[k] for k in ("A", "Bc", "Dc"))
        comp[g] = s
        print(f"  {g:22s} {s:7.2f}")
    out["composite"] = comp
    order = sorted(comp.items(), key=lambda x: x[1])
    print("\n按合成缺陷从低到高：" + " < ".join(f"{g}({v:.1f})" for g, v in order))

    (ROOT / "results" / "aux_defects_wide.json").write_text(
        json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print("\n→ results/aux_defects_wide.json")


if __name__ == "__main__":
    main()
