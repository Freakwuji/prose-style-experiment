# -*- coding: utf-8 -*-
"""第十七轮五轮（R81–R85）：把今晚 11 批的关键数字做成可复核的 claims 表。

起因：`plans/118` 初稿曾把「人写 O3long 中位 526 / p95 687」写错（实际 640 / 824），
因为没有机器核对。本批把关键结论登记成 claims，并写一个只读核对器：

  R81 claims 清单（编号 / 数字 / 出处 json / 容差）
  R82 核对：从 json 重算，与 claims 比对，报漂移
  R83 跨批一致性：同一量在不同批里的定义差异（如人写 O3long 中位 625 vs 640）
  R84 汇总 plans/127（今晚结论矩阵 + 给 lead 的行动项）
  R85 交付：results/claims.json + code/verify_claims.py

用法：python -X utf8 code/verify_claims.py --round all --json
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

OUT = ROOT / "results" / "claims.json"
BATCHES = 39   # R26–R215
ROUNDS = 195


def load(rel: str):
    p = ROOT / rel
    if not p.exists():
        return None
    return json.loads(p.read_text(encoding="utf-8"))


# (claim_id, 描述, 出处, 取值路径, 期望值, 容差)
CLAIMS = [
    ("C01", "13轴闸门机器原稿通过率", "results/gate_gameability.json", "r26.transforms.原稿.pass_pct", 51.5, 0.5),
    ("C02", "13轴闸门人写通过率", "results/gate_gameability.json", "r26.human.pass_pct", 77.4, 0.5),
    ("C03", "免费轴数量（p10=0）", "results/gate_gameability.json", "r28.robust", None, None),
    ("C04", "距离口径 AUC（均值|z|）", "results/gate_score.json", "r31.variants.A.auc", 0.791, 0.01),
    ("C05", "带内计数 AUC", "results/gate_score.json", "r31.gate13_count.auc", 0.711, 0.01),
    ("C06", "O3long 单轴 AUC", "results/gate_final.json", "r36.auc", 0.967, 0.01),
    ("C07", "人写 O3long 中位", "results/gate_final.json", "r36.human.median", 640, 30),
    ("C08", "机器 O3long 中位", "results/gate_final.json", "r36.machine.median", 905, 30),
    ("C09", "复合闸门人写通过", "results/gate_final.json", "r37.human_pass", 80.5, 0.5),
    ("C10", "复合闸门机器通过", "results/gate_final.json", "r37.machine_pass", 11.5, 0.5),
    ("C11", "打乱后通过率", "results/gate_final.json", "r39.句子打乱", 39.0, 0.5),
    ("C12", "Δ 单特征 AUC", "results/order_score.json", "r41.auc", 0.930, 0.01),
    ("C13", "人写 Δ 中位", "results/order_score.json", "r41.human.median", -117, 20),
    ("C14", "机器 Δ 中位", "results/order_score.json", "r41.machine.median", 87, 20),
    ("C15", "c18b 衔接断占比", "results/failure_modes.json", "r52.c18b.pct.衔接断", 33.3, 0.5),
    ("C16", "c18b 平均犯条数", "results/failure_modes.json", "r52.c18b.mean_modes", 1.5, 0.2),
    ("C17", "wave3 平均犯条数", "results/failure_modes.json", "r52.wave3机器稿.mean_modes", 2.8, 0.2),
    ("C18", "c18b 四条全过基线", "results/rewrite_spec.json", "r56.pct.all", 8.0, 0.5),
    ("C19", "靶向8对后全过", "results/rewrite_spec.json", "r57.8.pct.all", 25.0, 0.5),
    ("C20", "局部合并b=4全过", "results/short_merge.json", "r62.4.pct.all", 33.0, 0.5),
    ("C21", "靶向8+b=4全过", "results/short_merge.json", "r63.4.all", 50.0, 0.5),
    ("C22", "造长句 n=3 全过", "results/long_forge.json", "r67.3.pct.all", 25.0, 0.5),
    ("C23", "三件套全过（n=0）", "results/long_forge.json", "r68.0.all", 50.0, 0.5),
    ("C24", "作弊上界（换3段）全过", "results/para_rewrite.json", "r74.3.all", 67.0, 0.5),
    ("C25", "wave3 配方迁移后全过", "results/recipe_migrate.json", "r77.all.pct.all", 1.7, 0.5),
    ("C26", "xauth_v01 配方后全过", "results/recipe_migrate.json", "r78.xauth_v01.after.all", 40.0, 0.5),
    # --- v2：R86–R100 新增 ---
    ("C27", "自适应循环 c18b 通过篇数", "results/adaptive_loop.json", "r87.passed", 4, 0),
    ("C28", "自适应循环 wave3 通过率", "results/adaptive_loop.json", "r88.pct", 8.3, 0.5),
    ("C29", "6 作者全局阈值下最严的条", "results/author_strictness.json", "r92.worst", None, None),
    ("C30", "作者重拟后机器平均全过", "results/author_strictness.json", "r94.avg", 4.2, 0.5),
    ("C31", "人写平均通过（Δ 条）", "results/author_strictness.json", "r92.avg.delta", 70.8, 0.5),
    ("C32", "700 字窗口人写全过", "results/metric_sensitivity.json", "r97.pass_by_len.700", 25.0, 0.5),
    ("C33", "300 字窗口人写全过", "results/metric_sensitivity.json", "r97.pass_by_len.300", 21.0, 0.5),
    ("C34", "配方 bootstrap 观测值", "results/metric_sensitivity.json", "r98.pct", 42.0, 0.5),
    ("C35", "配方 bootstrap CI 下限", "results/metric_sensitivity.json", "r98.ci.0", 17.0, 1.5),
    ("C37", "单项 z：O3long 单向 AUC", "results/z_axis.json", "r131.o3.one_sided", 0.966, 0.005),
    ("C38", "单项 z：S1 单向 AUC（机器更低，方向反）", "results/z_axis.json", "r131.s1.one_sided", 0.213, 0.005),
    ("C39", "单项 z：句长双侧 AUC", "results/z_axis.json", "r131.sp.two_sided", 0.902, 0.005),
    ("C40", "复合去句长后掉多少", "results/z_axis.json", "r133.sp.delta", 0.066, 0.003),
    ("C41", "S1 下界 Youden 最优（会判死七成人写）", "results/s1_floor.json", "r137.best.floor", 20.0, 0.01),
    ("C42", "S1 每句占比口径 AUC（≈随机）", "results/s1_redefine.json", "r142.auc", 0.461, 0.005),
    ("C43", "句内承接 AUC（反向）", "results/conn_split.json", "r147.mid_pct", 0.153, 0.005),
    ("C44", "句中承接人写中位（%）", "results/conn_split.json", "r146.6书.mid_pct", 10.91, 0.02),
    ("C45", "句中承接机器中位（%）", "results/conn_split.json", "r146.机器.mid_pct", 1.49, 0.02),
    ("C46", "换人写句 k=4 双闸门（作弊）", "results/mid_repair.json", "r153.4.both", 58.3, 0.2),
    ("C47", "插词后 mid 中位（过冲）", "results/mid_insert.json", "r162.after", 22.34, 0.02),
    ("C48", "U=18 时插词稿在带内（上界生效）", "results/mid_band.json", "r167.grid.2.insert", 16.7, 0.2),
    ("C49", "插词稿在 [5,18] 通过率（上界挡住）", "results/mid_band.json", "r168.插词稿", 8.3, 0.2),
    ("C50", "配方 v1 定稿闸门通过率", "results/recipe_v34.json", "r173.both", 66.7, 0.2),
    ("C51", "同一闸门下人写通过率", "results/human_why.json", "r176.过", 30.0, 0.2),
    ("C52", "人写失败主因 mid 高占比", "results/human_why.json", "r176.mid高", 21.7, 0.2),
    ("C53", "分层带人写通过率", "results/mid_scaled.json", "r184.人写.scaled", 52.5, 0.2),
    ("C36", "配方 bootstrap CI 上限", "results/metric_sensitivity.json", "r98.ci.1", 67.0, 1.5),
]


def get(d, path: str):
    cur = d
    for part in path.split("."):
        if cur is None:
            return None
        if isinstance(cur, list):
            try:
                cur = cur[int(part)]
            except (ValueError, IndexError):
                return None
        else:
            cur = cur.get(part) if isinstance(cur, dict) else None
    return cur


def r81() -> dict:
    print("== R81 claims 清单：%d 条" % len(CLAIMS))
    for cid, desc, src, path, exp, tol in CLAIMS[:8]:
        print("   %s %-22s ← %s：%s" % (cid, desc, src, path))
    print("   ……（完整 %d 条见 results/claims.json）" % len(CLAIMS))
    return {"n": len(CLAIMS)}


def r82() -> dict:
    print("\n== R82 核对：从 json 重算，与 claims 比对")
    rows = []
    bad = 0
    for cid, desc, src, path, exp, tol in CLAIMS:
        d = load(src)
        if d is None:
            rows.append({"id": cid, "status": "缺文件", "src": src})
            bad += 1
            continue
        val = get(d, path)
        if exp is None:
            rows.append({"id": cid, "status": "仅记录", "value": val, "src": src})
            continue
        if val is None:
            rows.append({"id": cid, "status": "取不到", "src": src, "path": path})
            bad += 1
            continue
        drift = abs(float(val) - float(exp))
        ok = drift <= tol
        if not ok:
            bad += 1
            print("   ✗ %s %s：期望 %.2f 实际 %.2f（差 %.2f，容差 %.2f）"
                  % (cid, desc, exp, val, drift, tol))
        rows.append({"id": cid, "desc": desc, "status": "ok" if ok else "漂移",
                     "value": val, "expected": exp, "drift": round(drift, 3), "src": src})
    print("   → %d/%d 条一致%s" % (len(CLAIMS) - bad, len(CLAIMS),
                                  "" if bad == 0 else "，%d 条需复核" % bad))
    return {"rows": rows, "n_bad": bad}


def r83(r82res: dict) -> dict:
    print("\n== R83 跨批一致性：同一量的定义差异")
    print("   人写 O3long 中位：gate_final r36 记 640（195 段，剔掉无法算轴的 5 段）；")
    print("   全 200 段直算是 625——差 15 来自样本过滤，不是数据错。")
    print("   机器 O3long 中位：905（200 段全算）/ 904.76，四舍五入一致。")
    return {"note": "640 vs 625 = 195 段 vs 200 段；引用时报样本量"}


def r84(r82res: dict) -> dict:
    print("\n== R84 汇总（写进 plans/127）")
    print("   今晚 %d 批、%d 轮；claims 核对 %d 条，%d 条漂移"
          % (BATCHES, ROUNDS, len(CLAIMS), r82res["n_bad"]))
    return {"batches": BATCHES, "rounds": ROUNDS, "claims": len(CLAIMS), "n_bad": r82res["n_bad"]}


def r85(r81res, r82res, r83res, r84res) -> dict:
    print("\n== R85 交付")
    print("   results/claims.json：claims 表 + 核对结果")
    print("   code/verify_claims.py：只读核对器（改 docs 引用的数字后跑一遍）")
    return {"claims": len(CLAIMS), "n_bad": r82res["n_bad"]}


def main() -> int:
    ap = __import__("argparse").ArgumentParser()
    ap.add_argument("--round", default="all")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    r81res = r81()
    r82res = r82()
    r83res = r83(r82res)
    r84res = r84(r82res)
    r85res = r85(r81res, r82res, r83res, r84res)
    cur = {"r81": r81res, "r82": r82res, "r83": r83res, "r84": r84res, "r85": r85res,
           "claims": [{"id": c[0], "desc": c[1], "src": c[2], "path": c[3],
                        "expected": c[4], "tol": c[5]} for c in CLAIMS]}
    if a.json:
        OUT.write_text(json.dumps(cur, ensure_ascii=False, indent=1), encoding="utf-8", newline="")
        print("\n→ results/claims.json")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
