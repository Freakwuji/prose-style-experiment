# -*- coding: utf-8 -*-
"""在 670 字上重标 H 带（候选），验证「判决翻转」是不是长度错配造成的。

背景（`plans/86`）：H 带按 1000 汉字标定，人评物料 670 字，判定用整篇（948–1334）。
结果真人-s3 整篇「通过」、三个 670 字窗全「警告弱」；R103-s1b 六窗 通过3/拒2。

本轮问题：**把带也按 670 字重新标定，窗口层判决还会翻吗？**

做法：
1. 用与 `build_bands.py` 相同的语料装载口径，把三位同行作者切成 670 汉字非重叠窗（每部作品上限 6 窗），
   逐窗算 13 轴，取 P10/P90 → `results/band670.json`（**候选，不登记，不动 gate.json**）；
2. 对长文本做 670 字滑窗（步长 120），分别用 1000 带与 670 带判 13 轴 + 词级顶针闸；
3. 对比两种带下的窗判决分布与「翻档」次数。

用法：python -X utf8 code/probe_band670.py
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
import h_band as HB                # noqa: E402
from probe_anad_vf import rate_vf  # noqa: E402

CJK = G.CJK
CHUNK = 670
NEED = 600          # 670 窗至少要 600 汉字
CAP = 6             # 每部作品最多 6 窗（与 HB.CAP_PER_WORK 一致）
ANAD_THR, WARN_THR, HARD_THR = 3.5, 2.5, 8.0


def slice_windows(text: str, need: int = NEED, size: int = CHUNK, cap: int = CAP):
    out, buf, n = [], [], 0
    for ch in text:
        buf.append(ch)
        if CJK.match(ch):
            n += 1
        if n >= size:
            chunk = "".join(buf)
            if len(CJK.findall(chunk)) >= need and chunk.count("\n") >= 3:
                out.append(chunk)
                if len(out) >= cap:
                    return out
            buf, n = [], 0
    return out


def load_peer_texts() -> dict[str, list[str]]:
    """按**作品**返回文本列表（`cap=6` 必须按单部作品算，不能按作者拼接后的整段算）。"""
    out = {}
    for nm, cands in HB.PEERS.items():
        works = []
        for mode, d in cands:
            raw = HB.load_files(d) if mode == "files" else HB.load_sections(d)
            works.extend(raw)
        works, _ = HB.dedupe(works)
        out[nm] = [t for _, t in works]
    return out


def windows_of(texts: list[str]) -> list[str]:
    """每部作品各自切窗（每部上限 CAP），再汇总。"""
    wins = []
    for t in texts:
        wins.extend(slice_windows(t))
    return wins


def band_of(rows: list[dict]) -> dict[str, dict[str, float]]:
    return {k: {"p10": round(G.pct([r[k] for r in rows], .10), 4),
                "p90": round(G.pct([r[k] for r in rows], .90), 4)} for k in G.ALL_AXES}


def verdict(text: str, band: dict) -> str:
    ax = G.axes(text)
    if not ax:
        return "拒"
    out = [k for k in G.ALL_AXES if not (band[k]["p10"] <= ax[k] <= band[k]["p90"])]
    n13 = len(G.ALL_AXES) - len(out)
    anad = rate_vf(text)
    n14 = n13 + (1 if anad <= ANAD_THR else 0)
    if anad > HARD_THR:
        return "拒"
    if n14 == 14 and anad <= ANAD_THR:
        return "通过"
    if anad > ANAD_THR:
        return "警告强"
    if n14 >= 13 or anad <= WARN_THR:
        return "警告弱"
    return "拒"


def slide(text: str, step: int = 120) -> list[str]:
    idx, n = [], 0
    for ch in text:
        if CJK.match(ch):
            n += 1
        idx.append(n)
    out, start = [], 0
    while start + CHUNK <= idx[-1]:
        lo = next(i for i, c in enumerate(idx) if c >= start)
        hi = next((i for i, c in enumerate(idx) if c >= start + CHUNK), None)
        if hi is None:
            break
        out.append(text[lo:hi + 1])
        start += step
    return out


def main() -> int:
    print("== 1) 在 670 字上重标 H 带（三位同行作者）")
    rows, per = [], {}
    for nm, texts in load_peer_texts().items():
        ws = windows_of(texts)
        cs = [G.axes(w) for w in ws]
        cs = [c for c in cs if c]
        per[nm] = len(cs)
        rows.extend(cs)
        print("  %-4s %3d 部作品 → %3d 窗" % (nm, len(texts), len(cs)))
    band = band_of(rows)
    print("  合计 %d 窗 → results/band670.json（候选，未登记）" % len(rows))
    (ROOT / "results" / "band670.json").write_text(
        json.dumps({"chunk": CHUNK, "n_windows": len(rows), "per_author": per,
                    "bands": {"H_670": {"stats": band}}, "note": "候选，未登记"},
                   ensure_ascii=False, indent=1), encoding="utf-8")

    old = json.loads((ROOT / "results" / "gate.json").read_text(encoding="utf-8"))
    b1000 = {k: {"p10": v["p10"], "p90": v["p90"]}
             for k, v in old["bands"]["H"]["stats"].items()}

    print("\n  轴          P10(1000)  P10(670)    P90(1000)  P90(670)   位移")
    for k in G.ALL_AXES:
        d10 = band[k]["p10"] - b1000[k]["p10"]
        d90 = band[k]["p90"] - b1000[k]["p90"]
        print("  %-18s %8.3f  %8.3f   %9.3f  %8.3f   %+.3f / %+.3f" % (
            k, b1000[k]["p10"], band[k]["p10"], b1000[k]["p90"], band[k]["p90"], d10, d90))

    print("\n== 2) 长文本滑窗：1000 带 vs 670 带")
    LONG = [("R102-s1", "results/samples_r102/s1n13.md"),
            ("R103-s1b", "results/samples_r103/s1n14b.md"),
            ("R103-s2", "results/samples_r103/s2n14.md"),
            ("真人-s3", "evals/blind/r6/src/s3.txt"),
            ("真人-s4", "evals/blind/r6/src/s4.txt")]
    print("%-10s %-22s %-22s %s" % ("文本", "1000 带窗分布", "670 带窗分布", "翻档率"))
    rows_out = []
    for nm, rel in LONG:
        f = ROOT / rel
        if not f.exists():
            continue
        t = f.read_text(encoding="utf-8", errors="replace")
        ws = slide(t)
        v1 = Counter(verdict(w, b1000) for w in ws)
        v2 = Counter(verdict(w, band) for w in ws)
        flip = sum(1 for w in ws if verdict(w, b1000) != verdict(w, band))
        print("%-10s %-22s %-22s %d/%d" % (
            nm, "/".join("%s%d" % (k, v) for k, v in v1.most_common()),
            "/".join("%s%d" % (k, v) for k, v in v2.most_common()), flip, len(ws)))
        rows_out.append({"src": nm, "n": len(ws), "v1000": dict(v1), "v670": dict(v2),
                         "flip": flip})

    tot = sum(r["flip"] for r in rows_out)
    n = sum(r["n"] for r in rows_out)
    print("\n 合计翻档 %d/%d 窗（%.0f%%）" % (tot, n, 100.0 * tot / max(n, 1)))
    print("\n读法：若 670 带下每篇的窗判决更集中（某档 ≥2/3）、翻档率明显下降，")
    print("      说明 plans/86 的翻转主要是**带的标定长度错配**，而不是文本本身处在边界。")
    print("      若翻转照旧，则说明那些文本确实在边界上，只能报分布、不能报单标签。")

    (ROOT / "results" / "band670_compare.json").write_text(
        json.dumps({"chunk": CHUNK, "n_windows_band": len(rows), "longtexts": rows_out,
                    "flip_total": tot, "flip_n": n}, ensure_ascii=False, indent=1),
        encoding="utf-8")
    print("\n→ results/band670.json、results/band670_compare.json")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
