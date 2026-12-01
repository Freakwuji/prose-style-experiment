# -*- coding: utf-8 -*-
"""流程门（机械可判）：把历史上反复踩的五类问题变成脚本。

只读，不写任何东西。退出码 = 命中条数（0 = 干净）。
用法：python analysis_ext/check_process.py [--verbose]
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
RES = ROOT / "results"
E = json.loads((HERE / "out" / "m_ext.json").read_text(encoding="utf-8"))
KEYS = ["字数", "段数", "段均长", "逗号/句", "句长CV", "引号%", "D", "stance", "emphatic", "char_ttr"]
findings: list[dict] = []


def add(code: str, where: str, msg: str) -> None:
    findings.append({"code": code, "where": where, "msg": msg})


def c1_n_uniform() -> None:
    """同臂同场景重复数必须一致，否则中位数不是同一把尺子。"""
    for arm, rec in E["arms"].items():
        reps = rec.get("reps_per_scene") or {}
        if len(set(reps.values())) > 1:
            add("C1", f"arm {arm}", f"每场景重复数不一致：{reps}")


def c2_axes_covered() -> None:
    """measure_*.json 的汇总必须覆盖全部 10 轴。"""
    for f in sorted(RES.glob("measure_r*.json")):
        try:
            d = json.loads(f.read_text(encoding="utf-8-sig"))
        except Exception as exc:                     # GBK 等编码问题也要报
            add("C2", f.name, f"读取失败（可能是 GBK 编码）：{type(exc).__name__}")
            continue
        best: set[str] = set()

        def walk(o):
            nonlocal best
            if isinstance(o, dict):
                hit = {k for k in o if k in KEYS}
                if len(hit) > len(best):
                    best = hit
                for v in o.values():
                    walk(v)
            elif isinstance(o, list):
                for v in o[:50]:
                    walk(v)

        walk(d)
        if not best:
            add("C2", f.name, "找不到含轴名的汇总块，无法判定覆盖度")
        elif len(best) < len(KEYS):
            add("C2", f.name, f"汇总只覆盖 {len(best)}/10 轴，缺：{'、'.join(sorted(set(KEYS)-best))}")


def c3_chars_unit() -> None:
    """字数轴：臂是整篇、人类是 1000 字窗残长 → 不窗口对齐就不可比。"""
    p90 = E["human"]["len_p90"]
    for arm, rec in E["arms"].items():
        r = rec["chars_median"] / p90
        if r > 1.05:
            add("C3", f"arm {arm}", f"字数中位 {rec['chars_median']:.0f} 是人类窗 P90({p90:.0f}) 的 {r:.2f} 倍，字数轴未对齐")


def c4_side_balance() -> None:
    """盲测包：每个臂出现在甲/乙的次数应大致均衡。"""
    for f in sorted((RES / "blind_keys").glob("*.json")):
        try:
            d = json.loads(f.read_text(encoding="utf-8-sig"))
        except Exception:
            continue
        side: dict[str, dict[str, int]] = {}
        for q, meta in d.items():
            labels = (meta or {}).get("labels") or {}
            if len(labels) != 2:
                continue
            for s, tag in labels.items():
                arm = tag.split("@")[-1] if "@" in tag else tag
                side.setdefault(arm, {"甲": 0, "乙": 0})[s] = side.setdefault(arm, {"甲": 0, "乙": 0}).get(s, 0) + 1
        for arm, c in side.items():
            if c["甲"] == 0 or c["乙"] == 0:
                add("C4", f.name, f"{arm} 全部落在 {max(c, key=c.get)} 位（甲 {c['甲']} / 乙 {c['乙']}）")


def c5_position_control() -> None:
    """偏置可估计：要么有位置对照题，要么是正反双版本（order/var_label）且两序均衡。"""
    for f in sorted((RES / "blind_keys").glob("*.json")):
        try:
            d = json.loads(f.read_text(encoding="utf-8-sig"))
        except Exception:
            continue
        metas = [m for m in d.values() if isinstance(m, dict)]
        has = any(m.get("control") for m in metas)
        if has:
            continue
        swap = [m for m in metas if "order" in m]
        if swap:
            o = [int(m["order"]) for m in swap]
            if o.count(0) != o.count(1):
                add("C5", f.name, f"正反双版本两序不均衡（order0={o.count(0)} / order1={o.count(1)}），偏置不能配对抵消")
            continue
        add("C5", f.name, "无位置对照题（control=true）也不是正反双版本，判者偏置无法估计")


def c6_judge_units() -> None:
    """判读单元数 = 各判者分到的题数之和；少于 16 时显著性几乎不可达。"""
    for f in sorted((RES / "blind_keys").glob("*.json")):
        try:
            d = json.loads(f.read_text(encoding="utf-8-sig"))
        except Exception:
            continue
        a = d.get("_assign")
        if not isinstance(a, dict):
            continue
        units = sum(len(v) for k, v in a.items() if k != "_assign" and isinstance(v, list))
        if units < 16:
            add("C6", f.name, f"判读单元仅 {units}（{len(a)} 位判者×{units // max(1, len(a))} 题）；"
                              f"n={units} 的临界是 0/{units} 或 {units}/{units}，低于项目预注册 n≥16")


def main() -> int:
    c1_n_uniform()
    c2_axes_covered()
    c3_chars_unit()
    c4_side_balance()
    c5_position_control()
    c6_judge_units()
    print(f"{'code':5s} {'位置':28s} 说明")
    print("-" * 100)
    for f in findings:
        print(f"{f['code']:5s} {f['where'][:28]:28s} {f['msg']}")
    print("-" * 100)
    by = {}
    for f in findings:
        by[f["code"]] = by.get(f["code"], 0) + 1
    print("合计", len(findings), "条：", {k: v for k, v in sorted(by.items())} or "无")
    if "--verbose" in sys.argv or len(findings) == 0:
        print("\n各门含义：C1 同臂重复数·C2 全轴覆盖·C3 字数窗口对齐·C4 甲乙均衡·C5 偏置可估计（对照题或正反双版本）·C6 判读单元数")
    return len(findings)


if __name__ == "__main__":
    sys.exit(min(main(), 120))
