# -*- coding: utf-8 -*-
"""**带子阅读器 + 样本打分**（原 L 带校准脚本，2026-12-02 降级为薄壳）。

## 为什么改成薄壳
本文件原先自带一份 13 轴实现，`audit_tier1.py` 自带七轴，`make_r23_batch.py` 自带三轴目标——
同一份文本在三处算出不同数值（实测 5/7 根轴分叉，段均长最大差 32.4）。
§V3.3 M-A 要求「三套口径合一」，合一的唯一做法是**轴只在 `code/gate_axes.py` 实现一次**。
所以本文件不再实现任何轴，只：

1. 从 `code/gate_axes.py` 重新导出名字（`axes` / `pct` / `ks_2samp` / `ks_perm_p` /
   `DISPERSION_AXES` / `WIN` / `MIN_CJK` / `CJK`），让 `code/h_band.py` 等旧调用点不改一行；
2. `author_windows()` = **L 带**（目标作者刘慈欣），保留旧名以免破坏调用；
3. 命令行：打印 `results/gate.json` 里的 **L 带与 H 带**，并给样本打分 / 跑判据 1b。

## 两条带的读法（§V3.1(2)，不得混用）
- **L 带**（刘慈欣 200 窗口）回答「像不像他」。用 H 带评「像不像刘慈欣」会惩罚作者本人的
  离散度——实测刘慈欣窗口落 H 带 P10–P90 只有 **16%（七轴）/ 9%（十三轴）**。
- **H 带**（何夕 + 王晋康 + 韩松，共 360 窗口）回答「像不像人写的」。用 L 带评「像不像人」
  等于把一个人的用词习惯当人类共性。

## 已知功效限制（必须随结论一起报）
n=5 的臂对 200 个带内窗口做 KS，**功效极低**：p>0.05 只说明「未检出差异」，
**不说明分布相同**。要证「相同」需 TOST 或 n≥48（§V3.2 判据 2 已用配对设计绕开这个问题）。

用法：
    python code/gate_calibration.py                  # 打印两带 + 1c 状态
    python code/gate_calibration.py a.md b.md ...     # 再给样本打 1b 分（≥5 个才跑 KS）
    python code/gate_calibration.py --band H a.md     # 用 H 带打分（回答「像不像人」）
只读，不写盘。
"""
from __future__ import annotations

import json
import statistics as st
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))

# ---- 唯一口径：只从这里来，本文件不实现任何轴 ----
import gate_axes as G  # noqa: E402,F401
from gate_axes import (ALL_AXES, AXIS_CN, CJK, DISPERSION_AXES,  # noqa: E402,F401
                       MIN_CJK, TIER1_AXES, WIN, axes, ks_2samp, ks_perm_p, pct)

ROOT = Path(__file__).resolve().parent.parent
CORPUS = ROOT / "作品" / "刘慈欣小说全合集-50篇短中长.txt"
GATE = ROOT / "results" / "gate.json"

BAND = "L 带（目标作者：刘慈欣）"
N_WIN = 200


def author_windows(n_want: int = N_WIN) -> list[dict[str, float]]:
    """**L 带**窗口：全文均匀、互不重叠。旧名保留，供 `h_band.py` 调用。"""
    return G.sample_windows(G.read_any(CORPUS), n_want)


def _load_gate() -> dict | None:
    if not GATE.exists():
        return None
    try:
        return json.loads(GATE.read_text(encoding="utf-8"))
    except Exception:
        return None


def _print_band_table(title: str, rows: dict, keys: list[str]) -> None:
    print(f"\n=== {title} ===")
    print(f"{'轴':<20}{'P10':>8}{'中位':>8}{'P90':>8}{'P25':>8}{'P75':>8}{'σ':>7}")
    for k in keys:
        v = rows[k]
        print(f"{k:<20}{v['p10']:>8.2f}{v['median']:>8.2f}{v['p90']:>8.2f}"
              f"{v['p25']:>8.2f}{v['p75']:>8.2f}{v['sd']:>7.2f}")


def main() -> int:
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass

    argv = [a for a in sys.argv[1:] if a != "--band"]
    band_key = "L"
    if "--band" in sys.argv:
        i = sys.argv.index("--band")
        if i + 1 < len(sys.argv):
            band_key = sys.argv[i + 1].upper()
            argv = [a for a in sys.argv[1:] if a not in ("--band", band_key)]

    g = _load_gate()
    if g is None:
        print("!! 找不到 results/gate.json —— 先跑 `python code/build_bands.py`")
        return 1

    print(f"gate.json：schema {g['schema_version']}，建于 {g['built_at']}")
    _h = g["n_windows"]
    _parts = " + ".join(f"{a} {_h[f'H_{a}']}" for a in
                        (m for m in g["provenance"]["H"]["per_author"]
                         if g["provenance"]["H"]["per_author"][m].get("used")))
    print(f"窗口：L={_h['L']}，H={_h['H']}（{_parts}）")

    for key, label in (("L", "L 带（目标作者：刘慈欣）→「像不像他」"),
                       ("H", "H 带（何夕+王晋康+韩松，逐作者比）→「像不像人写的」")):
        _print_band_table(label, g["bands"][key]["stats"],
                          ALL_AXES if key == band_key else DISPERSION_AXES)

    print("\n=== 1c 自检状态（带内拆半 ×20，上限 10%）===")
    for key in ["L", "H"] + [f"H_{a}" for a in g["provenance"]["H"]["per_author"] if g["provenance"]["H"]["per_author"][a].get("used")]:
        if key not in g["self_check_1c"]:
            continue
        sc = g["self_check_1c"][key]
        print(f"  {key:<8} 总拒绝率 {sc['overall_reject_pct']:>5.1f}%  "
              f"{'通过' if sc['pass'] else '未过'}")
    print("\n（P10–P90 仅作诊断，**不得作通过线**，见 §V3.2 1b）")

    # ---- 样本打分：与所选带的**原始窗口值**比（gate.json 存了 values） ----
    ref = {k: g["bands"][band_key]["values"][k] for k in ALL_AXES}
    samples: dict[str, dict[str, float]] = {}
    for arg in argv:
        p = Path(arg)
        if not p.is_absolute():
            p = ROOT / arg
        if not p.exists():
            print(f"\n!! 找不到 {p}")
            continue
        a = axes(p.read_text(encoding="utf-8-sig", errors="replace"))
        if not a:
            print(f"\n!! {p.name} 样本过短或分段不足，无法打分")
            continue
        samples[p.name] = a
        print(f"\n=== {p.name}（对照 {band_key} 带） ===")
        print(f"{'轴':<20}{'值':>9}{'带内百分位':>11}{'P10–P90':>10}")
        for k in ALL_AXES:
            pctl = 100 * sum(1 for x in ref[k] if x <= a[k]) / len(ref[k])
            v = g["bands"][band_key]["stats"][k]
            inside = "在带内" if v["p10"] <= a[k] <= v["p90"] else "出带"
            print(f"{k:<20}{a[k]:>9.2f}{pctl:>10.1f}%{inside:>10}")
        # 接线盲区提示：这 13 根轴里没有「跨句重复量」，顶针也不在带表里。
        # 不算分、不改判定，只把读者往对的地方引（plans/60 §2、plans/61）。
        try:
            sys.path.insert(0, str(Path(__file__).resolve().parent))
            from probe_defects import rate_of_text as _anad  # 延迟导入，避免循环
            print(f"{'【未入闸】顶针/千字':<14}{_anad(p.read_text(encoding='utf-8', errors='replace')):>9.2f}"
                  f"{'（候选轴 v3.15-d，阈值 3.0，见 plans/61）':>28}")
        except Exception:      # noqa: BLE001  —— 提示行失败不能影响打分
            pass

    if 1 <= len(samples) < 5:
        print(f"\n!! 只有 {len(samples)} 个样本 < 5：按 §V3.2 1b 记「未检出」，"
              f"不得声称通过。")
    elif len(samples) >= 5:
        print(f"\n=== 判据 1b：五根离散度轴 vs {band_key} 带（KS + 置换 p，n={len(samples)}）===")
        print(f"{'轴':<20}{'臂中位':>9}{'中位百分位':>11}{'KS D':>8}{'p置换':>8}{'判定':>8}")
        all_pass = True
        for k in DISPERSION_AXES:
            vals = [s[k] for s in samples.values()]
            d, _ = ks_2samp(vals, ref[k])
            p = ks_perm_p(vals, ref[k], n_perm=2000, seed=7)
            med = st.median(vals)
            med_pctl = 100 * sum(1 for x in ref[k] if x <= med) / len(ref[k])
            v = g["bands"][band_key]["stats"][k]
            in_mid = v["p25"] <= med <= v["p75"]
            ok = (p > 0.05) and in_mid
            all_pass &= ok
            print(f"{k:<20}{med:>9.2f}{med_pctl:>10.1f}%{d:>8.3f}{p:>8.3f}"
                  f"{'通过' if ok else '未过':>8}")
        print(f"\n1b 总判定：{'通过' if all_pass else '未通过'}（对照 {band_key} 带）")
        print("注意：n=5 时 KS 功效很低，p>0.05 只说明「未检出差异」，**不说明分布相同**。")
        print("      要证「相同」需 n≥48 或 TOST；要证「更好」用 §V3.2 判据 2B 的配对设计。")

    return 0


if __name__ == "__main__":
    sys.exit(main())
