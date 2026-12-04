# -*- coding: utf-8 -*-
"""R332 判读：回访表效应为什么在短段格式里消失（判据见 plans/189 §三）。

四格对照：
  c2       长段 + 回访表 + 无标点配额   -> b4_char 205.6（效应存在）
  c5       短段 + 无回访表 + 无标点配额 -> 247.2
  pA       短段 + 回访表 + 有标点配额   -> 250.9/241.1（效应消失）
  rvshort  短段 + 回访表 + 无标点配额   <- 本批，决定上面两个解释哪个对

判定（预先写死，plans/189 §三）：
  rvshort b4_char <=215  -> 段长无罪，是标点/分句配额杀掉了效应
  rvshort b4_char 240-255 -> 段长格式就是原因
  215-240                 -> 两者各占一部分

用法：
  python -X utf8 code/rv_short_stat.py
  python -X utf8 code/rv_short_stat.py --json
"""
from __future__ import annotations

import json
import statistics as st
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import score_texts as S                  # noqa: E402
from b4_char import b4_char, pearson      # noqa: E402
from clause_density import per_text       # noqa: E402

R = ROOT / "results"
CELLS = [
    ("b2", R / "gen_v6" / "b2", "长段", "无", "无"),
    ("b3", R / "gen_v6" / "b3", "长段", "无", "无"),
    ("c2", R / "gen_v6" / "c2", "长段", "有", "无"),
    ("c2d", R / "gen_v7" / "c2d", "长段", "有", "无"),
    ("c5", R / "gen_v7" / "c5", "短段", "无", "无"),
    ("pA", R / "gen_v8" / "pathA", "短段", "有", "有"),
    ("pB", R / "gen_v8" / "pathB", "短段", "有", "有"),
    ("rvshort", R / "gen_v8" / "rvshort", "短段", "有", "无"),
    ("rvlong", R / "gen_v8" / "rvlong", "长段", "有", "有"),
]
NOISE_CHAR = 4.8


def cell_stats(d: Path) -> dict | None:
    files = sorted(p for p in d.glob("s*.md") if p.is_file())
    if not files:
        return None
    rows = []
    for p in files:
        t = p.read_text(encoding="utf-8")
        sc = S.score(t)
        cd = per_text(t) or {}
        rows.append({"sent": sc["sent"], "b4": sc["b4"], "punct": sc["punct"],
                     "para": sc["para"], "dial": sc["dial"],
                     "b4_char": b4_char(t)["mean_gap_char"],
                     "clause_per_1000": cd.get("clause_per_1000", 0.0),
                     "n_para": len([x for x in t.split("\n") if x.strip()])})
    keys = rows[0].keys()
    return {"n": len(rows), "per_file": rows,
            **{k: st.mean([r[k] for r in rows]) for k in keys}}


def main() -> int:
    got = {}
    for name, d, para_kind, rv, pq in CELLS:
        s = cell_stats(d)
        if s is None:
            print("缺批：%s（%s）尚未生成完" % (name, d))
            return 1
        got[name] = dict(s, para_kind=para_kind, revisit=rv, punct_quota=pq)

    print("\n   %-8s %4s %-4s %-3s %-3s %6s %6s %7s %7s %7s"
          % ("批", "n", "段型", "回访", "标点配额", "段长", "句长", "标点", "b4", "b4_char"))
    for name, g in got.items():
        print("   %-8s %4d %-4s %-3s %-5s %6.1f %6.2f %7.3f %7.2f %7.1f"
              % (name, g["n"], g["para_kind"], g["revisit"], g["punct_quota"],
                 g["para"], g["sent"], g["punct"], g["b4"], g["b4_char"]))

    rs = got["rvshort"]
    rl = got.get("rvlong")
    lo, hi = 215.0, 240.0
    if rs["b4_char"] <= lo:
        verdict = ("段长无罪：短段 + 回访表 + 无标点配额仍回到 %.1f ⇒ "
                   "是标点/分句配额杀掉了回访表效应" % rs["b4_char"])
        cause = "punct_quota"
    elif rs["b4_char"] >= hi:
        verdict = ("段长格式就是原因：短段 + 回访表 + 无标点配额仍是 %.1f（对照区间 228–253）⇒ "
                   "回访表只在长段（≈250 字/段）格式下有效" % rs["b4_char"])
        cause = "paragraph_format"
    else:
        verdict = ("%.1f 落在 215–240 之间 ⇒ 两个因素各占一部分，需第三格（长段+标点配额）再拆"
                   % rs["b4_char"])
        cause = "mixed"
    print("\n   ── 预注册判定（plans/189 §三）──")
    print("   rvshort b4_char = %.1f" % rs["b4_char"])
    print("   结论：%s" % verdict)

    print("\n   连带观测（不参与判定）：")
    print("     rvshort 标点 %.3f ｜ 句长 %.2f ｜ 分句 %.1f/千字"
          % (rs["punct"], rs["sent"], rs["clause_per_1000"]))
    print("     （pA 同格式但带配额：标点 %.3f ｜ 句长 %.2f ｜ 分句 %.1f/千字）"
          % (got["pA"]["punct"], got["pA"]["sent"], got["pA"]["clause_per_1000"]))
    print("     c5 短段无回访表：段长 %.1f ｜ 标点 %.3f ｜ 句长 %.2f"
          % (got["c5"]["para"], got["c5"]["punct"], got["c5"]["sent"]))

    # ── 第三格：可加模型检验（plans/189 §五-1 预注册预测 230.2）──
    base = (got["c2"]["b4_char"] + got["c2d"]["b4_char"]) / 2
    shortq = (got["pA"]["b4_char"] + got["pB"]["b4_char"]) / 2
    para_eff = rs["b4_char"] - base
    quota_eff_short = shortq - rs["b4_char"]
    pred_add = base + quota_eff_short
    print("\n   ── 第三格检验（可加模型，预注册预测 %.1f）──" % pred_add)
    print("     长段+回访+无配额（基准 c2/c2d）  = %.1f" % base)
    print("     长段+回访+有配额（rvlong 实测）  = %.1f" % rl["b4_char"])
    print("     段长效应（短-长，无配额）       = %+.1f" % para_eff)
    print("     配额效应（短段内 有-无）        = %+.1f" % quota_eff_short)
    dev = rl["b4_char"] - pred_add
    if abs(dev) <= NOISE_CHAR:
        print("     偏差 %+.1f ≤ 噪声 %.1f ⇒ 可加，两因素独立可外推" % (dev, NOISE_CHAR))
        interp = "additive"
    elif dev > NOISE_CHAR:
        print("     偏差 %+.1f > 噪声 ⇒ 超可加（长段下配额更有害）" % dev)
        interp = "super_additive"
    else:
        print("     偏差 %+.1f 超过噪声 ⇒ 亚可加（长段下配额危害小得多）⇒ 长段格式吸收了一部分配额伤害"
              % dev)
        interp = "sub_additive"
    verdict2 = interp
    cause = cause + "/" + interp

    long_rv = [got[n]["b4_char"] for n in ("c2", "c2d")]
    short_rv = [got[n]["b4_char"] for n in ("pA", "pB", "rvshort")]
    print("\n   交互检验：长段+回访 %.1f–%.1f ｜ 短段+回访 %.1f–%.1f ｜ 差 %.1f 字（噪声 %.1f）"
          % (min(long_rv), max(long_rv), min(short_rv), max(short_rv),
             min(short_rv) - max(long_rv), NOISE_CHAR))

    if "--json" in sys.argv:
        out = {"cells": got, "verdict": verdict, "rvshort_b4_char": rs["b4_char"],
               "third_cell": {"pred_additive": pred_add, "observed": rl["b4_char"],
                              "deviation": dev, "interp": verdict2,
                              "para_effect": para_eff, "quota_effect_short": quota_eff_short},
               "noise_char": NOISE_CHAR}
        p = R / "rv_short.json"
        p.write_text(json.dumps(out, ensure_ascii=False, indent=1),
                     encoding="utf-8", newline="")
        print("\n→ %s" % p)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
