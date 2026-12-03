# -*- coding: utf-8 -*-
"""池版收卷报告：按「抽中的组」汇总人评，并给装置级「几份里几份」。

与 `h7_report.py` 的差别：h7 是固定 4 组、每题人人相同；池版每人只看到 10 组中的
一套，**组被抽中的次数不等**，所以：
- 先用答案键把 `pick` 翻成「甲/乙哪一边是机器」；
- 按**装置**汇总胜率（人评测的是「哪段更像人」），并报 Wilson 区间；
- 同时报「每组被抽中几次」，避免把 1 票的组当结论；
- 装置级的「几份里几份」在 `--band` 模式下算：对池里每份生成稿直接跑 13 轴 + 顶针。

用法：
    python -X utf8 code/pool_report.py                    # 只看票
    python -X utf8 code/pool_report.py --band             # 附：池内每份的带内读数
    python -X utf8 code/pool_report.py --tag pool --json
"""
from __future__ import annotations

import argparse
import json
import math
import sys
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import gate_axes as G              # noqa: E402
from probe_anad_vf import rate_vf  # noqa: E402


MIN_VOTES = 6      # 判者侧实测：同一配对 6 次读数才稳定（收件箱 Q4 依据 R195）


def wilson(k: int, n: int) -> tuple[float, float]:
    if n == 0:
        return (0.0, 0.0)
    p = k / n
    z = 1.96
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return (max(0.0, c - h), min(1.0, c + h))


def run_sql(sql: str) -> list[dict]:
    from make_board import rows_of as _r  # 复用同一套执行口径（含 Columns/Rows 解析）
    return _r(sql)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--tag", default="pool")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--band", action="store_true")
    ap.add_argument("--per-item", dest="per_item", action="store_true",
                    help="附逐组登记表（默认只出装置级；单组 n<6 一律标 insufficient）")
    ap.add_argument("--defects", action="store_true",
                    help="附缺陷谱诊断（Bc/Dc/A），只看装置侧、不参与判决")
    a = ap.parse_args()

    idx = json.loads((ROOT / "results" / "pool_index.json").read_text(encoding="utf-8"))["index"]
    keys = {}
    for f in (ROOT / "results" / "eval_keys").glob("pool_v*.json"):
        keys.update(json.loads(f.read_text(encoding="utf-8")))

    rows = run_sql("select uid,item,pick,ord from eval_answers where tag='%s' order by id" % a.tag)
    print("原始判断 %d 条，评者 %d 人" % (len(rows), len({r["uid"] for r in rows})))
    if not rows:
        print("还没有票。分享链接：…/eval/pool/")

    per_item = defaultdict(lambda: Counter())
    for r in rows:
        it = r["item"]
        k = keys.get(it)
        if not k:
            continue
        # pick 是页面上的甲/乙；ord 决定甲乙是否翻转（'0'/'1' 字符串）
        ordv = int(r.get("ord") or 0)
        a_arm, b_arm = k["a"], k["b"]
        side = "a" if ordv == 0 else "b"
        mach_side = "a" if a_arm != "人类" else "b"
        pick = (r.get("pick") or "").strip().lower()
        per_item[it][("机器" if pick == mach_side else "人类")] += 1

    by_dev = defaultdict(lambda: Counter())
    by_scene = defaultdict(lambda: Counter())
    for it, c in per_item.items():
        meta = idx.get(it, {})
        dev = meta.get("device", "?")
        by_dev[dev]["机器"] += c["机器"]
        by_dev[dev]["人类"] += c["人类"]
        by_scene[meta.get("scene", "?")]["机器"] += c["机器"]
        by_scene[meta.get("scene", "?")]["人类"] += c["人类"]

    print("\n== 按装置（机器被选 = 更像人？）")
    print("%-6s %5s %5s %8s %s" % ("装置", "机器", "人类", "机器胜率", "95% CI"))
    for dev, c in sorted(by_dev.items()):
        n = c["机器"] + c["人类"]
        k = c["机器"]
        lo, hi = wilson(k, n)
        print("%-6s %5d %5d %7.1f%% %s" % (dev, k, c["人类"], 100.0 * k / max(n, 1),
                                           "%.1f–%.1f%%" % (100 * lo, 100 * hi) if n else "—"))
    print("\n== 按场景")
    for sc, c in sorted(by_scene.items()):
        n = c["机器"] + c["人类"]
        print("%-8s 机器 %3d / 人类 %3d（机器胜率 %.0f%%）"
              % (sc, c["机器"], c["人类"], 100.0 * c["机器"] / max(n, 1)))

    once = [it for it, c in per_item.items() if sum(c.values()) == 1]
    print("\n组覆盖：被抽中过 %d 组，其中只被看到 1 次的有 %d 组" % (len(per_item), len(once)))
    print("单组默认不下结论（收件箱 Q4）：每组需 ≥%d 票才给方向，否则标 insufficient。" % MIN_VOTES)

    if a.per_item:
        print("\n== 逐组（只作登记，不作结论）")
        print("%-9s %4s %4s %4s  %s" % ("组", "机器", "人类", "n", "状态"))
        for it, c in sorted(per_item.items(), key=lambda kv: -sum(kv[1].values())):
            n = c["机器"] + c["人类"]
            if n < MIN_VOTES:
                state = "insufficient"
            elif c["机器"] == c["人类"]:
                state = "持平"
            else:
                state = "机器占优" if c["机器"] > c["人类"] else "人类占优"
            meta = idx.get(it, {})
            print("%-9s %4d %4d %4d  %s（%s/%s）"
                  % (it, c["机器"], c["人类"], n, state,
                     meta.get("device", "?"), meta.get("scene", "?")))


    if a.band:
        band = {k: {"p10": v["p10"], "p90": v["p90"]}
                for k, v in json.loads((ROOT / "results" / "gate.json")
                                       .read_text(encoding="utf-8"))["bands"]["H"]["stats"].items()}
        print("\n== 池内每份的带内读数（装置级「几份里几份」）")
        stat = defaultdict(Counter)
        for it, meta in idx.items():
            f = ROOT / meta["file"]
            if not f.exists():
                continue
            t = f.read_text(encoding="utf-8", errors="replace")
            ax = G.axes(t)
            n13 = sum(1 for k in G.ALL_AXES if band[k]["p10"] <= ax[k] <= band[k]["p90"])
            anad = rate_vf(t)
            full = n13 == 13 and anad <= 3.5
            stat[meta["device"]][("全过" if full else "未全过")] += 1
            stat[meta["device"]]["n13:" + str(n13)] += 1
        for dev, c in sorted(stat.items()):
            tot = c["全过"] + c["未全过"]
            print("%-6s 全过 H 带 %d/%d 份" % (dev, c["全过"], tot))
            print("       在带数分布：%s" % " ".join(
                "%s:%d" % (k.split(":")[1], v) for k, v in sorted(c.items()) if k.startswith("n13:")))

    if a.defects:
        from defect_axes import rates as d_rates
        print("\n== 缺陷谱诊断（不参与判决；每千汉字）")
        print("%-6s %4s %13s %13s %s" % ("装置", "n", "Bc P50/max", "Dc P50/max", "A max"))
        per = defaultdict(list)
        for it, meta in idx.items():
            f = ROOT / meta["file"]
            if not f.exists():
                continue
            per[meta["device"]].append(d_rates(f.read_text(encoding="utf-8", errors="replace")))
        for dev, rs in sorted(per.items()):
            def col(k):
                v = sorted(r[k] for r in rs)
                return "%.2f/%.2f" % (v[len(v) // 2], v[-1]) if v else "—"
            print("%-6s %4d %-13s %-13s %.2f"
                  % (dev, len(rs), col("Bc"), col("Dc"), max((r["A"] for r in rs), default=0)))
        print("（Bc 只是诊断：>10 会误伤刘慈欣 3.3% 窗口、>14 对 R101 失效，见 plans/90）")

    if a.json:
        (ROOT / "results" / "pool_report.json").write_text(json.dumps(
            {"rows": len(rows), "by_device": {k: dict(v) for k, v in by_dev.items()},
             "by_scene": {k: dict(v) for k, v in by_scene.items()},
             "items_seen": len(per_item), "items_once": len(once)},
            ensure_ascii=False, indent=1), encoding="utf-8")
        print("\n→ results/pool_report.json")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
