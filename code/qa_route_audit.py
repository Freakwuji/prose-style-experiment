# -*- coding: utf-8 -*-
"""既有臂的路由/节流审计（只读，零调用）。

动机：`plans/331` 发现 `gen_pool_n19.py` 会在活动路由失败时**静默回退到官方路由**，
而 `meta.json` 不记录 route ⇒ 无法逐份归属。本脚本用**节流代理指标**做旁证：

  实际每份耗时 = 臂内时间跨度 / 份数
  模型延迟     = meta.json 的 `seconds` 中位
  节流倍数     = 实际每份耗时 × 并发 / 模型延迟

活动路由在 429 压力下每轮只出 1–4 份并退避 65s ⇒ 节流倍数会远大于 1。
无节流（回退到官方或活动路由顺畅）⇒ 倍数接近 1（受并发影响）。

**注意**：并发数没有记录在 meta 里，所以倍数只作**相对排序**用，不做绝对判定。

用法：
  python -X utf8 code/qa_route_audit.py                # 全部 a_* 臂，按节流倍数升序
  python -X utf8 code/qa_route_audit.py --min 100 --json qa_route_audit
"""
from __future__ import annotations

import argparse
import glob
import json
import pathlib
import re
import statistics as st

TS = re.compile(r"(\d{4})-(\d{2})-(\d{2})T(\d{2}):(\d{2}):(\d{2})")


def parse_ts(s: str):
    m = TS.search(s or "")
    if not m:
        return None
    y, mo, d, h, mi, se = (int(x) for x in m.groups())
    return ((y, mo, d, h, mi, se), y * 372 * 86400 + mo * 31 * 86400 + d * 86400 + h * 3600 + mi * 60 + se)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--min", type=int, default=40)
    ap.add_argument("--json", default="")
    a = ap.parse_args()

    rows = []
    for d in sorted(glob.glob("results/pool_n19/a_*")):
        p = pathlib.Path(d)
        if not p.is_dir():
            continue
        metas = sorted(glob.glob(str(p / "*.meta.json")))
        if len(metas) < a.min:
            continue
        secs, tss = [], []
        for m in metas:
            try:
                j = json.loads(pathlib.Path(m).read_text(encoding="utf-8"))
            except Exception:
                continue
            if isinstance(j.get("seconds"), (int, float)):
                secs.append(float(j["seconds"]))
            t = parse_ts(j.get("generated_at", ""))
            if t:
                tss.append(t[1])
        if not secs or len(tss) < 2:
            continue
        span = max(tss) - min(tss)
        n = len(metas)
        actual = span / n if n else 0
        med = st.median(secs)
        rows.append(
            dict(
                tag=p.name,
                n=n,
                span_s=round(span, 1),
                docs_per_min=round(n / (span / 60), 2) if span else 0.0,
                med_seconds=round(med, 2),
                ratio=round(actual / med, 2) if med else 0.0,
            )
        )

    rows.sort(key=lambda r: r["ratio"])
    print("%-28s %4s %9s %10s %9s %7s" % ("臂", "n", "跨度s", "份/分", "延迟s", "倍数"))
    for r in rows:
        print(
            "%-28s %4d %9.0f %10.2f %9.2f %7.2f"
            % (r["tag"], r["n"], r["span_s"], r["docs_per_min"], r["med_seconds"], r["ratio"])
        )
    print("\n共 %d 条臂（n>=%d）。倍数≈1 ⇒ 基本无节流；倍数大 ⇒ 被 429 退避拉长。" % (len(rows), a.min))
    if rows:
        print(
            "中位倍数 %.2f；最小 %.2f（%s）；最大 %.2f（%s）"
            % (
                st.median([r["ratio"] for r in rows]),
                rows[0]["ratio"],
                rows[0]["tag"],
                rows[-1]["ratio"],
                rows[-1]["tag"],
            )
        )

    if a.json:
        o = pathlib.Path("results") / (a.json.replace(".json", "") + ".json")
        o.write_text(json.dumps(rows, ensure_ascii=False, indent=2), encoding="utf-8")
        print("落盘：%s" % o)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
