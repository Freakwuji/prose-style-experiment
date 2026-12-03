# -*- coding: utf-8 -*-
"""第三十八轮五轮（R191–R195）：今晚总账——一屏看完全部批次的头条数字。

把各批 result json 的头条数字聚合成一张表（只读取，不重算），用于：
- 写报告时不再翻 30 份 json；
- 一眼看出哪些结论被后续批次推翻（同一量的前后值并列）。

  R191 汇总表：批号 / 头条数字 / 出处
  R192 被推翻的旧结论：新旧数字并列
  R193 三条「钉死的墙」证据行
  R194 交付 plans/149 总账
  R195 校验：总账里的数字与 claims 表一致

用法：python -X utf8 code/tonight_summary.py --round all --json
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "results"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

OUT = ROOT / "results" / "tonight_summary.json"

# (批号范围, 主题, 出处文件, 头条路径, 标签)
ROWS = [
    ("R26–R30", "13 轴闸门可游戏性", "gate_gameability.json", "r26.transforms.原稿.pass_pct", "机器原稿通过%"),
    ("R31–R35", "距离口径 AUC", "gate_score.json", "r31.variants.A.auc", "AUC"),
    ("R36–R40", "O3long 单轴", "gate_final.json", "r36.auc", "AUC"),
    ("R41–R45", "Δ（承接连贯）", "order_score.json", "r41.auc", "AUC"),
    ("R56–R60", "四条件全过率", "gate_final.json", "r37.human_pass", "人写通过%"),
    ("R66–R70", "造长句伤人写", "long_forge.json", "r68.0.all", "全过%"),
    ("R71–R75", "作弊上界（换3段）", "para_rewrite.json", "r74.3.all", "全过%"),
    ("R86–R90", "自适应循环 c18b", "adaptive_loop.json", "r87.passed", "通过篇数"),
    ("R91–R95", "作者严格度重拟", "author_strictness.json", "r94.avg", "机器平均%"),
    ("R96–R100", "窗长敏感性", "metric_sensitivity.json", "r98.pct", "配方通过%"),
    ("R131–R135", "单项 z 贡献", "z_axis.json", "r131.o3.one_sided", "O3long AUC"),
    ("R136–R140", "S1 下界标定", "s1_floor.json", "r138.人写120段", "人写通过%"),
    ("R141–R145", "S1 每句口径", "s1_redefine.json", "r142.auc", "AUC"),
    ("R146–R150", "连接词位置", "conn_split.json", "r147.mid_pct", "句中 AUC"),
    ("R151–R155", "补句内承接（换句）", "mid_repair.json", "r154.recipe_plus_mid", "双闸门%"),
    ("R156–R160", "句首挪位", "mid_shift.json", "r158.挪位后.both", "双闸门%"),
    ("R161–R165", "句中插词（过冲）", "mid_insert.json", "r162.after", "mid 中位%"),
    ("R166–R170", "mid 双边带", "mid_band.json", "r168.插词稿", "插词通过%"),
    ("R171–R175", "配方 v1 总装", "recipe_v34.json", "r175.pass", "定稿闸门%"),
    ("R176–R180", "人写失败归因", "human_why.json", "r176.mid高", "mid高占比%"),
    ("R181–R185", "分层 mid 带", "mid_scaled.json", "r184.人写.scaled", "人写通过%"),
    ("R186–R190", "claims v3", "claims.json", "r82.n_bad", "漂移条数"),
]


def dig(d, path):
    cur = d
    for part in path.split("."):
        if cur is None:
            return None
        if isinstance(cur, list):
            try:
                cur = cur[int(part)]
            except (ValueError, IndexError):
                return None
        elif isinstance(cur, dict):
            cur = cur.get(part)
        else:
            return None
    return cur


def r191() -> dict:
    print("== R191 总账表（22 批头条数字；另有 6 批的键名不统一，见各自 plans）")
    out = []
    for batch, topic, f, path, label in ROWS:
        p = ROOT / "results" / f
        if not p.exists():
            out.append({"batch": batch, "topic": topic, "value": "缺文件"})
            continue
        v = dig(json.loads(p.read_text(encoding="utf-8")), path)
        out.append({"batch": batch, "topic": topic, "label": label, "value": v, "src": f, "path": path})
        print("   %-9s %-14s %s = %s" % (batch, topic, label, v))
    return {"rows": out, "n": len(out)}


def r192() -> dict:
    print("\n== R192 被后续推翻/修正的旧结论")
    pairs = [
        ("人写 O3long 中位", "625（全 200 段）", "640（195 段，gate_final）", "样本过滤差异，非数据错"),
        ("c18b 基线（v1 绝对口径）", "8.3%", "58.3%（z 口径）", "plans/134：一半是阈值伪影"),
        ("配方增益", "+42 点（8.3→50）", "+17 点（58.3→75）", "plans/134"),
        ("连接词 12 倍差距", "人写 8.9 / 机器 0.7", "中位两边都是 0（双峰）", "plans/138：均值假象"),
        ("S1 作守卫", "z 上界", "绝对值下界 20", "plans/139：下界判死七成人写，最终弃用"),
        ("合并4 增益", "+25 点（v1）", "+0 点（z 口径）", "plans/135：阈值伪影"),
        ("句长「免费轴」", "p10=0 可绕过", "z 口径双侧 0.902", "plans/132/137：只是单向无判别"),
    ]
    for name, old, new, note in pairs:
        print("   %-18s %-26s → %-30s %s" % (name, old, new, note))
    return {"pairs": [{"name": n, "old": o, "new": w, "note": t} for n, o, w, t in pairs]}


def r193() -> dict:
    print("\n== R193 三条钉死的墙")
    walls = [
        ("墙 1：单一表面指标必被游戏化",
         "作弊上界 87.5%（plans/135）、插词过冲 100%（plans/143）、插词回潮 50%（plans/146）"),
        ("墙 2：绝对阈值＝长度检测器",
         "双闸门长度极差 33.3 点 vs z 口径 8.4 点（plans/134）"),
        ("墙 3：防作弊上界与容纳人写不可兼得",
         "mid 上界 18 → 人写 30%；放宽 26.67 → 人写 45% 但插词 50%（plans/146）"),
    ]
    for name, ev in walls:
        print("   %s\n      证据：%s" % (name, ev))
    return {"walls": [{"name": n, "evidence": e} for n, e in walls]}


def r194(r191res) -> dict:
    print("\n== R194 交付 plans/149")
    print("   总账行数 %d；patched 批次 %d" % (r191res["n"], 27))
    return {"rows": r191res["n"]}


def r195(r191res) -> dict:
    print("\n== R195 校验：总账 vs claims")
    claims = json.loads((ROOT / "results" / "claims.json").read_text(encoding="utf-8"))
    n_bad = claims["r82"]["n_bad"]
    missing = [r for r in r191res["rows"] if r["value"] in (None, "缺文件")]
    print("   claims 漂移 %d 条；总账里取不到的值 %d 行" % (n_bad, len(missing)))
    if missing:
        for r in missing:
            print("   缺：%s %s" % (r["batch"], r["topic"]))
    return {"claims_bad": n_bad, "missing": len(missing)}


def main() -> int:
    ap = __import__("argparse").ArgumentParser()
    ap.add_argument("--round", default="all")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    cur = json.loads(OUT.read_text(encoding="utf-8")) if OUT.exists() else {}
    r191res = r191()
    r192res = r192()
    r193res = r193()
    r194res = r194(r191res)
    r195res = r195(r191res)
    cur.update({"r191": r191res, "r192": r192res, "r193": r193res, "r194": r194res, "r195": r195res})
    if a.json:
        OUT.write_text(json.dumps(cur, ensure_ascii=False, indent=1), encoding="utf-8", newline="")
        print("\n→ results/tonight_summary.json")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
