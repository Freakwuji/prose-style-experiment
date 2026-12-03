# -*- coding: utf-8 -*-
"""一次性探针：Bc（无主小句）阈值取 10 还是 14，实际影响多少。

复用判者线 `code/aux_defects.py` 的 `detect()`（无主小句 = 小句≤15 汉字、前 10 字无主语词、
首字为动词表成员或以「了/满/完/掉」结尾），在四份语料上算 Bc 密度（每千汉字）：
  1) 四位真人作者：800 字滑窗（与 R178 同口径）；
  2) 本项目池内 200 份（N13/N14）；
  3) R101 样本（已知人评输的那一档）；
  4) 其余生成臂（r109/r147/r145/r28/r44 等，用于对照）。

输出：results/bc_threshold_probe.json + 终端表。

依赖：`code/aux_defects.py`、`code/aux_r160.py`（判者线文件，本仓库未跟踪）；缺失时直接 ImportError。
本脚本只读文件、零模型调用。
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

from aux_defects import detect  # noqa: E402
from aux_r160 import CJK        # noqa: E402
from split_liucixin import SRC  # noqa: E402

WIN, MINHZ, CAP = 800, 700, 150
AUTH = {
    "何夕": ROOT / "作品" / "何夕科幻小说合集（TXT）",
    "王晋康": ROOT / "作品" / "_H带外部" / "王晋康",
    "韩松": ROOT / "作品" / "韩松",
}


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
    res = {}
    # 刘慈欣：整册 txt
    liu = windows_of_stream(read_any(SRC))
    res["刘慈欣"] = liu
    for a, d in AUTH.items():
        ws = []
        for f in sorted(d.rglob("*.txt")):
            stream = "".join(p for p in re.split(r"\n+", read_any(f)) if p.strip())
            ws += windows_of_stream(stream, cap=CAP - len(ws))
            if len(ws) >= CAP:
                break
        res[a] = ws[:CAP]
    return res


def dens(r: dict) -> float:
    return r["n"]["Bc"] * 1000 / max(r["hanzi"], 1)


def stats(name: str, texts: list[str], ths=(10.0, 14.0)) -> dict:
    vals = []
    for t in texts:
        if len(CJK.findall(t)) < 300:
            continue
        vals.append(dens(detect(t)))
    vals.sort()
    n = len(vals)
    row = {"n": n, "p50": vals[n // 2] if n else 0, "p95": vals[int(n * 0.95)] if n else 0,
           "max": vals[-1] if n else 0}
    for th in ths:
        row["gt%.0f" % th] = sum(1 for v in vals if v > th)
        row["pct%.0f" % th] = round(100.0 * row["gt%.0f" % th] / max(n, 1), 2)
    return row


def files_of(pattern: str) -> list[str]:
    out = []
    for f in sorted((ROOT / "results").glob(pattern)):
        if f.is_file() and f.suffix == ".md":
            out.append(f.read_text(encoding="utf-8", errors="replace"))
        elif f.is_dir():
            for g in f.glob("*.md"):
                out.append(g.read_text(encoding="utf-8", errors="replace"))
    return out


def main() -> None:
    res = {"note": "Bc 密度每千汉字；真人为 800 字滑窗（R178 口径），样本为整篇"}
    hw = human_windows()
    for a, ws in hw.items():
        res[a] = stats(a, ws)
        print("%-6s n=%3d  P50 %.2f  P95 %.2f  max %5.2f  >10: %3d (%.1f%%)  >14: %3d (%.1f%%)"
              % (a, res[a]["n"], res[a]["p50"], res[a]["p95"], res[a]["max"],
                 res[a]["gt10"], res[a]["pct10"], res[a]["gt14"], res[a]["pct14"]))

    groups = {
        "池 N13": files_of("pool_200/s*n13_*.md"),
        "池 N14": files_of("pool_200/s*n14_*.md"),
        "R101": files_of("samples_r97/s*n12.md"),
        "其它臂": (files_of("samples_r109*/**/*.md") + files_of("samples_r28*/**/*.md")
                 + files_of("samples_r44*/**/*.md")),
    }
    print()
    for name, texts in groups.items():
        if not texts:
            print("%-8s —— 无文件" % name)
            continue
        res[name] = stats(name, texts)
        r = res[name]
        print("%-8s n=%3d  P50 %.2f  P95 %.2f  max %5.2f  >10: %3d (%.0f%%)  >14: %3d (%.0f%%)"
              % (name, r["n"], r["p50"], r["p95"], r["max"], r["gt10"], r["pct10"], r["gt14"], r["pct14"]))

    (ROOT / "results" / "bc_threshold_probe.json").write_text(
        json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
    print("\n→ results/bc_threshold_probe.json")


if __name__ == "__main__":
    main()
