# -*- coding: utf-8 -*-
"""缺陷谱诊断报告：把六轴（A/Bs/Bc/C/Ds/Dc）铺到全部语料上，**只诊断、不判决**。

与判决的关系（必须一起读）：
- 判决仍是 13 轴分位带 + 双线顶针（`plans/88`）；本报告**不改变**任何一份的判定；
- 这里只回答「装置在哪一类痕迹上像机器」，用于下一轮改进方向与分层解释
  （例：顶针闸门放过、人评仍能认出的那批文本，是否无主小句更多）。

分组：四位真人（800 字滑窗，与判者线 R178 同口径）／池 N13／池 N14（另按场景）／
R101（`samples_r97/s*n12`）／其它臂（r109/r28/r44/r145）。

用法：
    python -X utf8 code/defect_report.py            # 打印
    python -X utf8 code/defect_report.py --json     # 另存 results/defect_axes.json
"""
from __future__ import annotations

import argparse
import json
import re
import statistics as st
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

from defect_axes import CJK, AXES, rates  # noqa: E402

WIN, MINHZ, CAP = 800, 700, 150
AUTH = {
    "何夕": ROOT / "作品" / "何夕科幻小说合集（TXT）",
    "王晋康": ROOT / "作品" / "_H带外部" / "王晋康",
    "韩松": ROOT / "作品" / "韩松",
}
SCENES = {"s1": "机房", "s2": "水厂", "s3": "中继站", "s4": "病房", "s5": "末班车"}


def read_any(p: Path) -> str:
    for enc in ("utf-8", "gbk", "gb18030"):
        try:
            return p.read_text(encoding=enc)
        except Exception:
            continue
    return p.read_text(encoding="utf-8", errors="ignore")


def windows_of_stream(stream: str, cap: int = CAP) -> list[str]:
    out = []
    if len(CJK.findall(stream)) < WIN:
        return out
    for i in range(0, len(stream) - WIN, WIN // 2):
        seg = stream[i:i + WIN]
        if len(CJK.findall(seg)) >= MINHZ:
            out.append(seg)
            if len(out) >= cap:
                break
    return out


def human_windows() -> dict[str, list[str]]:
    from split_liucixin import SRC
    res = {"刘慈欣": windows_of_stream(read_any(SRC))}
    for a, d in AUTH.items():
        ws: list[str] = []
        for f in sorted(d.rglob("*.txt")):
            stream = "".join(p for p in re.split(r"\n+", read_any(f)) if p.strip())
            ws += windows_of_stream(stream, cap=CAP - len(ws))
            if len(ws) >= CAP:
                break
        res[a] = ws[:CAP]
    return res


def read_samples(pattern: str) -> list[str]:
    out = []
    for f in sorted((ROOT / "results").glob(pattern)):
        if f.is_file() and f.suffix == ".md":
            out.append(f.read_text(encoding="utf-8", errors="replace"))
        elif f.is_dir():
            for g in sorted(f.glob("*.md")):
                out.append(g.read_text(encoding="utf-8", errors="replace"))
    return out


def summarize(texts: list[str]) -> dict:
    rows = [rates(t) for t in texts if len(CJK.findall(t)) >= 300]
    out = {"n": len(rows)}
    for k in AXES:
        vals = sorted(r[k] for r in rows)
        if not vals:
            out[k] = {"p50": 0, "p95": 0, "max": 0}
            continue
        out[k] = {"p50": round(vals[len(vals) // 2], 2),
                  "p95": round(vals[int(len(vals) * 0.95)], 2),
                  "max": round(vals[-1], 2)}
    for k, th in (("Bc", 10.0), ("Bc", 14.0), ("Dc", 3.0), ("A", 2.5)):
        key = "gt%s_%g" % (k, th)
        out[key] = sum(1 for r in rows if r[k] > th)
        out[key + "_pct"] = round(100.0 * out[key] / max(len(rows), 1), 1)
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()

    groups: dict[str, list[str]] = {}
    for name, ws in human_windows().items():
        groups["真人·" + name] = ws
    groups["池 N13"] = read_samples("pool_200/s*n13_*.md")
    groups["池 N14"] = read_samples("pool_200/s*n14_*.md")
    groups["R101"] = read_samples("samples_r97/s*n12.md")
    groups["其它臂"] = (read_samples("samples_r109*/**/*.md")
                     + read_samples("samples_r28*/**/*.md")
                     + read_samples("samples_r44*/**/*.md")
                     + read_samples("samples_r145*/**/*.md"))

    res = {}
    print("%-11s %4s %14s %14s %14s   %s"
          % ("组", "n", "Bc P50/max", "Dc P50/max", "A max", "Bc>10 / Bc>14 / Dc>3"))
    for name, ts in groups.items():
        if not ts:
            print("%-11s —— 无文件" % name)
            continue
        s = summarize(ts)
        res[name] = s
        print("%-11s %4d %-14s %-14s %-14s   %5.1f%% / %5.1f%% / %5.1f%%"
              % (name, s["n"],
                 "%.2f/%s" % (s["Bc"]["p50"], s["Bc"]["max"]),
                 "%.2f/%s" % (s["Dc"]["p50"], s["Dc"]["max"]),
                 s["A"]["max"],
                 s["gtBc_10_pct"], s["gtBc_14_pct"], s["gtDc_3_pct"]))

    # 场景 × 装置（只看 Bc，诊断主看这条）
    print("\n池内 Bc（中位/最大值）按场景 × 装置：")
    scen = {}
    for dev in ("n13", "n14"):
        for sc in ("s1", "s2", "s3", "s4", "s5"):
            ts = read_samples("pool_200/%s%s_*.md" % (sc, dev))
            if not ts:
                continue
            s = summarize(ts)
            scen["%s/%s" % (sc, dev)] = s
            print("  %-9s n=%2d  Bc P50 %5.2f  max %5.2f  >10 %3.0f%%   Dc max %5.2f"
                  % (SCENES[sc] + "/" + dev[1:], s["n"], s["Bc"]["p50"], s["Bc"]["max"],
                     s["gtBc_10_pct"], s["Dc"]["max"]))
    res["_scenario"] = scen

    if a.json:
        (ROOT / "results" / "defect_axes.json").write_text(
            json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
        print("\n→ results/defect_axes.json")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
