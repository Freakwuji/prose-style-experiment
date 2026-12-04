# -*- coding: utf-8 -*-
"""段界合并：只改段落边界、不动一个字，检验"长段落"是不是长句尾巴的杠杆。

动机（plans/203 §二-3 / plans/204）：
  `gen_v8/rvlong`（长段落臂，4–6 段 / 180–320 字）的 sent_p90 位置只有 0.08，
  而短段落批一律 0.87–1.23。但 rvlong 是**生成**出来的，段落格式与"模型被逼着写长句"
  两个因素混在一起。本脚本把 `gen_v9/q` 的正文**按句边界贪心合并**成 4–6 段，
  词、句、标点全不变，只挪段界 ⇒ 干净的"段界单独效应"。

预测（写死，见 plans/204）：
  若 sent_p90 基本不动（|Δ| < 2 字）⇒ 长段落**不是**长句杠杆，rvlong 的尾巴来自生成指令；
  若 sent_p90 明显上升（≥ +5 字）⇒ 段界本身就能拉动句长。

用法：
  python -X utf8 code/merge_paras.py            # 生成 q_merge 并判定
  python -X utf8 code/merge_paras.py --dry      # 只看能不能合
"""
from __future__ import annotations

import json
import re
import statistics as st
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import _gen_v6_c2_check as g                      # noqa: E402
import metric_screen as M                         # noqa: E402
from clause_density import per_text               # noqa: E402
from metrics_v2 import hz, sents                  # noqa: E402

R = ROOT / "results"
SRC = R / "gen_v9" / "q"
DST = R / "gen_v9" / "q_merge"
TARGET = (4, 6, 180, 320)                          # ARM_PARA["D"]
CONF = ["clause_per_1000", "punct_dens", "fw_per_clause", "sent_mean", "sent_p90", "b4"]


def merge(text: str, target: tuple[int, int, int, int] = TARGET) -> str | None:
    """把段落按句边界贪心合并成 target 段数、每段长度落在 target 区间。"""
    nlo, nhi, clo, chi = target
    paras = [p.strip() for p in re.split(r"\n\s*\n", text.strip()) if p.strip()]
    ss = []                                        # 展平成句子，记住每句原属段
    for p in paras:
        ss.extend(sents(p))
    if len(ss) < nlo:
        return None
    total = sum(hz(s) for s in ss)
    per = total / nhi                              # 按上限估每段目标长度
    out: list[str] = []
    cur: list[str] = []
    cur_len = 0
    for s in ss:
        L = hz(s)
        if cur and cur_len + L > chi:
            out.append("".join(cur))
            cur, cur_len = [], 0
        cur.append(s)
        cur_len += L
        if cur_len >= per and len(out) < nlo - 1:
            out.append("".join(cur))
            cur, cur_len = [], 0
    if cur:
        out.append("".join(cur))
    if not (nlo <= len(out) <= nhi):
        return None
    if any(not (clo <= hz(p) <= chi) for p in out):
        return None
    return "\n\n".join(out)


def main() -> int:
    dry = "--dry" in sys.argv
    corp = json.loads((R / "corpus_v2.json").read_text(encoding="utf-8"))
    H, Mc = {}, {}
    for name, fn, _ in M.METRICS:
        H[name] = st.mean([fn(d["text"]) for d in corp["human"]])
        Mc[name] = st.mean([fn(d["text"]) for d in corp["machine"]])
    fn_of = {name: fn for name, fn, _ in M.METRICS}

    if not dry:
        DST.mkdir(parents=True, exist_ok=True)
        src_ent = SRC / "entities.json"
        if src_ent.exists():
            (DST / "entities.json").write_text(
                src_ent.read_text(encoding="utf-8"), encoding="utf-8", newline="")

    rows = []
    for i in range(1, 7):
        p = SRC / ("sc%d.md" % i)
        if not p.exists():
            continue
        t = p.read_text(encoding="utf-8")
        m = merge(t)
        if m is None:
            print("sc%d：合不成（段数或段长出界），跳过" % i)
            continue
        if not dry:
            (DST / ("sc%d.md" % i)).write_text(m, encoding="utf-8", newline="")
        rows.append((i, t, m))

    print("\n%-6s %8s %8s %10s %10s" % ("场景", "段数", "段长范围", "句长", "sent_p90"))
    for i, t, m in rows:
        rt, rm = g.fn_report("a", t), g.fn_report("b", m)
        p90t = M._pctl([hz(s) for s in sents(t)], 0.90)
        p90m = M._pctl([hz(s) for s in sents(m)], 0.90)
        print("sc%-4d %8s %10s %10.2f %10.2f"
              % (i, "%d→%d" % (rt["paras"], rm["paras"]),
                 "%d-%d" % (min(rm["para_lens"]), max(rm["para_lens"])),
                 rt["sent_mean"], rm["sent_mean"]))
        print("%12s %8s %10s %10.2f %10.2f"
              % ("", "", "", rm["sent_mean"], p90m))

    if dry or not rows:
        return 0

    print("\n===== 六个可靠指标：合并前 vs 合并后（位置，0=人类 1=机器）=====")
    print("%-18s %10s %10s %10s %10s" % ("指标", "q", "q_merge", "Δ位置", "人类值"))
    for n in CONF:
        f = fn_of[n]
        a = [f(t) for _, t, _ in rows]
        b = [f(m) for _, _, m in rows]
        pa = (st.mean(a) - H[n]) / (Mc[n] - H[n])
        pb = (st.mean(b) - H[n]) / (Mc[n] - H[n])
        print("%-18s %10.3f %10.3f %+10.3f %10.3f" % (n, pa, pb, pb - pa, H[n]))

    p90a = st.mean([M._pctl([hz(s) for s in sents(t)], 0.90) for _, t, _ in rows])
    p90b = st.mean([M._pctl([hz(s) for s in sents(m)], 0.90) for _, _, m in rows])
    print("\nsent_p90 均值：%0.2f → %.2f（Δ %+.2f 字；人类 %.1f，机器 %.1f）"
          % (p90a, p90b, p90b - p90a, H["sent_p90"], Mc["sent_p90"]))
    verdict = ("长段落是长句杠杆" if p90b - p90a >= 5.0
               else "长段落不是长句杠杆（尾巴来自生成指令）" if abs(p90b - p90a) < 2.0
               else "方向对但量小")
    print("判定：**%s**（预注册阈值：|Δ|<2 判无效应，≥+5 判有效应）" % verdict)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
