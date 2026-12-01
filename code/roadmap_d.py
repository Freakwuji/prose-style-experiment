# -*- coding: utf-8 -*-
"""D 作者的**分组贡献分解**：60 个虚词字符按语法功能分组，
算「把哪一组降到作者水平，D 能降多少」——08 号评审 P5 要的那张路线图。

为什么需要：D = mean|z| over 60 chars，每字等权 1/60。
只知道「D = 1.19」等于不知道动作；知道「其中 0.11 来自『的』类、0.07 来自标点」
才知道下一版配方该动哪条指令。零生成。

口径：
- 参照池 = Q0 池（`profile()`），与 288 份历史样本同一把尺子，便于和旧数对齐。
- 「作者水平」= 作者留出窗口在 Q0 池上的**每字 |z| 中位**（不是 0——作者也不是完美中心）。
- 反事实：把该组每字频率换成作者留出的每字**频率中位**，其余不动，重算 D。
  ΔD 即该组贡献；各组 ΔD 不可相加（|z| 非线性），按「单独把这一组做对」读。

用法：python code/roadmap_d.py
产出：results/roadmap_d.json
"""
from __future__ import annotations

import json
import statistics as st
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))

from batch import _freqs                                  # noqa: E402
from run_batch import profile, author_windows             # noqa: E402
from split_liucixin import SRC, split_works                # noqa: E402

RES = ROOT / "results"

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

GROUPS = {
    "的类（的/地/得）": "的地得",
    "体助词（了/着/过）": "了着过",
    "指示代词（这/那/其/之）": "这那其之",
    "第三人称（他/她/它）": "他她它",
    "第一人称（我）": "我",
    "介词类（在/对/向/于/把/被/从/以/为）": "在对向于把被从以为",
    "连词类（而/但/所/者/无）": "而但所者无",
    "副词类（就/都/也/很/只/最/太/还/没/又/才）": "就都很只最太还没又才",
    "方位后置（上/中/里/前/后/间）": "上中里前后间",
    "判断与数量（是/有/得/多/两/几/外）": "是有得多两几外",
    "标点（，。？！：…“”）": "，。？！：…“”",
}


def group_of(ch: str) -> str:
    for g, members in GROUPS.items():
        if ch in members:
            return g
    return "未归类"


def main() -> int:
    vocab, mu, sd = profile()
    if len(vocab) != 60:
        raise SystemExit(f"!! vocab 不是 60 个字：{len(vocab)}")

    pools = json.loads((RES / "corpus_pools.json").read_text(encoding="utf-8"))
    _, works, _ = split_works(SRC.read_text(encoding="utf-8-sig", errors="replace"))
    by = {w["num"]: w for w in works}
    hum = author_windows(pools.get("hold_out_nums", []), by)

    # 频率矩阵：行=字，列=文本
    def mat(texts: list[str]) -> list[list[float]]:
        cols = [_freqs(t, vocab) for t in texts]
        return [[cols[j][i] for j in range(len(cols))] for i in range(len(vocab))]

    HF = mat(hum)
    hum_absz = [st.median([abs(f - mu[i]) / sd[i] for f in HF[i]]) for i in range(60)]
    hum_med = [st.median(HF[i]) for i in range(60)]
    d_hum = sum(hum_absz) / 60

    texts: list[str] = []
    for d in sorted(RES.glob("samples_reg*")):
        for p in sorted(d.glob("*.md")):
            if not p.name.startswith("_"):
                texts.append(p.read_text(encoding="utf-8", errors="replace"))
    MF = mat(texts)
    my_absz = [st.median([abs(f - mu[i]) / sd[i] for f in MF[i]]) for i in range(60)]
    my_med = [st.median(MF[i]) for i in range(60)]
    d_mine = sum(my_absz) / 60

    print("=" * 100)
    print(f"D 分组贡献分解｜我的 {len(texts)} 份 vs 作者留出 {len(hum)} 窗｜参照池 = Q0")
    print(f"  我的 D（每字 |z| 中位之和 / 60）= {d_mine:.3f}；作者留出同口径 = {d_hum:.3f}"
          f"（差 {d_mine - d_hum:+.3f}）")
    print("=" * 100)

    order = sorted(range(60), key=lambda i: -(my_absz[i] - hum_absz[i]))
    print("\n【超标最多的 12 个字】我的 |z| 高于作者的（正=我用得比作者更偏离中心）")
    print(f"{'字':<3}{'组':<24}{'我的|z|':>8}{'作者|z|':>8}{'差':>7}")
    for i in order[:12]:
        print(f"{vocab[i]:<3}{group_of(vocab[i]):<24}{my_absz[i]:>8.2f}{hum_absz[i]:>8.2f}"
              f"{my_absz[i] - hum_absz[i]:>7.2f}")

    tot_excess = sum(my_absz[i] - hum_absz[i] for i in range(60))
    print(f"\n【路线图】单独把某一组换到作者水平后，D 会变成多少（其余 60−k 字不动）")
    print(f"{'组':<40}{'字':<14}{'D →':>7}{'ΔD':>7}{'占超标':>7}")
    rows = []
    for g, members in GROUPS.items():
        idx = [i for i in range(60) if group_of(vocab[i]) == g]
        if not idx:
            continue
        saved = 0.0
        for i in idx:
            saved += my_absz[i] - abs(hum_med[i] - mu[i]) / sd[i]
        d_new = (sum(my_absz) - saved) / 60
        rows.append({"group": g, "chars": "".join(vocab[i] for i in idx),
                     "d_after": round(d_new, 3), "delta": round(d_mine - d_new, 3),
                     "share": round(100 * saved / tot_excess, 1) if tot_excess else 0.0})
    rows.sort(key=lambda r: -r["delta"])
    for r in rows:
        print(f"{r['group']:<40}{r['chars']:<14}{r['d_after']:>7.3f}{r['delta']:>7.3f}"
              f"{r['share']:>6.0f}%")

    print(f"\n若 60 字全部到作者水平 → D = {d_hum:.3f}（= 作者留出自身）")
    print("读法：ΔD 是「只做对这一组」的收益，不可相加；标点组的收益等于句法收益，改标点必改句法。")
    (RES / "roadmap_d.json").write_text(
        json.dumps({"n_mine": len(texts), "n_human": len(hum),
                    "d_mine": round(d_mine, 3), "d_human": round(d_hum, 3), "rows": rows,
                    "top_chars": [{"ch": vocab[i], "group": group_of(vocab[i]),
                                   "my_absz": round(my_absz[i], 2),
                                   "hum_absz": round(hum_absz[i], 2)} for i in order[:15]]},
                   ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"\n写入 {RES / 'roadmap_d.json'}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
