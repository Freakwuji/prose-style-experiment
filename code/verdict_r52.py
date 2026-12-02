# -*- coding: utf-8 -*-
"""R40（零 API）：按 plans/44 预注册规则判定 c vs t 的复现结果。

预注册 H1 = 「右臂（t）更胜」，故单侧 p 取 t 胜数的上尾；
两侧分化极大时（|A位-B位| ≥ 40 个百分点）同时标注"位置偏置与偏好非可加"警告。
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
from scipy.stats import binomtest  # noqa: E402

P52 = ROOT / "results" / "program_r52.json"
P51 = ROOT / "results" / "program_r51.json"


def summary(p: Path, rnd: str) -> dict | None:
    if not p.exists():
        return None
    d = json.loads(p.read_text(encoding="utf-8")).get("data", {})
    return d.get(rnd, {}).get("summary")


def judge(s: dict | None) -> dict | None:
    if not s or not s.get("n"):
        return None
    (aw, an), (bw, bn) = s["A位"], s["B位"]
    n = s["n"]
    cw = aw + bw                                    # 左臂（c）胜数
    t_win = n - cw                                  # 右臂（t）胜数
    p_t = binomtest(t_win, n, .5, alternative="greater").pvalue
    p_c = binomtest(cw, n, .5, alternative="greater").pvalue
    est = s["校正胜率"]
    if est <= .35 and p_c < .05:
        v = "c>t 成立"
    elif est >= .65 and p_t < .05:
        v = "t>c 成立"
    else:
        v = "测不出"
    warn = ""
    if an and bn:
        gap = abs(aw / an - bw / bn)
        if gap >= .40:
            warn = f"⚠ 两侧差 {gap:.0%}（位置偏置与偏好不可加，校正值仅供参考）"
    return {"c胜率": est, "n": n, "p_t": p_t, "p_c": p_c, "verdict": v,
            "A位": s["A位"], "B位": s["B位"], "warn": warn}


def main() -> int:
    rows = [
        ("R38 复现 deepseek", summary(P52, "R38")),
        ("R39 复现 qwen", summary(P52, "R39")),
        ("R30 旧读 deepseek", summary(P51, "R30")),
        ("R34 旧读 qwen", (summary(P51, "R34") or {}).get("ct")),
        ("R41 t vs r44", summary(P52, "R41")),
    ]
    print(f"{'轮次':<22}{'c胜率':>9}{'n':>5}{'p(t胜上尾)':>12}  判定")
    out = {}
    for name, s in rows:
        r = judge(s)
        if not r:
            print(f"{name:<22}{'—':>9}{0:>5}{'—':>12}  无数据")
            continue
        print(f"{name:<22}{r['c胜率']:>8.1%}{r['n']:>5}{r['p_t']:>12.4f}  {r['verdict']}")
        if r["warn"]:
            print(f"    {r['warn']}")
        out[name] = r

    print("\n--- 判者一致性（按预注册规则）---")
    a, b = out.get("R38 复现 deepseek"), out.get("R39 复现 qwen")
    if a and b:
        va, vb = a["verdict"], b["verdict"]
        if va == vb == "测不出":
            print("  两个判者都判「测不出」⇒ **提示词级差异不在判者分辨力内**；"
                  "R34 的「t 胜 73%」不复现，判为位置偏置下的伪信号。")
        elif va == vb:
            print(f"  两个判者同向且都过线 ⇒ **{va}**")
        elif "测不出" in (va, vb):
            print(f"  一个过一个不过（{va} / {vb}）⇒ **判者依赖**，不写成一般结论")
        else:
            print(f"  方向相反（{va} / {vb}）⇒ **不得裁决**")
    (ROOT / "results" / "verdict_r52.json").write_text(
        json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print("\n→ results/verdict_r52.json")
    return 0


if __name__ == "__main__":
    sys.exit(main())
