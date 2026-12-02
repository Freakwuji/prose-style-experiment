# -*- coding: utf-8 -*-
"""H 带（人类普遍带）工程：多作者、同语域、同体裁的人类窗口 + 自检。

## 为什么这个脚本存在
`plans/00-goal.md` §V3.1(2) 把人类基线分成两条带，并明令禁止混用：
  · **L 带**「像不像他」= 仅目标作者（刘慈欣）→ `gate_calibration.py` 已在做；
  · **H 带**「像不像人写的」= **多作者、同语域、同体裁** → 此前**从未构建**，
    200 个窗口全部来自刘慈欣一人（`docs/批判性复核-2026-12-02.md` §5.1）。
本脚本补 H 带，并且**先检验 H 带本身是否可用**，再谈拿它评别人。

## 三条口径（写死在代码里，改口径必须改这里）
1. **窗口**：1000 字、互不重叠、按作品**全文均匀**扫；汉字占比 <82% 或换行 <3 的块丢弃。
2. **轴**：直接 `import` `gate_calibration.axes` —— **同一份实现**，避免两套口径
   （`make_r23_batch.py:17` 的 58.6% 就是第三套口径留下的错基线）。
3. **独立性按作品计，不按窗口计**：同一部作品的相邻窗口不是独立样本。
   报数时必须同时给「窗口数」和「作品数」；§V3.1(3) 只要求去重叠，漏了这一层。

## H 带能不能用？—— 本脚本的四个自检（与 1c 同源思路）
  A. **构成作者能否过自己的带**：每一位人类作者，其窗口的中位数是否落在
     H 带 P25–P75 内、其分布与「其余作者」KS 是否不可区分。
     过不了 ⇒ H 带是「平均人」，**没有真人住在里面**，与 §1.5 那个错误同型。
  B. **作者间可分性**：作者两两逐轴 KS。显著 ⇒ 该轴是**作者指纹**，
     不是人类共性，不能拿它当「像不像人」的判据。
  C. **H vs L**：刘慈欣 vs H 带逐轴 KS。显著的轴就是他的个人习惯（L 带的形状）。
  D. **1c 同型自检**：H 带窗口随机拆半 ×20，拒绝率应 ≈5%。

## 只读
只写 `results/h_band_windows.json`（统计量 + 窗口出处，不含正文片段）。

用法：
    python code/h_band.py                # 全流程，约 1–3 分钟
    python code/h_band.py --target 80    # 每位作者抽多少窗口
"""
from __future__ import annotations

import argparse
import itertools
import json
import random
import re
import statistics as st
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(Path(__file__).resolve().parent))

import gate_calibration as gc                    # noqa: E402  只 import，不改它
from gate_calibration import (CJK, DISPERSION_AXES, MIN_CJK, WIN,   # noqa: E402
                              axes, ks_perm_p, ks_2samp, pct)

OUT = ROOT / "results" / "h_band_windows.json"
HEXI_DIR = ROOT / "作品" / "何夕科幻小说合集（TXT）"
# 王晋康有**两个**已在盘上的来源，两位作者（本会话/对方会话）各抓了一套。两条都认：
#   · `作品/王晋康/`         → `code/fetch_peer_wjk.py` 抓的短篇集，一篇 = `=== 标题 ===` 一段（sections）
#   · `作品/_H带外部/王晋康/` → `code/fetch_h_band.py` 从公开 GitHub 合集抓的，一篇一文件（files）
# 取第一个产出 ≥3 篇的候选，避免两套语料被同时计入而重复计数。
WJK_DIR = ROOT / "作品" / "王晋康"
WJK_ALT = ROOT / "作品" / "_H带外部" / "王晋康"
HS_DIR = ROOT / "作品" / "韩松"                 # 用户 2026-12-02 09:2x 裁决：H 带用 3 作者，纳入韩松
HS_ALT = ROOT / "作品" / "_H带外部" / "韩松"

# 作者 → 候选来源列表 [(装载方式, 路径), ...]（按优先级）
PEERS: dict[str, list[tuple[str, Path]]] = {
    "何夕": [("files", HEXI_DIR)],
    "王晋康": [("sections", WJK_DIR), ("files", WJK_ALT)],
    "韩松": [("sections", HS_DIR), ("sections", HS_ALT)],
}

CAP_PER_WORK = 6          # 单部作品最多贡献多少窗口（防止一部长篇吞掉一条带）
DEDUP_JACCARD = 0.5       # 6-gram 重合超过此值视为同文重复
DEDUP_N = 6

SECTION = re.compile(r"^=== (.+?) ===\s*$", re.M)
MAG_LINE = re.compile(r"^[（(][^）)]{0,120}[）)]\s*$")


# ---------------------------------------------------------------- 读语料
def decode(p: Path) -> str:
    b = p.read_bytes()
    for enc in ("utf-8-sig", "utf-8", "gb18030", "gbk", "utf-16"):
        try:
            return b.decode(enc)
        except (UnicodeDecodeError, UnicodeError):
            continue
    return b.decode("utf-8", "replace")


def strip_front(t: str) -> str:
    """去掉开头的杂志出处行（`（《科幻世界》杂志 1999年6月第6期）`），不是正文。"""
    lines = t.splitlines()
    while lines and (not lines[0].strip() or MAG_LINE.match(lines[0].strip())):
        lines.pop(0)
    return "\n".join(lines)


def load_files(d: Path) -> list[tuple[str, str]]:
    out = []
    for p in sorted(d.glob("*.txt")):
        t = strip_front(decode(p))
        if len(CJK.findall(t)) >= WIN:
            out.append((p.stem, t))
    return out


def load_sections(d: Path) -> list[tuple[str, str]]:
    """抓下来的每本书按 `=== 章标题 ===` 切回单篇（独立性单位是篇，不是书）。"""
    out = []
    if not d.exists():
        return out
    for p in sorted(d.glob("*.txt")):
        t = decode(p)
        marks = list(SECTION.finditer(t))
        if not marks:
            if len(CJK.findall(t)) >= WIN:
                out.append((p.stem, t))
            continue
        for k, m in enumerate(marks):
            end = marks[k + 1].start() if k + 1 < len(marks) else len(t)
            body = t[m.end():end]
            if len(CJK.findall(body)) >= WIN:
                out.append((f"{p.stem}·{m.group(1)}", body))
    return out


def grams(t: str, n: int = DEDUP_N) -> set[int]:
    s = re.sub(r"[^\u4e00-\u9fa5]", "", t)
    return {hash(s[i:i + n]) for i in range(0, max(len(s) - n, 0), 3)}


def dedupe(works: list[tuple[str, str]]) -> tuple[list[tuple[str, str]], list[str]]:
    """同一作者的不同文件可能装同一篇（何夕目录里有 1.txt…11.txt 这类编号文件）。"""
    if not works:
        return [], []
    gs = [grams(t) for _, t in works]
    order = sorted(range(len(works)), key=lambda i: -len(works[i][1]))   # 长的优先留
    keep, dropped = [], []
    for i in order:
        dup = None
        for j in keep:
            small = min(len(gs[i]), len(gs[j]))
            if small and len(gs[i] & gs[j]) / small >= DEDUP_JACCARD:
                dup = j
                break
        if dup is None:
            keep.append(i)
        else:
            dropped.append(f"{works[i][0]} ≈ {works[dup][0]}")
    keep.sort()
    return [works[i] for i in keep], dropped


# ---------------------------------------------------------------- 切窗口
def work_windows(work: str, text: str, cap: int) -> list[dict]:
    rows, i = [], 0
    while i + WIN <= len(text):
        chunk = text[i:i + WIN]
        i += WIN
        if len(CJK.findall(chunk)) < MIN_CJK * WIN:
            continue
        if chunk.count("\n") < 3:
            continue
        a = axes(chunk)
        if a:
            rows.append({"work": work, "offset": i - WIN, "a": a})
    if len(rows) > cap:
        idx = sorted({round(k * (len(rows) - 1) / (cap - 1)) for k in range(cap)})
        rows = [rows[j] for j in idx]
    return rows


def author_rows(works: list[tuple[str, str]], name: str, target: int) -> list[dict]:
    rows = []
    for w, t in works:
        rows += work_windows(w, t, CAP_PER_WORK)
    if len(rows) > target:                      # 均匀抽样，保住作品覆盖
        idx = sorted({round(k * (len(rows) - 1) / (target - 1)) for k in range(target)})
        rows = [rows[j] for j in idx]
    for r in rows:
        r["author"] = name
    return rows


# ---------------------------------------------------------------- 统计
def bandof(rows: list[dict]) -> dict[str, dict[str, float]]:
    keys = list(rows[0]["a"])
    return {k: {"P10": pct([r["a"][k] for r in rows], .10),
                "中位": pct([r["a"][k] for r in rows], .50),
                "P90": pct([r["a"][k] for r in rows], .90),
                "P25": pct([r["a"][k] for r in rows], .25),
                "P75": pct([r["a"][k] for r in rows], .75),
                "σ": st.pstdev([r["a"][k] for r in rows])} for k in keys}


def vall(rows: list[dict], k: str) -> list[float]:
    return [r["a"][k] for r in rows]


def print_band(title: str, rows: list[dict], keys: list[str],
               works: int | None = None) -> dict:
    b = bandof(rows)
    nw = works if works is not None else len({r["work"] for r in rows})
    print(f"\n=== {title}（{len(rows)} 窗口 / {nw} 部作品）===")
    print(f"{'轴':<20}{'P10':>8}{'中位':>8}{'P90':>8}{'P25':>8}{'P75':>8}{'σ':>7}")
    for k in keys:
        v = b[k]
        print(f"{k:<20}{v['P10']:>8.2f}{v['中位']:>8.2f}{v['P90']:>8.2f}"
              f"{v['P25']:>8.2f}{v['P75']:>8.2f}{v['σ']:>7.2f}")
    return b


def med_pctl(ref: list[float], vals: list[float]) -> float:
    m = st.median(vals)
    return 100.0 * sum(1 for x in ref if x <= m) / len(ref)


def main() -> int:
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:                              # noqa: BLE001
        pass
    ap = argparse.ArgumentParser()
    ap.add_argument("--target", type=int, default=120, help="每位作者抽多少窗口")
    ap.add_argument("--n-perm", type=int, default=1000)
    ap.add_argument("--out", default=str(OUT))
    a = ap.parse_args()
    t0 = time.time()

    # ---- 语料 ----
    per_author, meta = {}, {}
    for nm, cands in PEERS.items():
        raw, drop, works, picked = [], [], [], None
        for mode, d in cands:
            raw = load_files(d) if mode == "files" else load_sections(d)
            if len(raw) < 3:
                continue
            works, drop = dedupe(raw)
            if len(works) >= 3:
                picked = (mode, d)
                break
        if not picked:
            print(f"- {nm}：语料不足（候选 {len(cands)} 处均 <3 篇），不入 H 带")
            meta[nm] = {"works": len(works), "raw": len(raw), "used": False}
            continue
        rows = author_rows(works, nm, a.target)
        per_author[nm] = rows
        meta[nm] = {"works": len(works), "raw": len(raw), "windows": len(rows),
                    "dropped_dupes": drop, "used": True,
                    "source": str(picked[1].relative_to(ROOT)), "mode": picked[0]}
        print(f"- {nm}：{len(raw)} 原始 → 去重 {len(works)} 篇 → {len(rows)} 窗口"
              f"（来源 {picked[1].relative_to(ROOT)}，{picked[0]}）"
              + (f"（丢 {len(drop)} 重复：{'; '.join(drop[:3])}）" if drop else ""))

    if len(per_author) < 2:
        print("\n!! 同语域作者不足 2 位，H 带不建。见 docs/H带-*.md")
        return 2

    H = [r for rows in per_author.values() for r in rows]
    H_works = {r["work"] for r in H}
    L_rows = [{"work": f"刘慈欣窗口{k}", "offset": -1, "author": "刘慈欣", "a": x}
              for k, x in enumerate(gc.author_windows())]
    keys = list(H[0]["a"])

    print(f"\nH 带：{len(H)} 窗口 / {len(H_works)} 部作品 / {len(per_author)} 位作者；"
          f"L 带：{len(L_rows)} 窗口")
    print(f"有效独立样本数（按作品计）：H = {len(H_works)}，L ≈ 46（单个合集文件里的作品数）")

    bH = print_band("H 带（多作者人类普遍带）", H, keys)
    bL = print_band("L 带（刘慈欣）", L_rows, keys, works=46)

    # ---- A. 构成作者能否过自己的带 ----
    print("\n=== 自检 A：构成作者过 H 带（中位落 P25–P75 + 与其余作者 KS）===")
    print(f"{'作者':<8}{'轴':<20}{'中位%':>8}{'KS D':>8}{'p置换':>8}{'判定':>7}")
    a_rows, a_pass_all = [], True
    for nm, rows in per_author.items():
        rest = [r for r in H if r["author"] != nm]
        for k in DISPERSION_AXES:
            mp = med_pctl(vall(rest, k), vall(rows, k))
            d, _ = ks_2samp(vall(rows, k), vall(rest, k))
            p = ks_perm_p(vall(rows, k), vall(rest, k), n_perm=a.n_perm, seed=11)
            inmid = bH[k]["P25"] <= st.median(vall(rows, k)) <= bH[k]["P75"]
            ok = (p > 0.05) and inmid
            a_pass_all &= ok
            a_rows.append({"author": nm, "axis": k, "median_pctl": mp,
                           "ks_D": d, "p_perm": p, "in_P25_P75": inmid, "pass": ok})
            print(f"{nm:<8}{k:<20}{mp:>7.1f}%{d:>8.3f}{p:>8.3f}{'过' if ok else '未过':>7}")
    print(f"自检 A 总判定：{'通过' if a_pass_all else '**未通过** —— 见下文结论'}")

    # ---- B. 作者间可分性（两两） ----
    print("\n=== 自检 B：作者间可分性（两两逐轴 KS）===")
    print(f"{'对比':<16}{'轴':<20}{'中位1':>9}{'中位2':>9}{'KS D':>8}{'p置换':>8}{'解释':>11}")
    b_rows = []
    for (n1, r1), (n2, r2) in itertools.combinations(per_author.items(), 2):
        for k in DISPERSION_AXES:
            v1, v2 = vall(r1, k), vall(r2, k)
            d, _ = ks_2samp(v1, v2)
            p = ks_perm_p(v1, v2, n_perm=a.n_perm, seed=12)
            sig = p <= 0.05
            b_rows.append({"pair": f"{n1}vs{n2}", "axis": k,
                           "med1": st.median(v1), "med2": st.median(v2),
                           "ks_D": d, "p_perm": p, "author_fingerprint": sig})
            print(f"{n1 + 'vs' + n2:<16}{k:<20}{st.median(v1):>9.2f}{st.median(v2):>9.2f}"
                  f"{d:>8.3f}{p:>8.3f}{'作者指纹' if sig else '人类共性':>11}")
    n_sig = sum(1 for r in b_rows if r["author_fingerprint"])
    print(f"→ {n_sig}/{len(b_rows)} 个「作者×轴」格显著：这些轴上不存在统一的「人类走廊」")

    # ---- C. H vs L ----
    print("\n=== 自检 C：H 带 vs L 带（显著的轴 = 目标作者的个人习惯）===")
    print(f"{'轴':<20}{'H中位':>9}{'L中位':>9}{'KS D':>8}{'p置换':>8}{'解释':>10}")
    c_rows = []
    for k in DISPERSION_AXES:
        vh, vl = vall(H, k), vall(L_rows, k)
        d, _ = ks_2samp(vl, vh)
        p = ks_perm_p(vl, vh, n_perm=a.n_perm, seed=13)
        sig = p <= 0.05
        c_rows.append({"axis": k, "H_med": st.median(vh), "L_med": st.median(vl),
                       "ks_D": d, "p_perm": p, "differs": sig})
        print(f"{k:<20}{st.median(vh):>9.2f}{st.median(vl):>9.2f}{d:>8.3f}"
              f"{p:>8.3f}{'L≠H' if sig else 'L≈H':>10}")

    # ---- D. 1c 同型自检 ----
    print("\n=== 自检 D（1c 同型）：H 带随机拆半 ×20，拒绝率应 ≈5% ===")
    rej_tot, K = 0, 20
    d_rows = []
    for k in DISPERSION_AXES:
        vals, rej = vall(H, k), 0
        for s in range(K):
            idx = list(range(len(vals)))
            random.Random(2000 + s).shuffle(idx)
            h1 = [vals[i] for i in idx[: len(vals) // 2]]
            h2 = [vals[i] for i in idx[len(vals) // 2:]]
            if ks_perm_p(h1, h2, n_perm=400, seed=s) <= 0.05:
                rej += 1
        rej_tot += rej
        d_rows.append({"axis": k, "reject": rej, "n": K})
        print(f"  {k:<20} 拒绝率 {rej:>2}/{K} = {100 * rej / K:>4.0f}%")
    rate_d = 100 * rej_tot / (K * len(DISPERSION_AXES))
    print(f"  总拒绝率 = {rate_d:.0f}%（应 ≈5%，上限 10%）")
    print(f"  {'通过' if rate_d <= 10 else '**未通过**：检验实现或口径有误，H 带不得使用'}")

    # ---- 写盘 ----
    stamp = time.strftime("%Y-%m-%dT%H:%M:%S%z")
    doc = {
        "meta": {
            "带": "H 带（多作者人类普遍带）",
            "口径": {"窗口": f"{WIN} 字非重叠、按作品全文均匀", "最小汉字占比": MIN_CJK,
                     "单部作品窗口上限": CAP_PER_WORK, "每人窗口上限": a.target,
                     "轴实现": "gate_calibration.axes（同一份实现，未复制）",
                     "独立性单位": "作品（不是窗口）"},
            "语义域": "中文科幻，1990s–2000s 杂志短中篇（与 L 带同语域、同体裁）",
            "作者来源": {
                "何夕": "本机已有 作品/何夕科幻小说合集（TXT）",
                "王晋康": "code/fetch_peer_wjk.py 抓取（公开网站未授权转载，仅本地研究）",
                "韩松": "code/fetch_peer_wjk.py 抓取（同上）",
            },
            "版权": "正文不入库；本文件只含统计量与窗口出处（作品名+偏移），不含正文片段",
            "L 带对照": "gate_calibration.author_windows()，200 窗口",
            "生成": stamp,
            "python": sys.version.split()[0],
            "耗时秒": round(time.time() - t0, 1),
        },
        "authors": {**meta, "刘慈欣": {"works": 46, "windows": len(L_rows),
                                       "note": "L 带；单合集文件 46 部作品，有效独立单位 ≈46"}},
        "bands": {"H": bH, "L": bL},
        "checks": {"A_author_passes_own_band": a_rows, "A_pass": a_pass_all,
                   "B_author_separability": b_rows, "B_sig_cells": n_sig,
                   "B_cells": len(b_rows),
                   "C_H_vs_L": c_rows,
                   "D_split_half": d_rows, "D_reject_pct": rate_d,
                   "D_pass": rate_d <= 10},
        "windows": [{"author": r["author"], "work": r["work"],
                     "offset": r["offset"], **{k: round(r["a"][k], 4) for k in keys}}
                    for r in H],
    }
    op = Path(a.out)
    op.parent.mkdir(parents=True, exist_ok=True)
    op.write_text(json.dumps(doc, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"\n→ {op}（{op.stat().st_size // 1024} KB，{len(H)} 窗口，耗时 {time.time() - t0:.0f}s）")
    print("结论必须标带：本文件的一切数值属 **H 带**，不可与 L 带百分位混引。")
    return 0


if __name__ == "__main__":
    sys.exit(main())
