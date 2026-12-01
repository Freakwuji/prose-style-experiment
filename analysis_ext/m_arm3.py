# -*- coding: utf-8 -*-
"""M-6：给 P0（判者 0/6 的"故意坏"臂）与 R14 的 M1/M2 测轴，检验测量侧效度。

零生成，只读 results/samples_r14, samples_r15，只写 analysis_ext/out/。
用法：python analysis_ext/m_arm3.py
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
OUT = HERE / "out"
RES = ROOT / "results"
sys.path.insert(0, str(ROOT / "code"))
sys.path.insert(0, str(ROOT / "refs" / "zenodo-24432833" / "core" / "code" / "analysis"))

import measure_batch as mb                                    # noqa: E402
from calibrate_stratum import build_pools, load_hexie         # noqa: E402
from run_batch import author_windows                          # noqa: E402
from split_liucixin import SRC, split_works                   # noqa: E402

KEYS = ["字数", "段数", "段均长", "逗号/句", "句长CV", "引号%", "D", "stance", "emphatic", "char_ttr"]
KEYS9 = [k for k in KEYS if k != "字数"]
TRUNC = 1000
PAT = re.compile(r"^s(?P<scene>\d)(?P<arm>m1|m2|m3|p0)$")
DIRS = (("samples_r15", "r15"), ("samples_r14", "r14"), ("samples_r16", "r16"))
try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass


def load_humans():
    pools = json.loads((RES / "corpus_pools.json").read_text(encoding="utf-8"))
    _, works, _ = split_works(SRC.read_text(encoding="utf-8-sig", errors="replace"))
    by = {w["num"]: w for w in works}
    return author_windows(pools.get("hold_out_nums", []), by) + load_hexie(), build_pools()["Q0"]


def med(vals):
    return float(np.median(vals)) if vals else float("nan")


def summ(rows, pop, band, rband):
    out = {}
    for tag, pre in (("raw", ""), ("trunc", "t_")):
        m = {k: med([r[pre + k] for r in rows]) for k in KEYS}
        out["median_" + tag] = {k: round(v, 3) for k, v in m.items()}
        out["out_band_" + tag] = [k for k in KEYS
                                  if not (band[k][0] <= m[k] <= band[k][1])]
        out["ratio_" + tag] = {k: round(v / pop[tag][k], 3) if pop[tag][k] else None for k, v in m.items()}
    out["out_band_ratio"] = [k for k in KEYS9
                             if not (rband[k][0] <= out["ratio_trunc"][k] <= rband[k][1])]
    out["n"] = len(rows)
    return out


def main() -> int:
    ext = json.loads((OUT / "m_ext.json").read_text(encoding="utf-8"))
    hum, pool = load_humans()
    pop = ext["human"]["pop_median"]
    band = ext["human"]["band_p10_p90"]
    arms = {}
    for dname, name in DIRS:
        d = RES / dname
        if not d.is_dir():
            print(f"[skip] 目录不存在 {dname}")
            continue
        for f in sorted(d.glob("*.md")):
            m = PAT.match(f.stem)
            if not m:
                print(f"[skip] 未识别 {f.name}")
                continue
            txt = f.read_text(encoding="utf-8-sig", errors="replace")
            a = mb.axes(txt, pool)
            t = mb.axes(txt[:TRUNC], pool)
            for k in KEYS:
                a["t_" + k] = t[k]
            arms.setdefault(f"{name}/{m['arm']}", []).append((m["scene"], a))
    res = {}
    for key, lst in arms.items():
        n = len(lst)
        rb = {k: (ext["ratio_band_p5_p95"]["trunc"][str(n)][k] if str(n) in ext["ratio_band_p5_p95"]["trunc"] else [0, 9])
              for k in KEYS9}
        res[key] = summ([r for _, r in lst], pop, band, rb)
        print(f"[{key}] n={n} raw 带外 {len(res[key]['out_band_raw'])} 根：{res[key]['out_band_raw']}")
        print(f"          截断带外 {len(res[key]['out_band_trunc'])} 根：{res[key]['out_band_trunc']}；比值判据 {len(res[key]['out_band_ratio'])} 根")
    out = {"meta": {"trunc": TRUNC, "pipeline": "python analysis_ext/m_arm3.py",
                    "note": "只测样本、不生成；比值带按各臂 n 匹配"},
           "arms": res,
           "ref": {"human_pop": pop, "band": band}}
    (OUT / "m_arm3.json").write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"写入 {OUT/'m_arm3.json'}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
