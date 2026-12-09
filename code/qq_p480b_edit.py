# -*- coding: utf-8 -*-
"""P167 / plans/480b：等强度对照臂的**标记保留器**（纯本地、无 LLM 调用）。

为什么不是「插删」而是「保留 k 个」：本仪器的 C（`defect_axes`）数的是
「好像/如同/仿佛/宛如/像 + 之后 18 字内有 ≥2 汉字」的**次数**，粒度是「一个标记」。
120 篇基座里，P161 的 `simback` 中位 C=7.94/千字（远高于人锚 1.39），`simoff` 中位 0.00。
所以两档等强度操纵只能由「留下的标记个数」给出：

    c_lo：留 k 个标记（目标 0.7×人锚 ≈ 0.97/千字）
    c_hi：留 k+1 个标记（目标 1.4×人锚 ≈ 1.95/千字）

被去掉的标记一律替换成**同长度的非触发标记**（好像/仿佛/宛如/如同→似乎，像→如），
因此**篇幅逐字不变**（|Δ字数| = 0，满足 plans/480b §二 的 ±6 字硬约束），
句法结构只换一个词，其余六轴能不能留在 V1 门内由 `qq_p480b_v1.py` 事后核。

用法：
    python -X utf8 code/qq_p480b_edit.py pilot 20   # 20 篇
    python -X utf8 code/qq_p480b_edit.py build      # 全量 120 篇
输出：
    results/qq_p480b_texts.json、results/qq_p480b_edit_report.json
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

import defect_axes as D  # noqa: E402
from defect_axes import hz  # noqa: E402

SRC = ROOT / "results" / "qq_p161_simoff_texts.json"     # 提供 base(=simback) 与 new(=simoff)
OUT = ROOT / "results" / "qq_p480b_texts.json"
REP = ROOT / "results" / "qq_p480b_edit_report.json"

ANCHOR_C = 1.39
KEEP = {"c_lo": 0.7, "c_hi": 1.4}                        # 乘人锚
SUB = {"好像": "似乎", "如同": "似乎", "仿佛": "似乎", "宛如": "似乎", "像": "如"}
TRIG = re.compile(r"好像|如同|仿佛|宛如|像")


def trig_spans(t: str) -> list[tuple[int, int, str]]:
    """只保留**会被计数**的触发词（后面 18 字内有 ≥2 汉字），与 defect_axes 口径一致。"""
    out = []
    for m in re.finditer(r"(?:好像|如同|仿佛|宛如|像)", t):
        seg = re.split(r"[，。！？；、“”「」（）\n]", t[m.end():m.end() + 18])[0]
        if seg and len(hz(seg)) >= 2:
            out.append((m.start(), m.end(), m.group(0)))
    return out


def keep_k(text: str, k: int) -> tuple[str, int, int]:
    """留下前 k 个计数标记，其余等长替换。返回 (新文本, 实际留下的个数, 替换数)。"""
    sp = trig_spans(text)
    if k >= len(sp):
        return text, len(sp), 0
    # 从后往前替换，避免位移
    cur, n = text, 0
    for i, (a, b, w) in enumerate(sp):
        if i < k:
            continue
        cur = cur[:a] + SUB.get(w, "如") + cur[b:]
        n += 1
    left = len(trig_spans(cur))
    return cur, left, n


def build(limit: int | None = None) -> int:
    tx = json.loads(SRC.read_text(encoding="utf-8"))["texts"]
    keys = sorted(tx)[:limit] if limit else sorted(tx)
    texts, rep = {}, {}
    for key in keys:
        t = tx[key]
        base = (t.get("base") or "").strip()
        if len(hz(base)) < 200:
            continue
        L = len(hz(base))
        k_lo = max(0, round(KEEP["c_lo"] * ANCHOR_C * L / 1000))
        k_hi = k_lo + 1
        lo, klo, n1 = keep_k(base, k_lo)
        hi, khi, n2 = keep_k(base, k_hi)
        texts[key] = {"base": base, "c_lo": lo, "c_hi": hi,
                      "meta": {"k_lo": k_lo, "k_hi": k_hi, "kept_lo": klo, "kept_hi": khi,
                               "n_sub_lo": n1, "n_sub_hi": n2, "len": L}}
        rep[key] = {"C_base": round(D.rates(base)["C"], 3),
                    "C_lo": round(D.rates(lo)["C"], 3), "C_hi": round(D.rates(hi)["C"], 3),
                    "len_base": L, "len_lo": len(hz(lo)), "len_hi": len(hz(hi))}
    OUT.write_text(json.dumps({"meta": {"src": SRC.name, "anchor_C": ANCHOR_C,
                                        "keep": KEEP, "n": len(texts),
                                        "pre_reg": "plans/480b",
                                        "note": "两档=保留 k / k+1 个计数标记，其余等长替换为 似乎/如"},
                               "texts": texts}, ensure_ascii=False, indent=1), encoding="utf-8")
    REP.write_text(json.dumps(rep, ensure_ascii=False, indent=1), encoding="utf-8")
    if rep:
        v = list(rep.values())
        d = [x["C_hi"] - x["C_lo"] for x in v]
        dl = [abs(x["len_hi"] - x["len_lo"]) for x in v]
        print("n=%d  C 中位：base %.2f → c_lo %.2f / c_hi %.2f"
              % (len(v), st.median(x["C_base"] for x in v), st.median(x["C_lo"] for x in v),
                 st.median(x["C_hi"] for x in v)))
        print("  ΔC（c_hi−c_lo）中位 %.3f／千字（预注册目标 0.98，±25%% = [0.74, 1.23]）" % st.median(d))
        print("  篇幅 |Δ| 中位 %d 字、最大 %d 字（V1 门 ≤15）" % (st.median(dl), max(dl)))
        bad = sum(1 for x in v if x["C_lo"] <= 0 and x["C_hi"] <= 0)
        print("  两档都数不出标记的篇：%d（按预注册退回并登记，不补造）" % bad)
        print("  已写 %s 与 %s" % (OUT.name, REP.name))
    return 0


if __name__ == "__main__":
    stage = sys.argv[1] if len(sys.argv) > 1 else "pilot"
    n = int(sys.argv[2]) if len(sys.argv) > 2 else None
    sys.exit(build(n if stage == "pilot" else None))
