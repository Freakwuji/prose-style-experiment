# -*- coding: utf-8 -*-
"""qa_metrics —— A 线（生成侧）本地读数工具，0 次模型调用。

口径全部复用既有脚本，不新造指标：
  · O3c / O3 / S1  ← code/cohesion.py（K.rates / K.char_overlap）
  · C2 / C3 / C6   ← code/cue_detect.py（C.score）
  · C / Bc / ci    ← code/defect_axes.py + code/check_rounds.py
  · 长度门 / 干净稿 ← code/band_twoside.py（600–900 汉字；七轴落在人类 [0.7,1.4]）

用法：
  python -X utf8 code/qa_metrics.py --tag a_head_v2_s1 --base seam2_1
  python -X utf8 code/qa_metrics.py --mde          # 只算 MDE 表
  python -X utf8 code/qa_metrics.py --json out.json
"""
from __future__ import annotations

import argparse
import json
import statistics as st
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import band_twoside as BS        # noqa: E402  口径唯一出处（O3c 取前 20 句）

BASE = ROOT / "results" / "pool_n19"
LEN_LO, LEN_HI = 600, 900

# 直接复用 band_twoside 的 feat / two_side，避免"自己另写一套口径"（本线最大的坑）。
feat = BS.feat


def len_ok(f: dict) -> bool:
    return LEN_LO <= f["len"] <= LEN_HI


def clean(f: dict) -> bool:
    """项目既有口径（plans/234 §一）：长度门 且 `C3==0`。不是七轴双边带。"""
    return len_ok(f) and f["C3"] == 0


def load(tag: str) -> list[dict]:
    d = BASE / tag
    out = []
    for f in sorted(d.glob("s*c*.md")):
        if ".skel.txt" in f.name or ".meta" in f.name:
            continue
        try:
            out.append(feat(f.read_text(encoding="utf-8-sig")))
        except Exception:                                  # noqa: BLE001
            continue
    return out


def col(rows: list[dict], k: str) -> list[float]:
    return [r[k] for r in rows]


def mde(sd: float, n: int) -> float:
    """双侧 0.05、power 0.80 的近似 MDE（独立样本）。"""
    return 2.8 * sd * (2.0 / n) ** 0.5


def report(tag: str, ref: str | None) -> dict:
    rows = load(tag)
    if not rows:
        print("!! %s 无稿件" % tag)
        return {}
    n = len(rows)
    g = len([r for r in rows if len_ok(r)])
    c = len([r for r in rows if clean(r)])
    out = {"tag": tag, "n": n, "len_gate": g / n, "clean": c / n,
           "len_med": st.median(col(rows, "len"))}
    for k in ("O3c", "O3", "S1", "C3", "C2", "C", "Bc", "ci"):
        out[k] = st.median(col(rows, k))
    out["sd"] = {k: st.pstdev(col(rows, k)) for k in ("O3c", "O3", "S1", "C3", "C2", "C", "Bc")}
    out["mde"] = {k: mde(v, n) for k, v in out["sd"].items()}
    print("== %s  n=%d" % (tag, n))
    print("  长度门 %.1f%%  干净稿 %.1f%%  长度中位 %.0f" %
          (out["len_gate"] * 100, out["clean"] * 100, out["len_med"]))
    print("  " + "  ".join("%s %.1f" % (k, out[k]) for k in ("O3c", "O3", "S1", "C3", "C2", "C", "Bc", "ci")))
    print("  MDE(n=%d): %s" % (n, "  ".join("%s %.2f" % (k, v) for k, v in out["mde"].items())))
    if ref:
        rr = load(ref)
        if rr:
            m = len(rr)
            print("-- vs %s (n=%d)" % (ref, m))
            for k in ("O3c", "O3", "S1", "C3", "C2", "C", "Bc", "ci"):
                a, b = st.median(col(rows, k)), st.median(col(rr, k))
                gap = a - b
                flag = "" if abs(gap) >= out["mde"].get(k, 0) else "  (未超 MDE)"
                print("  %-4s %8.1f vs %8.1f  Δ=%+7.1f%s" % (k, a, b, gap, flag))
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--tag")
    ap.add_argument("--base")
    ap.add_argument("--mde", action="store_true")
    ap.add_argument("--json")
    a = ap.parse_args()
    if a.mde or not a.tag:
        print("MDE 参照（独立样本，双侧 .05 / power .80）")
        for tag in ("seam2_1", "s2_base_ref", "s4_base_ref"):
            rows = load(tag)
            if not rows:
                continue
            n = len(rows)
            print("  %-14s n=%3d  %s" % (tag, n, "  ".join(
                "%s %.2f" % (k, mde(st.pstdev(col(rows, k)), n))
                for k in ("O3c", "O3", "S1", "C3", "C2", "C", "Bc"))))
        return 0
    out = report(a.tag, a.base)
    if a.json and out:
        (ROOT / "results" / a.json).write_text(
            json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8", newline="")
        print("→ results/" + a.json)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
