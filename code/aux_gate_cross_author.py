# -*- coding: utf-8 -*-
"""辅助侧 R178：缺陷闸门的**跨作者**特异性（零判者调用）。

§22.3 的遗留边界：「300 个窗口全部来自刘慈欣一人，推广到其他作者前必须重测」。
本轮用同类型科幻的另外三位作者（何夕、王晋康、韩松）重测 §22 的校准结果：
  旧配置 A>0 / 新配置 A>2.5，配合 Bc>10、Dc>3，看窗口级假阳性率是否仍受控。

判读标准（事先定好，避免事后找说法）：
  新配置在每位作者身上的「任一闸门触发」率 ≤5% ⇒ 闸门可跨作者使用；
  若某位作者 >10% ⇒ 该阈值只对刘慈欣成立，必须按作者调或降级为「多作者共用宽阈值」。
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
from aux_r160 import CJK  # noqa: E402

OLD = {"A": 0.0, "Bc": 10.0, "Dc": 3.0}
NEW = {"A": 2.5, "Bc": 10.0, "Dc": 3.0}
CAP = 150          # 每位作者最多取多少窗口
WIN, MINHZ = 800, 700

SRC = {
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


def windows(author: str) -> list[str]:
    """跨段拼接后滑窗（这三位作者的段普遍短，逐段切会切不出 800 字窗口）。"""
    out: list[str] = []
    for f in sorted(SRC[author].rglob("*.txt")):
        stream = "".join(p for p in re.split(r"\n+", read_any(f)) if p.strip())
        if len(CJK.findall(stream)) < WIN:
            continue
        for i in range(0, len(stream) - WIN, WIN // 2):
            seg = stream[i:i + WIN]
            if len(CJK.findall(seg)) >= MINHZ:
                out.append(seg)
                if len(out) >= CAP:
                    return out
    return out


def dens(r: dict, k: str) -> float:
    return r["n"][k] * 1000 / max(r["hanzi"], 1)


def fired(r: dict, gate: dict) -> list[str]:
    return [k for k, th in gate.items() if dens(r, k) > th]


def main() -> None:
    res = {}
    print(f"{'作者':6s} {'窗口':>4s} {'A:P95/max':>11s} {'Bc:P95/max':>11s} {'Dc:P95/max':>11s} {'旧FP':>6s} {'新FP':>6s}")
    for author in SRC:
        ws = windows(author)
        if not ws:
            print(f"{author:6s} —— 无可用窗口（编码或长度问题）")
            continue
        rows = [detect(w) for w in ws]
        n = len(rows)
        stat = {}
        for k in ("A", "Bc", "Dc"):
            vs = sorted(dens(r, k) for r in rows)
            stat[k] = (vs[int(.95 * (n - 1))], vs[-1])
        old = sum(1 for r in rows if fired(r, OLD)) / n
        new = sum(1 for r in rows if fired(r, NEW)) / n
        res[author] = {"n": n, "p95_max": stat, "fp_old": old, "fp_new": new}
        print(f"{author:6s} {n:4d} {stat['A'][0]:5.2f}/{stat['A'][1]:5.2f} "
              f"{stat['Bc'][0]:5.2f}/{stat['Bc'][1]:5.2f} {stat['Dc'][0]:5.2f}/{stat['Dc'][1]:5.2f} "
              f"{old:6.1%} {new:6.1%}")

    print("\n判读：")
    bad = [a for a, v in res.items() if v["fp_new"] > 0.10]
    if not res:
        print("  ❌ 无数据")
    elif not bad:
        print("  ✅ 新配置在全部作者上 ≤10%，闸门可跨作者使用（读取上表逐项看是否 ≤5%）")
    else:
        print(f"  ❌ 阈值只对刘慈欣成立：{bad} 的新配置误报 >10%")
    (ROOT / "results" / "aux_gate_cross_author.json").write_text(
        json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
    print("\n→ results/aux_gate_cross_author.json")


if __name__ == "__main__":
    main()
