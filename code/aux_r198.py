# -*- coding: utf-8 -*-
"""R198 双实现互证（换语料）+ 窗口级缺陷谱基线（零模型调用）。

为什么要这一轮：主会话 93f7a79 声明 `code/defect_axes.py` 与判者线
`code/aux_defects.py` 在「12 段 × 6 轴」上逐位一致、最大偏差 0。这个声明
我复核过（跑他们的 `check_defect_axes.py`，通过），但它证明的是「在那一批
测试向量上一致」——同一批向量写进两个实现，过拟合看不出来。所以：

① 把互证搬到**不同语料**：r97 六样本、池 12 份、真人 4 篇、刘慈欣后段 30 窗，
   共 52 段，逐轴比 n 与 rate。最大偏差应为 0。
② 窗口级基线：真人四作者 + 刘慈欣，800 / 1000 汉字非重叠窗，六轴 P50/P90/max
   与破阈率。这条不是学术兴趣——`aux_accept.py` 的闸门是 `A>2.5 / Dc>3.0`，
   而「真人 Dc = 0.00」是 6 篇**整篇**的读数；被测样本本身只有 ~1000 字，
   闸门实际在**窗口尺度**上判，用整篇基线作参照是尺度错配。主会话在收件箱
   Q3 补记里给的「刘慈欣 800 字窗 max Dc 4.28、0.7% 破 3」如果成立，则该
   闸门对真人有约 0.7% 的误报率，且必须换窗口基线重定。

产出：results/aux_r198.json；控制台打印三张表。
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import aux_defects as A  # noqa: E402
import defect_axes as D  # noqa: E402

AXES = ("A", "Bs", "Bc", "C", "Ds", "Dc")
CJK = re.compile(r"[\u4e00-\u9fff]")


# ---------------------------------------------------------------- 工具
def read(p: Path) -> str:
    """UTF-8 优先、GB18030 兜底。

    何夕那套 txt 是 GB18030（37 个文件全部 utf-8 解不开），只按 utf-8 读会
    静默得到零个汉字、该作者整块从统计里消失——第一版就这么丢掉了他。
    """
    b = p.read_bytes()
    for enc in ("utf-8", "gb18030"):
        try:
            return b.decode(enc)
        except UnicodeDecodeError:
            continue
    return b.decode("utf-8", errors="replace")


def windows(text: str, win: int, lo: int = 0, hi: int | None = None) -> list[str]:
    """按汉字数切非重叠窗，保留原文标点（检测需要标点）。"""
    idx = list(CJK.finditer(text))
    n = len(idx) // win
    out = []
    for i in range(n):
        if i < lo:
            continue
        if hi is not None and i > hi:
            break
        out.append(text[idx[i * win].start(): idx[(i + 1) * win - 1].end()])
    return out


def pct(vals: list[float], q: float) -> float:
    if not vals:
        return 0.0
    s = sorted(vals)
    k = min(len(s) - 1, max(0, int(round(q * (len(s) - 1)))))
    return s[k]


def share(vals: list[float], thr: float) -> float:
    return (sum(1 for v in vals if v > thr) / len(vals)) if vals else 0.0


def by_author() -> dict[str, list[str]]:
    """作者 → 全文片段（多文件拼接，去掉过短文件）。"""
    import split_liucixin as S

    out = {"刘慈欣": [read(S.SRC)]}
    for name, d in (
        ("何夕", ROOT / "作品" / "何夕科幻小说合集（TXT）"),
        ("王晋康", ROOT / "作品" / "_H带外部" / "王晋康"),
        ("韩松", ROOT / "作品" / "韩松"),
    ):
        txt = []
        for f in sorted(d.rglob("*.txt")) if d.exists() else []:
            t = read(f)
            if len(CJK.findall(t)) >= 800:
                txt.append(t)
        out[name] = txt
    return out


# ---------------------------------------------------------------- ① 互证
def part_cross() -> dict:
    texts: list[tuple[str, str]] = []
    for p in sorted((ROOT / "results" / "samples_r97").glob("*.md")):
        texts.append(("R101-" + p.stem, read(p)))
    pool = sorted((ROOT / "results" / "pool_200").glob("*.md"))
    if pool:
        step = max(1, len(pool) // 12)
        for p in pool[::step][:12]:
            texts.append(("pool-" + p.stem, read(p)))
    for name in ("s1", "s2", "s3", "s4"):
        p = ROOT / "evals" / "blind" / "r6" / "src" / (name + ".txt")
        if p.exists():
            texts.append(("human-" + name, read(p)))
    import split_liucixin as S

    liu = windows(read(S.SRC), 800, lo=200, hi=229)  # 前 150 窗归主会话探针，这里取后段
    for i, w in enumerate(liu):
        texts.append((f"liu-win{i + 200}", w))

    rows, dn_max, dr_max, bad = [], 0, 0.0, 0
    for name, t in texts:
        a, d = A.detect(t), D.detect(t)
        dns = {k: abs(a["n"][k] - d["n"][k]) for k in AXES}
        drs = {k: abs(a["rate"][k] - d["rate"][k]) for k in AXES}
        dn_max = max(dn_max, max(dns.values()))
        dr_max = max(dr_max, max(drs.values()))
        if max(dns.values()) or max(drs.values()) > 1e-9:
            bad += 1
            rows.append({"text": name, "dn": dns, "dr": drs})
    return {"n_texts": len(texts), "mismatch": bad, "dn_max": dn_max,
            "drate_max": round(dr_max, 12), "rows": rows,
            "names": [n for n, _ in texts]}


# ---------------------------------------------------------------- ② 窗口基线
def part_windows(corp: dict[str, list[str]]) -> dict:
    out: dict[str, dict] = {}
    for win in (800, 1000):
        out[str(win)] = {}
        for author, txts in corp.items():
            vals = {k: [] for k in AXES}
            nwin = 0
            for t in txts:
                for w in windows(t, win):
                    r = A.detect(w)["rate"]
                    nwin += 1
                    for k in AXES:
                        vals[k].append(r[k])
            if not nwin:
                continue
            out[str(win)][author] = {
                "n_win": nwin,
                **{
                    k: {"p50": round(pct(vals[k], .5), 2), "p90": round(pct(vals[k], .9), 2),
                        "max": round(max(vals[k]), 2)}
                    for k in AXES
                },
                "dc_gt3": round(share(vals["Dc"], 3.0), 4),
                "dc_gt4": round(share(vals["Dc"], 4.0), 4),
                "a_gt25": round(share(vals["A"], 2.5), 4),
                "bs_gt0": round(share(vals["Bs"], 0.0), 4),
                "bc_gt10": round(share(vals["Bc"], 10.0), 4),
                "bc_gt14": round(share(vals["Bc"], 14.0), 4),
            }
    return out


# ---------------------------------------------------------------- ③ 闸门重定
def part_gate(win_stats: dict, corp: dict[str, list[str]]) -> dict:
    """用窗口级真人基线找闸门操作点，再看它是否还抓得住 R101。"""
    human_vals = {k: [] for k in AXES}
    for author in ("何夕", "王晋康", "韩松"):
        for t in corp.get(author, []):
            for w in windows(t, 1000):
                r = A.detect(w)["rate"]
                for k in AXES:
                    human_vals[k].append(r[k])
    liu_vals = {k: [] for k in AXES}
    for t in corp.get("刘慈欣", []):
        for w in windows(t, 1000):
            r = A.detect(w)["rate"]
            for k in AXES:
                liu_vals[k].append(r[k])

    r101 = {}
    for p in sorted((ROOT / "results" / "samples_r97").glob("*.md")):
        r101[p.stem] = A.detect(read(p))["rate"]

    op = {}
    for axis, thrs in (("Dc", (2.5, 3.0, 3.5, 4.0, 4.5)), ("A", (2.0, 2.5, 3.0, 3.5))):
        op[axis] = []
        for th in thrs:
            op[axis].append({
                "thr": th,
                "human_fp": round(share(human_vals[axis], th), 4),
                "liu_hit": round(share(liu_vals[axis], th), 4),
                "r101_hit": round(
                    sum(1 for v in r101.values() if v[axis] > th) / max(1, len(r101)), 4),
                "n_human": len(human_vals[axis]), "n_liu": len(liu_vals[axis]),
            })
    return {"op": op, "r101_rates": {k: {a: round(v[a], 2) for a in AXES} for k, v in r101.items()}}


def main() -> None:
    corp = by_author()
    res: dict = {}

    print("① 双实现互证（换语料，不重复主会话那 12 段）")
    cross = part_cross()
    print(f"  文本数 {cross['n_texts']}｜不一致 {cross['mismatch']} 段"
          f"｜最大 |Δn| {cross['dn_max']}｜最大 |Δrate| {cross['drate_max']}")
    res["cross"] = cross

    print("\n② 窗口级缺陷谱（非重叠窗，rate=每千汉字）")
    win_stats = part_windows(corp)
    for win, per in win_stats.items():
        print(f"\n  [{win} 字窗]")
        print(f"    {'作者':6s}{'窗数':>6s}{'Dc P50':>8s}{'Dc P90':>8s}{'Dc max':>8s}"
              f"{'Dc>3':>7s}{'Dc>4':>7s}{'A>2.5':>7s}{'Bc P50':>8s}{'Bc>10':>7s}{'Bc>14':>7s}")
        for author, s in per.items():
            print(f"    {author:6s}{s['n_win']:6d}{s['Dc']['p50']:8.2f}{s['Dc']['p90']:8.2f}"
                  f"{s['Dc']['max']:8.2f}{s['dc_gt3']:7.1%}{s['dc_gt4']:7.1%}"
                  f"{s['a_gt25']:7.1%}{s['Bc']['p50']:8.2f}{s['bc_gt10']:7.1%}{s['bc_gt14']:7.1%}")
    res["windows"] = win_stats

    print("\n③ 闸门操作点（1000 字窗，真人=何夕+王晋康+韩松）")
    gate = part_gate(win_stats, corp)
    for axis, rows in gate["op"].items():
        print(f"\n  [{axis}] {'阈值':>6s}{'真人误报':>10s}{'刘慈欣命中':>11s}{'R101 命中':>10s}")
        for r in rows:
            print(f"        {r['thr']:6.1f}{r['human_fp']:10.2%}{r['liu_hit']:11.2%}"
                  f"{r['r101_hit']:10.0%}")
    print("\n  R101 各样本读数：" + "；".join(
        f"{k}: A={v['A']:.2f} Dc={v['Dc']:.2f}" for k, v in gate["r101_rates"].items()))
    res["gate"] = gate

    (ROOT / "results" / "aux_r198.json").write_text(
        json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
    print("\n→ results/aux_r198.json")


if __name__ == "__main__":
    main()
