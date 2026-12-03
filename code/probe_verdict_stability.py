# -*- coding: utf-8 -*-
"""判决稳不稳：同一篇换个切分位置，判决会不会翻？

人评时给评者看的是某个 670 字左右的节选；而仪器判一「篇」时用的是整篇。
如果判决对切点敏感，那么「同一段文字，换个人截取就可能过或不过」——这条必须查。

做法：把 h6/h7 的 8 段文本按 670 汉字切成若干段（非重叠，从头切），逐段判决，
统计各篇的判决分布与「全篇判决是否落在段判决的众数里」。

用法：python -X utf8 code/probe_verdict_stability.py
"""
from __future__ import annotations

import json
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import gate_axes as G              # noqa: E402
from probe_anad_vf import rate_vf  # noqa: E402

CJK = G.CJK
GATE = json.loads((ROOT / "results" / "gate.json").read_text(encoding="utf-8"))
H = GATE["bands"]["H"]["stats"]
ANAD_THR, WARN_THR, HARD_THR = 3.5, 2.5, 8.0
CHUNK = 670
ORDER = {"拒": 0, "警告强": 1, "警告弱": 2, "通过": 3}


def verdict(text: str) -> str:
    ax = G.axes(text)
    if not ax:
        return "拒"
    out = [k for k in G.ALL_AXES if not (H[k]["p10"] <= ax.get(k, -1e9) <= H[k]["p90"])]
    n14 = len(G.ALL_AXES) - len(out) + (1 if rate_vf(text) <= ANAD_THR else 0)
    anad = rate_vf(text)
    if anad > HARD_THR:
        return "拒"
    if n14 == 14 and anad <= ANAD_THR:
        return "通过"
    if anad > ANAD_THR:
        return "警告强"
    if n14 >= 13 or anad <= WARN_THR:
        return "警告弱"
    return "拒"


def chunks(text: str) -> list[str]:
    """按汉字位置切 670 字段（保留原标点）。"""
    out, buf, n = [], [], 0
    for ch in text:
        buf.append(ch)
        if CJK.match(ch):
            n += 1
        if n >= CHUNK:
            out.append("".join(buf))
            buf, n = [], 0
    if n >= CHUNK * 0.6:
        out.append("".join(buf))
    return out


def slide(text: str, step: int = 120) -> list[str]:
    """滑窗：以 670 汉字为窗、步长 step，返回窗口文本（按汉字位置对齐）。"""
    idx, n = [], 0
    for i, ch in enumerate(text):
        if CJK.match(ch):
            n += 1
        idx.append(n)
    out, start_n = [], 0
    while start_n + CHUNK <= idx[-1]:
        # 找第一个「累计汉字数 ≥ start_n」的位置
        lo = next(i for i, c in enumerate(idx) if c >= start_n)
        hi = next((i for i, c in enumerate(idx) if c >= start_n + CHUNK), None)
        if hi is None:
            break
        out.append(text[lo:hi + 1])
        start_n += step
    return out


def main() -> int:
    spec6 = json.loads((ROOT / "results" / "eval_specs" / "h6.json").read_text(encoding="utf-8"))
    keys6 = json.loads((ROOT / "results" / "eval_keys" / "h6.json").read_text(encoding="utf-8"))
    texts = []
    for p in spec6["pairs"]:
        for s in ("a", "b"):
            t = p[s]["text"] if "text" in p[s] else (ROOT / p[s]["file"]).read_text(
                encoding="utf-8", errors="replace")
            texts.append(("h6-" + p["id"] + s, keys6[p["id"]][s], t))
    spec7 = json.loads((ROOT / "results" / "eval_specs" / "h7.json").read_text(encoding="utf-8"))
    keys7 = json.loads((ROOT / "results" / "eval_keys" / "h7.json").read_text(encoding="utf-8"))
    for p in spec7["pairs"]:
        for s in ("a", "b"):
            t = p[s]["text"] if "text" in p[s] else (ROOT / p[s]["file"]).read_text(
                encoding="utf-8", errors="replace")
            texts.append(("h7-" + p["id"] + s, keys7[p["id"]][s], t))

    print("%-10s %-6s %5s %6s %-18s %s" % ("来源", "臂", "窗数", "全篇", "窗判决分布", "全篇=众数？"))
    rows = []
    LONG = [("R102-s1", "results/samples_r102/s1n13.md"),
            ("R102-s2", "results/samples_r102/s2n13.md"),
            ("R103-s1b", "results/samples_r103/s1n14b.md"),
            ("R103-s2", "results/samples_r103/s2n14.md"),
            ("真人-s3", "evals/blind/r6/src/s3.txt"),
            ("真人-s4", "evals/blind/r6/src/s4.txt")]
    for nm, rel in LONG:
        f = ROOT / rel
        if f.exists():
            texts.append((nm, nm, f.read_text(encoding="utf-8", errors="replace")))

    for nm, arm, t in texts:
        whole = verdict(t)
        raw = slide(t) if len(CJK.findall(t)) >= CHUNK * 1.4 else chunks(t)
        vs = [verdict(c) for c in raw]
        dist = Counter(vs)
        mode, mc = (dist.most_common(1)[0] if dist else ("拒", 0))
        same = whole == mode
        share = mc / len(vs) if vs else 0
        print("%-10s %-6s %5d %6s %-18s %s（众数占 %.0f%%）" % (
            nm, arm, len(vs), whole,
            "/".join("%s%d" % (k, v) for k, v in dist.most_common()), "✅" if same else "❌", 100 * share))
        rows.append({"src": nm, "arm": arm, "n_chunks": len(vs), "whole": whole,
                     "chunks": dict(dist), "mode": mode, "same": same,
                     "mode_share": round(100 * share, 1)})

    same_n = sum(1 for r in rows if r["same"])
    flips = [r for r in rows if not r["same"]]
    print("\n全篇判决 = 段判决众数：%d/%d" % (same_n, len(rows)))
    if flips:
        print("翻掉的：")
        for r in flips:
            print("  %-10s 全篇 %s，段众数 %s（分布 %s）" % (
                r["src"], r["whole"], r["mode"], r["chunks"]))
    print("\n读法：若多数篇目段判决分布集中（同一档占 ≥2/3），说明判决对切点稳健；")
    print("      若同一篇里出现「通过」与「拒」并存，则该篇处在边界上，单篇判决不可外推。")

    (ROOT / "results" / "verdict_stability.json").write_text(
        json.dumps({"chunk": CHUNK, "rows": rows, "same": same_n, "total": len(rows)},
                   ensure_ascii=False, indent=1), encoding="utf-8")
    print("\n→ results/verdict_stability.json")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
