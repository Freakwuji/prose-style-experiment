# -*- coding: utf-8 -*-
"""M-7：生成 E-vs-F 的正反双版本配对包（零生成，只用已有样本），并给出补判者的分配表。

为什么需要：判者侧唯一缺失的对比是 E vs F（`M2-结论` §三、`M-决策` D2-B）。
项目自带的 `code/make_pairs_balanced.py` 分配逻辑是 `n = min(len(o0), len(o1))`，
即**每道题只判一次 → 单元数被题数封顶**（4 场景 × 2 顺序 = 8 题 → 4 判者 → 8 单元），
所以 R14m1/R14m2/R15p0/R16m3 全都是 8 单元，达不到项目自定的 n≥16。
本脚本补两样东西：
  1) E-vs-F 的 8 个题包（文本 + 键），交给项目自己拷进 evals/blind/efbal/；
  2) 分配表：同一批题重复判 2 次（8 位判者）或 4 次（16 位判者），把单元数拉到 16 / 32；
     以及 R16m3 的"补判者"表（j5–j8），只加人不加题。

只写 analysis_ext/out/，不碰 results/、evals/、docs/。
用法：python analysis_ext/m_packet.py [--dry]
"""
from __future__ import annotations

import json
import math
import shutil
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
OUT = HERE / "out"
sys.path.insert(0, str(ROOT / "code"))

from make_pairs_balanced import INSTR_HEAD, load, norm   # noqa: E402
from make_r6_batch import SRC_DIR, clean                  # noqa: E402
from metrics import n_chars                               # noqa: E402

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

DRY = "--dry" in sys.argv
PKG = OUT / "packet_ef"
BASE, VARIANT = "r7", "r8"        # 基准 = E(r7)，变体 = F(r8)
BASE_ARM, VAR_ARM = "e", "f"
TAG = "efbal"


def C(n, k):
    return math.comb(n, k)


def two_sided(k, n):
    return min(1.0, sum(C(n, i) for i in range(n + 1) if abs(i - n / 2) >= abs(k - n / 2)) / 2 ** n)


def power_at(p1, n, lo, hi):
    return (sum(C(n, i) * p1 ** i * (1 - p1) ** (n - i) for i in range(0, lo + 1)) +
            sum(C(n, i) * p1 ** i * (1 - p1) ** (n - i) for i in range(hi, n + 1)))


def crit(n):
    cs = [k for k in range(n + 1) if two_sided(k, n) <= 0.05]
    return max([k for k in cs if k < n / 2] or [0]), min([k for k in cs if k > n / 2] or [n])


def build_packets():
    base, new = load(BASE, BASE_ARM), load(VARIANT, VAR_ARM)
    key, qi = {}, 0
    for sid in ("s1", "s2", "s3", "s4"):
        if sid not in base or sid not in new:
            print(f"!! 缺样本 {sid}")
            continue
        ref_f = SRC_DIR / f"{sid}.txt"
        if not ref_f.exists():
            print(f"!! 缺参照 {ref_f}")
            return None, None
        ref = clean(ref_f.read_text(encoding="utf-8", errors="replace"))
        for order in (0, 1):
            qi += 1
            qid = f"q{qi:02d}"
            a, b = (new[sid], base[sid]) if order == 0 else (base[sid], new[sid])
            key[qid] = {"variant": VAR_ARM, "scene": sid, "order": order,
                        "var_label": "甲" if order == 0 else "乙",
                        "chars": {"甲": n_chars(a), "乙": n_chars(b)}}
            txt = INSTR_HEAD + f"\n【参照】\n{ref}\n\n【甲】\n{a}\n\n【乙】\n{b}\n"
            if not DRY:
                PKG.mkdir(parents=True, exist_ok=True)
                (PKG / f"{qid}.txt").write_text(txt, encoding="utf-8")
    return key, qi


def assign_waves(key: dict, waves: int) -> dict:
    """每道题判 `waves` 次；每位判者一题变体在甲、一题在乙，且两题不同场景。

    波间错开 offset，避免不同判者拿到完全相同的题对（项目要求"每位判者拿不同的题"）。
    offset 取 1..n-1，永不为 0，否则两道题会撞同一场景。
    """
    o0 = [q for q in key if key[q]["order"] == 0]
    o1 = [q for q in key if key[q]["order"] == 1]
    n = min(len(o0), len(o1))
    out = {}
    for w in range(waves):
        off = 1 + (w % max(1, n - 1))
        for k in range(n):
            j = f"j{w * n + k + 1}"
            out[j] = [o0[k], o1[(k + off) % n]]
    return out


def extra_assign_r16() -> dict | None:
    """给已有的 r16m3 补判者：每题再判一次，共 4 位新判者（j5–j8）。"""
    p = ROOT / "results" / "blind_keys" / "r16m3.json"
    if not p.exists():
        return None
    d = json.loads(p.read_text(encoding="utf-8-sig"))
    qs = [q for q in d if q.startswith("q")]
    o0 = [q for q in qs if d[q].get("order") == 0]
    o1 = [q for q in qs if d[q].get("order") == 1]
    n = min(len(o0), len(o1))
    cur = {k for k in (d.get("_assign") or {}) if k != "_assign"}
    start = len(cur)
    out = {}
    for k in range(n):
        # 已有 4 位用的是 offset=1，补的这批用 offset=2，避免拿到完全相同的题对
        out[f"j{start + k + 1}"] = [o0[k], o1[(k + 2) % n]]
    return {"existing_judges": start, "extra": out,
            "note": "把 extra 合并进 results/blind_keys/r16m3.json 的 _assign；题文件不用动"}


def t_power():
    r = ["| 单元数 n | 临界域（双侧 5%，精确） | 真值 62.5% 时功效 | 75% | 87.5% |", "|---|---|---|---|---|"]
    for n in (6, 8, 16, 24, 32):
        lo, hi = crit(n)
        r.append(f"| {n} | ≤{lo} 或 ≥{hi} | {power_at(0.625, n, lo, hi):.2f} | "
                 f"{power_at(0.75, n, lo, hi):.2f} | {power_at(0.875, n, lo, hi):.2f} |")
    return "\n".join(r)


def main() -> int:
    key, nq = build_packets()
    if key is None:
        return 1
    w1 = assign_waves(key, 1)
    w2 = assign_waves(key, 2)
    w4 = assign_waves(key, 4)
    extra = extra_assign_r16()

    # 自检：甲乙均衡、每题判读次数
    counts = {}
    for jset in (w4,):
        for qs in jset.values():
            for q in qs:
                counts[q] = counts.get(q, 0) + 1
    sides = {"甲": sum(1 for q in key if key[q]["var_label"] == "甲"),
             "乙": sum(1 for q in key if key[q]["var_label"] == "乙")}
    units_per_q = sorted(set(counts.values()))

    meta = {"tag": TAG, "base": f"{BASE}/{BASE_ARM}", "variant": f"{VARIANT}/{VAR_ARM}",
            "n_questions": nq, "sides": sides, "units_wave1": sum(len(v) for v in w1.values()),
            "units_wave2": sum(len(v) for v in w2.values()), "units_wave4": sum(len(v) for v in w4.values()),
            "units_per_question": counts, "extra_r16": extra,
            "assign_wave1": w1, "assign_wave2": w2, "assign_wave4": w4}
    if not DRY:
        (PKG / "key.json").write_text(json.dumps({**key, "_assign": w4}, ensure_ascii=False, indent=1),
                                      encoding="utf-8")
        (PKG / "assign_wave4.json").write_text(json.dumps({"j-wave": w4}, ensure_ascii=False, indent=1),
                                               encoding="utf-8")
        (OUT / "m_packet.json").write_text(json.dumps(meta, ensure_ascii=False, indent=1), encoding="utf-8")

    print(f"[包] {nq} 题 → {PKG}（{len(list(PKG.glob('q*.txt')))} 个 txt）甲乙={sides}")
    print(f"[分配] 题数={nq}；1 波={meta['units_wave1']} 单元，2 波={meta['units_wave2']}，4 波={meta['units_wave4']}")
    print(f"[自检] 每题判读次数={units_per_q}（应单一值）；R16 补判者={'有' if extra else '无'}")

    doc = f"""# M5-流程决定：把单元数从 8 拉到 16/32，并把 E-vs-F 补进判读

> 第五轮，零生成。代码 `analysis_ext/m_packet.py`，数据 `out/m_packet.json`、
> 题包 `out/packet_ef/`（{nq} 个 txt + `key.json`）。
> 决定的是**流程**，不是结论：这一轮不改任何判据，只解决"样本量被封顶"。

## 一 决定 F1：E-vs-F 补进判读（项目自定的 D2-B，至今缺失）

判据给 F 的账最好（2 根 vs E 的 4 根），判者从未见过这一对。
题包：{nq} 题（4 场景 × 2 顺序，正反双版本），基准 = `{BASE}/{BASE_ARM}`，变体 = `{VARIANT}/{VAR_ARM}`。
生成方式与 `code/make_pairs_balanced.py` 完全一致（同一 `INSTR_HEAD`、同一 `norm`、同一 `clean`），
**区别只在分配**：本脚本让每道题被判 2 次或 4 次，而不是 1 次。

拷法（两行，你们自己执行）：

```
xcopy /E /I analysis_ext\\out\\packet_ef  evals\\blind\\{TAG}
copy analysis_ext\\out\\packet_ef\\key.json  results\\blind_keys\\{TAG}.json
```

## 二 决定 F2：单元数按设计定，不按"有几个题"定

项目自带的分配是 `n = min(len(o0), len(o1))` → **每道题只判一次 → 单元数 = 题数**。
于是所有包都停在 8 单元，而预注册写的是 n≥16。这张表说明差的不是一点：

{t_power()}

- n=8：只有 0/8 或 8/8 才显著；真实 75% 偏好时功效 **{power_at(0.75, 8, *crit(8)):.2f}**。
- n=16：临界 ≤{crit(16)[0]}/16；75% 时功效 **{power_at(0.75, 16, *crit(16)):.2f}**。
- n=32：临界 ≤{crit(32)[0]}/32；75% 时功效 **{power_at(0.75, 32, *crit(32)):.2f}**，这才是项目 §十三 自定的门槛。

**决定**：E-vs-F 走 **2 波 = {meta['units_wave2']} 单元**（8 位判者 × 2 题，每题判 2 次）；
预算允许再补第 2 波到 **{meta['units_wave4']}**。分配表已算好：`out/packet_ef/assign_wave4.json`。
（判者严重不足时的保底：1 波 {meta['units_wave1']} 单元，只能做描述性报告，不许写"显著"。）

**上限提醒**：只有 4 个场景时，"一位判者拿两道不同场景"的配法只有 3 种偏移，
所以第 4 波（j13–j16）必然回到第 1 波的题对——16 位判者之后再加人只是重复同样的题。
要真正扩大独立样本，得**加场景**（`results/samples_r7`、`samples_r8` 目前各 4 个），不是加判者。

## 三 决定 F3：R16m3 只加人、不加题

`r16m3.json` 现在 4 位判者（j1–j4）、8 单元。把下面这份合并进 `_assign` 即得 16 单元，
题文件一个不用改：

```json
{json.dumps(extra['extra'] if extra else {}, ensure_ascii=False, indent=2)}
```

这与 F2 是同一件事：**同样的文本，多一位独立判者，功效从 {power_at(0.75, 8, *crit(8)):.2f} 升到 {power_at(0.75, 16, *crit(16)):.2f}**。

## 四 必须写进报告的两条口径

1. **重复判读≠独立样本**：同一道题被判 2–4 次，判者不同但文本相同，单元之间不独立。
   报告须同时给"按判读计的 n"和"按题计的簇数（{nq // 2} 对）"，并注明用哪种做的检验。
   若两种口径结论不同，**以题簇口径为准**（更保守）。
2. **参照文本带 OCR 错字**：E-vs-F 两侧都是机写，参照只作风格锚，错字对两侧影响相同；
   但报告里应说明参照的存在（它可能把判断拉向"像不像那段原文"而不是"谁更好"）。

## 五 这一轮不做什么

- 不替项目跑判读、不写 `evals/`、不碰 `results/`；题包放在我的目录，等你们拷。
- 不改任何判据与阈值；F1–F3 只涉及"判几次、判几题"。
- 不把 n=8 的结果事后解释成显著——`M4-预测与结构` §三 已把三条预测先定死。
"""
    (HERE / "M5-流程决定.md").write_text(doc, encoding="utf-8")
    print(f"写入 M5-流程决定.md；M5 文档字符数 {len(doc)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
