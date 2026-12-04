# -*- coding: utf-8 -*-
"""A/B 路径之争的判读（判据见 plans/187，写于新批数字到手之前）。

A 臂：只给标点目标 ≤.140，不给方法（= 上轮 c2b/c2c 的条件）
B 臂：同一目标，但禁止用短句换低标点，且分句 ≤110/千字

H1 路径可控   : B 句长均值 ≥26.5 且 A <22
H2 三项同向   : B punct ≤.140 且 b4 ≤8.6
H3 回访不受影响: 两臂 b4_char 各在 195–212，且两臂差 ≤4.8（A5 噪声）
H4 b4 的真身   : A.b4 − B.b4 > 1.5 且 A 句长 <22

用法：
  python -X utf8 code/path_stat.py
  python -X utf8 code/path_stat.py --json
"""
from __future__ import annotations

import json
import statistics as st
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import score_texts as S                 # noqa: E402
from b4_char import b4_char, pearson     # noqa: E402
from clause_density import per_text      # noqa: E402

R = ROOT / "results"
ARMS = [("A", R / "gen_v8" / "pathA"), ("B", R / "gen_v8" / "pathB")]
KEYS = ["punct", "sent", "p90", "long_share", "b4", "para", "dial", "quotes"]
NOISE_CHAR = 4.8          # A5 中性改写 b4_char 最大极差
HUMAN_REF = {"punct": 0.1277, "sent": 27.812, "b4": 7.554, "b4_char": 190.3,
             "clause_per_1000": 101.339}
H1 = {"b_min": 26.5, "a_max": 22.0}
H2 = {"punct_max": 0.140, "b4_max": 8.6}
H3 = {"lo": 195.0, "hi": 212.0, "diff_max": NOISE_CHAR}
H4 = {"b4_gap_min": 1.5, "a_sent_max": 22.0}


def arm_rows(d: Path) -> dict | None:
    files = sorted(p for p in d.glob("s*.md") if p.is_file())
    if not files:
        return None
    rows = {}
    for p in files:
        t = p.read_text(encoding="utf-8")
        sc = S.score(t)
        cd = per_text(t) or {}
        rows[p.name] = {"punct": sc["punct"], "sent": sc["sent"], "p90": sc["p90"],
                        "long_share": sc["long_share"], "b4": sc["b4"],
                        "para": sc["para"], "dial": sc["dial"], "quotes": sc["quotes"],
                        "b4_char": b4_char(t)["mean_gap_char"],
                        "clause_per_1000": cd.get("clause_per_1000", 0.0),
                        "cjk": sum(1 for ch in t if "\u4e00" <= ch <= "\u9fff")}
    agg = {k: st.mean([r[k] for r in rows.values()]) for k in
           list(KEYS) + ["b4_char", "clause_per_1000", "cjk"]}
    return {"n": len(files), "agg": agg, "per_file": rows}


def main() -> int:
    got = {}
    for name, d in ARMS:
        a = arm_rows(d)
        if a is None:
            print("缺臂：%s（%s）—— 该臂还没生成完" % (name, d))
            return 1
        got[name] = a

    print("\n   %-16s %8s %8s" % ("指标", "A 臂", "B 臂"), end="")
    print("   %8s" % "人类")
    for k in KEYS + ["b4_char", "clause_per_1000"]:
        print("   %-16s %8.3f %8.3f   %8.3f"
              % (k, got["A"]["agg"][k], got["B"]["agg"][k], HUMAN_REF.get(k, float("nan"))))

    A, B = got["A"]["agg"], got["B"]["agg"]
    p1 = B["sent"] >= H1["b_min"] and A["sent"] < H1["a_max"]
    p2 = B["punct"] <= H2["punct_max"] and B["b4"] <= H2["b4_max"]
    dchar = abs(A["b4_char"] - B["b4_char"])
    p3 = (H3["lo"] <= A["b4_char"] <= H3["hi"] and H3["lo"] <= B["b4_char"] <= H3["hi"]
          and dchar <= H3["diff_max"])
    gap = A["b4"] - B["b4"]
    p4 = gap > H4["b4_gap_min"] and A["sent"] < H4["a_sent_max"]

    print("\n   ── 预注册判据（plans/187）──")
    print("   H1 路径可控    : %s   (B 句长 %.2f ≥%.1f ? ｜ A 句长 %.2f <%.1f ?)"
          % ("PASS" if p1 else "FAIL", B["sent"], H1["b_min"], A["sent"], H1["a_max"]))
    print("   H2 三项同向    : %s   (B 标点 %.4f ≤%.3f ｜ B b4 %.2f ≤%.1f)"
          % ("PASS" if p2 else "FAIL", B["punct"], H2["punct_max"], B["b4"], H2["b4_max"]))
    print("   H3 回访不受影响: %s   (A %.1f / B %.1f，差 %.1f ≤%.1f)"
          % ("PASS" if p3 else "FAIL", A["b4_char"], B["b4_char"], dchar, H3["diff_max"]))
    print("   H4 b4 的真身   : %s   (b4 差 %.2f >%.1f ｜ A 句长 %.2f <%.1f)"
          % ("PASS" if p4 else "FAIL", gap, H4["b4_gap_min"], A["sent"], H4["a_sent_max"]))

    if p1 and p2:
        verdict = "路径可被指定，且指定对了三项同时变好 ⇒ plans/184 的'配额互相拆台'作废，改判为路径选择问题"
    elif p1 and not p2:
        if B["punct"] > H2["punct_max"]:
            verdict = "句长能给到，但给了长句标点压不下 .140 ⇒ 该组合超出模型当前能力（能力问题，非路径问题）"
        else:
            verdict = "标点压到了但 b4 仍高 ⇒ 长句路径并未带来低 b4，H2 的机制假设不成立"
    else:
        verdict = "模型不接受'别写短句' ⇒ 路径不可控，应改后处理算子而非提示词"
    print("\n   判定：%s" % verdict)

    print("\n   逐篇句长 / 标点 / 分句每千字 / b4：")
    for name in ("A", "B"):
        for f, r in got[name]["per_file"].items():
            print("   %s %-7s 句长 %5.2f ｜ 标点 %.4f ｜ 分句 %6.1f ｜ b4 %5.2f ｜ b4_char %5.1f"
                  % (name, f, r["sent"], r["punct"], r["clause_per_1000"],
                     r["b4"], r["b4_char"]))

    # 句长-标点散点是否仍在人类方向（r(punct,sent) 应为负）
    rows = [dict(r, arm=n) for n in ("A", "B") for r in got[n]["per_file"].values()]
    if len(rows) >= 4:
        rp = pearson([r["punct"] for r in rows], [r["sent"] for r in rows])
        print("\n   本轮 8 篇内 r(标点, 句长) = %+.3f（人类 −0.732；A 臂历史 +0.122）" % rp)

    if "--json" in sys.argv:
        out = {"arms": got, "human_ref": HUMAN_REF,
               "H1": {"pass": p1, "rule": H1},
               "H2": {"pass": p2, "rule": H2},
               "H3": {"pass": p3, "rule": H3},
               "H4": {"pass": p4, "rule": H4, "b4_gap": gap},
               "verdict": verdict}
        p = R / "path_ab.json"
        p.write_text(json.dumps(out, ensure_ascii=False, indent=1),
                     encoding="utf-8", newline="")
        print("\n→ %s" % p)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
