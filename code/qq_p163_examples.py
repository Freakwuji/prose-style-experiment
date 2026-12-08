# -*- coding: utf-8 -*-
"""P163 套话化替换：全 120 篇逐篇表（外审复核用，替代原来的 40 条抽样）。

为什么改：抽样表会被质疑「只挑好看的例子」。这里给**全 120 篇逐篇**的片段数与保留率，
任何人都能拿 `results/qq_p163_orphan_texts.json` 复算每一行。

片段定义**复用** `code/qq_p163_qc.py` 的 `spans()`（同一统计量只许一个计算入口）。
跑法：python -X utf8 code/qq_p163_examples.py
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))

from qq_p163_qc import spans  # noqa: E402

SRC = ROOT / "results" / "qq_p163_orphan_texts.json"
OUT = ROOT / "paper" / "B线" / "appendix_p163_replacements.md"
NSAMPLE = 40


def main() -> int:
    tx = json.loads(SRC.read_text(encoding="utf-8"))["texts"]
    keys = sorted(tx)

    rows = []            # (key, seg, alt, kept) 抽样用
    per = []             # (key, n_b, n_o, n_keep)
    n_b = n_o = n_same = 0

    for k in keys:
        b = spans(tx[k]["base"])
        o = spans(tx[k]["new"])
        kept_n = sum(1 for _p, s in b if s in tx[k]["new"])
        n_b += len(b)
        n_o += len(o)
        n_same += kept_n
        per.append((k, len(b), len(o), kept_n))
        # 抽样配对：数量相等按顺序，否则按起点最近
        opos = [p for p, _ in o]
        for _pos, seg in b:
            if len(b) == len(o):
                idx = [s for s, _ in b].index(_pos)
                rows.append((k, seg, o[idx][1], seg in tx[k]["new"]))
            elif o:
                j = min(range(len(opos)), key=lambda t: abs(opos[t] - _pos))
                rows.append((k, seg, o[j][1], seg in tx[k]["new"]))

    # 触发词总量：片段数的净增是否来自改写新插入的触发词（评审点出的要点）
    import re as _re
    _trig = "好像|似的|仿佛|如同|宛如|犹如|像"
    n_trig_b = sum(len(_re.findall(_trig, tx[k]["base"])) for k in keys)
    n_trig_o = sum(len(_re.findall(_trig, tx[k]["new"])) for k in keys)

    rep = n_same / max(n_b, 1)
    mism = [x for x in per if x[1] != x[2]]
    fams = {}
    for k, a, c2, _c in per:
        fams.setdefault(k.split("|")[0], [0, 0, 0])
        fams[k.split("|")[0]][0] += a
        fams[k.split("|")[0]][1] += c2
        fams[k.split("|")[0]][2] += _c

    L = []
    L.append("# 附录：P163 套话化替换（`simlen` → `orphan`）逐篇全表\n")
    L.append("> 由 `code/qq_p163_examples.py` 从 `results/qq_p163_orphan_texts.json` 直接生成，**禁手改**。")
    L.append("> 片段定义复用 `code/qq_p163_qc.py` 的 `spans()`：触发词（好像/似的/仿佛/如同/宛如/犹如/像）之后，"
             "到最近句末或逗号、上限 26 字、长度 ≥3 字。**同一统计量只有这一个入口。**\n")
    L.append("## 一、全量统计（可复算）\n")
    L.append("| 量 | 值 |\n|---|---|")
    L.append("| 篇数 | %d（A–F 六族 × 20 篇） |" % len(keys))
    L.append("| `simlen` 片段数 | **%d** |" % n_b)
    L.append("| `orphan` 片段数 | **%d** |" % n_o)
    L.append("| 变化 | %+d（%+.1f%%） |" % (n_o - n_b, 100.0 * (n_o - n_b) / max(n_b, 1)))
    L.append("| 原喻体**原样保留** | %d / %d = **%.1f%%**（⇒ 被替换 %.1f%%） |"
             % (n_same, n_b, 100 * rep, 100 * (1 - rep)))
    L.append("| 两臂片段数**相等**的篇 | %d / %d（其余 %d 篇按起点最近配对） |"
             % (len(keys) - len(mism), len(keys), len(mism)))
    L.append("| 触发词总数（好像/似的/仿佛/如同/宛如/犹如/像） | `simlen` **%d** → `orphan` **%d**（%+d） |"
             % (n_trig_b, n_trig_o, n_trig_o - n_trig_b))
    _ch_b = sum(len(tx[k]["base"]) for k in keys)
    _ch_o = sum(len(tx[k]["new"]) for k in keys)
    L.append("| 两臂总字数（分母） | `simlen` **%d** → `orphan` **%d**（%+d，%+.1f%%） |"
             % (_ch_b, _ch_o, _ch_o - _ch_b, 100.0 * (_ch_o - _ch_b) / max(_ch_b, 1)))
    _r_b = 1000.0 * n_trig_b / max(_ch_b, 1)
    _r_o = 1000.0 * n_trig_o / max(_ch_o, 1)
    L.append("| 触发词**每千字**率（⚠️ **本表口径**，与表 4a 的 N19 `C` 不是同一套定义、数值不可互换） | **%.2f** → **%.2f**（%+.1f%%） |"
             % (_r_b, _r_o, 100.0 * (_r_o / max(_r_b, 1e-9) - 1)))
    L.append("")
    L.append("⚠️ 三条口径写在前面，免得被读成更强的东西：\n")
    L.append("1. 片段数 **%d → %d** 不是严格不变（%+.1f%%）——正文 §3.5 与摘要写的都是「数量**近似**按住」（§6 第 8 条讲的是 C/C2 的纠缠，不是数量）；"
             % (n_b, n_o, 100.0 * (n_o - n_b) / max(n_b, 1)))
    L.append("2. 「原样保留 %.1f%%」按**字符串包含**判定（原片段作为子串出现在改写后全文），是**宽松**口径："
             "原片段被搬到别处也算保留 ⇒ 真实替换率 ≥ %.1f%%；" % (100 * rep, 100 * (1 - rep)))
    L.append("3. 片段数净增**与改写新插入的触发词规模一致但不等量**：触发词 %d → %d（%+d），片段 +%d，"
             "**差 1 个对不上**（可能是某个新触发词没长成合法片段，也可能丢了 1 个旧片段，现有数据分不出）。"
             "⇒ 只能说「增数来自改写引入的触发词、规模一致」；**不能**说「原有片段没有被拆开」。"
             "「数量近似按住」仍成立（+2.7%%）。\n"
             % (n_trig_b, n_trig_o, n_trig_o - n_trig_b, n_o - n_b))

    L.append("## 二、逐族小计\n")
    L.append("| 族 | 篇 | `simlen` 片段 | `orphan` 片段 | 原样保留 | 保留率 |\n|---|---|---|---|---|---|")
    for f in sorted(fams):
        a, c2, c3 = fams[f]
        L.append("| %s | %d | %d | %d | %d | %.1f%% |" % (f, len([1 for k in keys if k.startswith(f + "|")]),
                                                       a, c2, c3, 100.0 * c3 / max(a, 1)))
    L.append("")
    # 替换强度逐族是否均匀——这条必须自己说，否则会被读成「每族剂量相同」
    _r = {f: 100.0 * v[2] / max(v[0], 1) for f, v in fams.items()}
    _lo = min(_r, key=_r.get)
    _hi = max(_r, key=_r.get)
    L.append("⚠️ **替换强度逐族不均**：原样保留率从 %s 的 **%.1f%%** 到 %s 的 **%.1f%%**"
             "（**差约 %.0f 个百分点**；逐族数取一位小数，差按未取整值算再取整，免得 22.3/22.4 之争）。"
             "因此本表**不能**支持「每族替换剂量相同」的读法——"
             "它只支持「全样本层面数量近似按住、喻体大部分被换掉」。"
             "正文 §3.5 的逐族 Δ 也随族起伏，但按纪律单对 |Δ|<0.17 不逐对判定，两者不可互证。\n"
             % (_lo, _r[_lo], _hi, _r[_hi], _r[_hi] - _r[_lo]))

    L.append("## 二·补　改写项频次（正文 §3.5 那五个数的出处）\n")
    import collections as _c
    _fc = _c.Counter()
    _fr = _c.Counter()
    for k in keys:
        _b = tx[k]["base"]
        for _p, _s in spans(tx[k]["new"]):
            _fc[_s] += 1
            if _s not in _b:
                _fr[_s] += 1
    _tot = sum(_fc.values())
    _totr = sum(_fr.values())
    L.append("| `orphan` 里的片段 | 出现次数（全部） | 其中**本次替换生成**的 |\n|---|---|---|")
    for _s, _c2 in _fc.most_common(12):
        L.append("| %s | %d | %d |" % (_s, _c2, _fr.get(_s, 0)))
    _sum12 = sum(c for _x, c in _fc.most_common(12))
    _sum12r = sum(_fr.get(_x, 0) for _x, _c4 in _fc.most_common(12))
    L.append("| **上列 12 项小计** | **%d** | **%d** |" % (_sum12, _sum12r))
    L.append("| 未列出的其余片段 | %d | %d |" % (_tot - _sum12, _totr - _sum12r))
    L.append("| **全体（= 两行相加，不是 12 项之和）** | **%d** | **%d** |" % (_tot, _totr))
    L.append("")
    _top5 = sum(c for _x, c in _fc.most_common(5))
    _top5r = sum(_fr.get(_x, 0) for _x, _c3 in _fc.most_common(5))
    L.append("> 正文 §3.5 引的就是本表前五行（一幅画 / 一场梦 / 隔着一层雾 / 时间静止 / 被什么东西击中）："
             "五项合计 **%d** 处，且**全部是本次替换生成的**（第二列同值），"
             "占 `orphan` 里 **%d** 个「不在 `simlen` 原文中出现」的片段的 **%.1f%%**。"
             % (_top5, _totr, 100.0 * _top5r / max(_totr, 1)))
    L.append("> 计法：把 `orphan` 全 120 篇按 `spans()` 切出的片段做频次统计——**同一片段在不同篇里反复出现**，"
             "正是「套话化」在这里的操作含义。第二列用「该片段字符串不在本篇 `simlen` 全文里出现」判定为本次替换"
             "（与 §一 的「原样保留 %.1f%%」同向但**不是同一个量**：那里比的是 791 个原片段，这里比的是 812 个新片段）。\n"
             % (100 * rep))

    L.append("## 三、逐篇全表（120 行，含不配对的 17 篇）\n")
    L.append("| # | 篇 | `simlen` 片段 | `orphan` 片段 | 差 | 原样保留 | 保留率 | 等数配对 |\n"
             "|---|---|---|---|---|---|---|---|")
    for i, (k, a, c2, c3) in enumerate(per, 1):
        L.append("| %d | %s | %d | %d | %+d | %d | %.0f%% | %s |"
                 % (i, k.replace("|", "/"), a, c2, c2 - a, c3,
                    100.0 * c3 / max(a, 1), "是" if a == c2 else "否"))
    L.append("")
    L.append("## 四、逐条对照（前 %d 条，跨族均匀取）\n" % NSAMPLE)
    step = max(len(rows) // NSAMPLE, 1)
    pick = rows[::step][:NSAMPLE]
    L.append("| # | 篇 | `simlen` 原喻体 | `orphan` 改写后 | 原样保留 |\n|---|---|---|---|---|")
    for i, (k, seg, alt, kept) in enumerate(pick, 1):
        L.append("| %d | %s | %s | %s | %s |" % (i, k.replace("|", "/"), seg, alt, "是" if kept else "否"))
    L.append("")
    L.append("## 五、怎么复核\n")
    L.append("```\npython -X utf8 code/qq_p163_qc.py        # 片段数、跨篇重复度\n"
             "python -X utf8 code/qq_p163_examples.py  # 本附录（逐篇全表 + 对照样例）\n```\n")
    L.append("两脚本读同一个 `results/qq_p163_orphan_texts.json`、共用同一份 `spans()`；"
             "任何一行与本表不符，就说明正文与数据脱钩。\n")

    OUT.write_text("\n".join(L), encoding="utf-8")
    print("已写 %s（%d 行；逐篇 %d 行）" % (OUT, len(L), len(per)))
    print("片段 %d → %d（%+.1f%%）；原样保留 %.1f%%；等数配对 %d/%d"
          % (n_b, n_o, 100.0 * (n_o - n_b) / max(n_b, 1), 100 * rep, len(keys) - len(mism), len(keys)))

    # 与正文口径对账（正文写 791→812、25.5%、103/120）
    bad = []
    if n_b != 791:
        bad.append("simlen 片段实测 %d ≠ 791" % n_b)
    if n_o != 812:
        bad.append("orphan 片段实测 %d ≠ 812" % n_o)
    if abs(rep - 0.255) > 0.005:
        bad.append("保留率实测 %.3f ≠ 0.255" % rep)
    if len(keys) - len(mism) != 103:
        bad.append("等数配对篇数 %d ≠ 103" % (len(keys) - len(mism)))
    for x in bad:
        print("❌ " + x)
    if bad:
        return 1
    print("✅ 与正文 791→812 / 25.5% / 103-120 一致")
    return 0


if __name__ == "__main__":
    sys.exit(main())
