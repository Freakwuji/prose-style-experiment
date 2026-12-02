# -*- coding: utf-8 -*-
"""构建 H 带 / L 带，跑 1c 自检，落盘 `results/gate.json`（M-A 的主产物）。

## 本脚本解决 §V3.3 M-A 的四项
1. **双带拆分**：L 带 = 刘慈欣（目标作者）；H 带 = 何夕 + 王晋康（同行，中文科幻短中篇）。
   旧版 `gate_calibration.py` 里 200 个窗口全来自刘慈欣，那只是 L 带，不能叫人类普遍带。
2. **`gate.json` 版本化**：输出带 `schema_version` / `built_at` / `provenance`（语料来源、
   每作者窗口数、样本量），换模型或换语料后可与旧文件并排比较；旧文件进 `results/_stale/`。
3. **三套口径合一**：轴实现只在 `code/gate_axes.py` 一处，本脚本是它唯一的建带入口。
4. **非重叠窗口**：`gate_axes.sample_windows` 的 step ≥ WIN，无 60% 重叠。

## 1c 自检（§V3.2）
带内窗口随机拆半 ×20 次，KS 置换 p≤0.05 记为拒绝；总拒绝率应 ≈5%，**上限 10%**。
- 对 L 带跑：检查「检验实现 + 窗口口径」（旧版在此得 8%，通过）；
- 对 H 带跑：H 带是**多作者混合分布**，若拒绝率显著高于 L 带，说明五根轴里至少有轴
  不是「人类共性」而是「单作者习惯」——这是 H 带存在的意义，也是必须报的数字。

用法：
    python code/build_bands.py           # 建带 + 1c + 写 results/gate.json
    python code/build_bands.py --quiet    # 只写盘，不打印明细
"""
from __future__ import annotations

import hashlib
import json
import random
import statistics as st
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import gate_axes as G  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
RESULTS = ROOT / "results"
OUT = RESULTS / "gate.json"

LIU = ROOT / "作品" / "刘慈欣小说全合集-50篇短中长.txt"

N_L = 200          # L 带窗口数（与旧版一致，保持可比）
N_H_PER = 120      # H 带每作者窗口数（3 作者 → 360 窗口）。用户 2026-12-02 裁决采用 3 作者版，与 code/h_band_lead.py 对齐


# ---------------------------------------------------------------- 语料装载
def load_h_peers(n_per: int) -> tuple[dict[str, list[dict]], dict]:
    """H 带语料**只走 `code/h_band.py` 的装载器**，避免出现第二套采样口径。

    `h_band.py` 的三条口径比本文件自己写得更严，必须服从：
      · 窗口按作品顺序硬切、互不重叠（step=WIN）；
      · 单部作品最多贡献 `CAP_PER_WORK=6` 个窗口（防一部长篇吞掉整条带）；
      · 去重按 6-gram Jaccard ≥0.5（何夕目录里 1.txt…11.txt 与分篇文件重复）。
    """
    import h_band as HB  # noqa: E402

    per_auth, meta = {}, {}
    for nm, cands in HB.PEERS.items():
        works, drop, raw_n, picked = [], [], 0, None
        for mode, d in cands:
            raw = HB.load_files(d) if mode == "files" else HB.load_sections(d)
            raw_n = len(raw)
            if raw_n < 3:
                continue
            works, drop = HB.dedupe(raw)
            if len(works) >= 3:
                picked = (mode, d)
                break
        if len(works) < 3:
            meta[nm] = {"used": False, "raw_files": raw_n, "works": len(works)}
            continue
        rows = HB.author_rows(works, nm, n_per)
        per_auth[nm] = [r["a"] for r in rows]
        meta[nm] = {"used": True, "raw_files": raw_n, "works": len(works),
                    "windows": len(rows), "dropped_dupes": len(drop),
                    # 出处必须写死：王晋康盘上有两套语料（155 节 / 27 篇），
                    # 选哪一套会让 para_end_ratio、para_end_cv 的判定翻转（见 docs/H带-*§7）。
                    "source": str(picked[1].relative_to(ROOT)),
                    "loader": picked[0],
                    "cap_per_work": HB.CAP_PER_WORK,
                    "dropped_examples": drop[:6]}
    return per_auth, meta


# ---------------------------------------------------------------- 1c 自检
def self_check(rows: list[dict], K: int = 20, n_perm: int = 400) -> dict:
    per_axis, total_rej = {}, 0
    for k in G.DISPERSION_AXES:
        vals = [r[k] for r in rows]
        rej = 0
        for s in range(K):
            idx = list(range(len(vals)))
            random.Random(1000 + s).shuffle(idx)
            h1 = [vals[i] for i in idx[: len(vals) // 2]]
            h2 = [vals[i] for i in idx[len(vals) // 2:]]
            if G.ks_perm_p(h1, h2, n_perm=n_perm, seed=s) <= 0.05:
                rej += 1
        per_axis[k] = {"reject": rej, "K": K, "rate_pct": 100 * rej / K}
        total_rej += rej
    overall = 100 * total_rej / (K * len(G.DISPERSION_AXES))
    return {"per_axis": per_axis, "overall_reject_pct": overall,
            "pass": overall <= 10, "threshold_pct": 10}


def summarise(rows: list[dict]) -> dict:
    out = {}
    for k in G.ALL_AXES:
        vals = [r[k] for r in rows]
        out[k] = {"p10": G.pct(vals, .10), "p25": G.pct(vals, .25), "median": G.pct(vals, .50),
                  "p75": G.pct(vals, .75), "p90": G.pct(vals, .90), "sd": G.sd(vals)}
    return out


def main() -> int:
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass
    quiet = "--quiet" in sys.argv

    # ---- L 带
    liu_text = G.read_any(LIU)
    Lw = G.sample_windows(liu_text, N_L)
    if len(Lw) < 100:
        print(f"!! L 带只抽到 {len(Lw)} 窗口")
        return 1

    # ---- H 带：何夕 + 王晋康（装载器来自 code/h_band.py，单一口径）
    per_auth, h_meta = load_h_peers(N_H_PER)
    used = [nm for nm, m in h_meta.items() if m["used"]]
    if len(used) < 2:
        print(f"!! H 带可用作者只有 {len(used)} 位（{used}），不满足 ≥2；M-A 记未过")
        return 1
    Hw = [r for nm in used for r in per_auth[nm]]

    bands = {
        "L": {"author": "刘慈欣", "role": "目标作者", "windows": Lw},
        "H": {"author": "+".join(used), "role": "同行对照（多作者）", "windows": Hw},
    }
    for nm in used:
        bands[f"H_{nm}"] = {"author": nm, "role": "同行对照（单作者，供诊断）",
                            "windows": per_auth[nm]}

    payload = {
        # v2：H 带由 2 作者 200 窗 → 3 作者 360 窗（用户 2026-12-02 裁决）
        "schema_version": "gate-2.0",
        "built_at": None,   # 下面填
        "script": "code/build_bands.py",
        "axes_module": "code/gate_axes.py",
        "criteria": "plans/00-goal.md §V3.1/§V3.2",
        "window": {"size_cjk": G.WIN, "overlap": "none", "min_cjk_ratio": G.MIN_CJK},
        "provenance": {
            "L": {"path": str(LIU.relative_to(ROOT)), "note": "刘慈欣小说全合集（盘上，未入库）"},
            "H": {"authors": used, "loader": "code/h_band.py（PEERS / load_* / dedupe / author_rows）",
                  "per_author": h_meta,
                  "license": "何夕/王晋康作品版权归作者及出版方；王晋康语料取自公开 GitHub 仓库"
                             "VeejaLiu/ScienceFictionCollection 的 `010 - 王晋康` 目录（公开整理"
                             "**不构成授权**）。仅本地统计，语料不入库（.gitignore 已排除 /作品/）。"},
            "fetch": "code/fetch_h_band.py（王晋康 27 篇；何夕 34 文件→去重后见 per_author）",
        },
        "n_windows": {k: len(v["windows"]) for k, v in bands.items()},
        "bands": {}, "self_check_1c": {}, "compare": {},
    }

    import datetime
    payload["built_at"] = datetime.datetime.now().astimezone().isoformat(timespec="seconds")

    for key, b in bands.items():
        payload["bands"][key] = {
            "author": b["author"], "role": b["role"],
            "n": len(b["windows"]), "stats": summarise(b["windows"]),
            # 存原始轴值：下游要算精确百分位与 KS 必须用它，只存分位是算不回去的
            "values": {a: [round(r[a], 6) for r in b["windows"]] for a in G.ALL_AXES},
        }
        payload["self_check_1c"][key] = self_check(b["windows"])

    # ---- L 带 vs H 带：哪几根轴是「这个人」而非「人」
    for k in G.ALL_AXES:
        lv = [r[k] for r in Lw]
        hv = [r[k] for r in Hw]
        d, _ = G.ks_2samp(lv, hv)
        p = G.ks_perm_p(lv, hv, n_perm=2000, seed=11)
        in_h = 100 * sum(1 for v in lv if G.pct(hv, .25) <= v <= G.pct(hv, .75)) / len(lv)
        payload["compare"][k] = {
            "L_median": G.pct(lv, .5), "H_median": G.pct(hv, .5),
            "ks_D": d, "p_perm": p, "differs": p <= 0.05,
            # 目标作者窗口落在 H 带 P25–P75 的比例：低 = 该轴是作者习惯而非人类共性
            "L_in_H_mid_pct": in_h,
        }

    # ---- 作品级精度交叉核对（读 code/cluster_boot.py 的产物，不另造一套实现）
    # 窗口级置换 p 会系统性偏乐观：360 个窗口只来自 169 部作品（单篇最多 6 窗）。
    # 没有簇重采样拒绝率的轴**不得**以窗口级 p 声称「稳健」，这里显式标出来。
    cb_path = ROOT / "results" / "cluster_boot.json"
    cb = json.loads(cb_path.read_text(encoding="utf-8")) if cb_path.exists() else None
    if cb:
        for k, row in payload["compare"].items():
            rej = cb["L_vs_H"].get(k, {}).get("拒绝率")
            row["cluster_reject_rate"] = rej
            if rej is None:
                row["robust"] = "未做簇重采样（不得以窗口级 p 声称稳健）"
            elif row["differs"] and rej >= 0.95:
                row["robust"] = "稳健分开"
            elif row["differs"] and rej < 0.95:
                row["robust"] = f"窗口级显著但簇重采样仅 {rej:.1%} → 边缘，不宜作判据"
            elif rej >= 0.95:
                row["robust"] = f"⚠ 与簇重采样矛盾（窗口级 p={row['p_perm']:.3f} 未检出，簇拒绝率 {rej:.1%}）"
            else:
                row["robust"] = "未检出"
        payload["cluster_crosscheck"] = {
            "source": "results/cluster_boot.json",
            "note": "cluster_boot 与本波段同语料（何夕/王晋康/韩松，169 部作品）；"
                    "设计效应 1.11–1.53 已计入其簇重采样。窗口级 compare 仅供诊断。",
            "n_robust_separating": sum(1 for r in payload["compare"].values()
                                       if r.get("robust") == "稳健分开"),
            "n_marginal": sum(1 for r in payload["compare"].values()
                              if "边缘" in str(r.get("robust"))),
            "n_no_cluster_check": sum(1 for r in payload["compare"].values()
                                      if "未做簇重采样" in str(r.get("robust"))),
        }

    # ---- 作者过带比例（旧式诊断，不得作通过线）
    diag = {}
    for k_n in (6, 7, 13):
        keys = G.ALL_AXES[:k_n]
        inside = sum(1 for r in Lw if all(
            payload["bands"]["H"]["stats"][a]["p10"] <= r[a] <= payload["bands"]["H"]["stats"][a]["p90"]
            for a in keys))
        diag[f"L_pass_H_{k_n}axes_pct"] = 100 * inside / len(Lw)
    payload["diagnostics"] = diag

    # ---- 口径合一留证（M-A R1-e）
    import audit_tier1 as A  # noqa: E402  局部 import：它依赖 make_r6_batch

    step = max(G.WIN, (len(liu_text) - G.WIN) // (N_L * 2))
    chunks, i = [], 0
    while len(chunks) < N_L and i < len(liu_text) - G.WIN:
        c = liu_text[i:i + G.WIN]
        i += step
        if G.window_ok(c) and G.axes(c):
            chunks.append(c)
    uni = {"check_script": "code/check_axes_unified.py", "chunks": len(chunks),
           "current_max_abs_diff": {}, "legacy_max_abs_diff": {}}
    for a in G.TIER1_AXES:
        dn = do = 0.0
        for c in chunks:
            cur, new, old = A.axes(c), G.axes(c), A.LEGACY_axes(c)
            if cur and new:
                dn = max(dn, abs(cur[a] - new[a]))
            if old and new:
                do = max(do, abs(old[a] - new[a]))
        uni["current_max_abs_diff"][a] = dn
        uni["legacy_max_abs_diff"][a] = do
    uni["pass"] = all(v <= 1e-9 for v in uni["current_max_abs_diff"].values())
    payload["axis_unification"] = uni

    # ---- 已作废的旧口径（留档，防止有人再引用）
    payload["retired_claims"] = [
        {"what": "「人类基线」= 刘慈欣 200 窗口",
         "why": "单作者带不是人类普遍带；§V3.1(2) 明令禁止用 L 带评「像不像人」",
         "replaced_by": "L 带（刘慈欣）+ H 带（何夕+王晋康），两条带分开报"},
        {"what": "「人类段末<10字% = 58.6%」（code/make_r23_batch.py 的 prompt 目标 ≥45）",
         "why": "来源是 24 窗口基准；200 窗口真值中位 33.3（L 带）/ 35.5（H 带）",
         "replaced_by": "见 results/gate.json 的 bands.L.stats.para_end_short10%.median"},
        {"what": "audit_tier1 旧七轴口径（len(s) 含标点 / 只认“”/≤4字句剥引号）",
         "why": "与另两处口径不一致，5/7 根轴曾分叉（段均长最大差 32.4）",
         "replaced_by": "code/gate_axes.py 单一实现；旧实现留为 LEGACY_axes 仅作留证"},
        {"what": "旧审计的 step=400 重叠窗口（60% 重叠，有效独立样本 ≈105）",
         "why": "非独立样本会低估不确定度",
         "replaced_by": "gate_axes.sample_windows（step≥WIN，非重叠）"},
    ]

    RESULTS.mkdir(exist_ok=True)
    OUT.write_text(json.dumps(payload, ensure_ascii=False, indent=1), encoding="utf-8")

    if not quiet:
        desc = "、".join(f"{nm} {h_meta[nm]['windows']}"
                        for nm in used)
        print(f"L 带 {len(Lw)} 窗口（刘慈欣）  H 带 {len(Hw)} 窗口（{desc}）")
        for nm in used:
            m = h_meta[nm]
            print(f"  {nm}：{m['raw_files']} 文件 → 去重 {m['works']} 篇 → "
                  f"{m['windows']} 窗口（单篇上限 {m['cap_per_work']}，丢 {m['dropped_dupes']} 重复）")
        print("\n=== 1c 自检（带内随机拆半 ×20，KS 置换 p，上限 10%）===")
        for key in list(payload["self_check_1c"]):
            sc = payload["self_check_1c"][key]
            print(f"  {key:<8} 总拒绝率 {sc['overall_reject_pct']:>5.1f}%  "
                  f"{'通过' if sc['pass'] else '未过'}")
            for ax, d in sc["per_axis"].items():
                print(f"      {ax:<18} {d['reject']:>2}/{d['K']} = {d['rate_pct']:>3.0f}%")
        print("\n=== L 带 vs H 带（p≤0.05 记「该轴是作者习惯，不是人类共性」）===")
        print(f"{'轴':<20}{'L中位':>9}{'H中位':>9}{'KS D':>8}{'p置换':>8}  {'L落H中段':>9}")
        for k in G.ALL_AXES:
            c = payload["compare"][k]
            flag = "  ← 分得开" if c["differs"] else ""
            print(f"{k:<20}{c['L_median']:>9.2f}{c['H_median']:>9.2f}"
                  f"{c['ks_D']:>8.3f}{c['p_perm']:>8.3f}{c['L_in_H_mid_pct']:>8.0f}%{flag}")
        print(f"\n诊断（不得作通过线）：刘慈欣窗口过 H 带 P10–P90 —— "
              f"7 轴 {diag['L_pass_H_7axes_pct']:.0f}%、13 轴 {diag['L_pass_H_13axes_pct']:.0f}%")
        print(f"\n已写 {OUT}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
