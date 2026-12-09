# -*- coding: utf-8 -*-
"""C1 器械：**文本层等长插删**（把 C 往上抬，其余六轴按住）——纯本地、无 LLM 调用。

## 为什么需要这一臂

P167（`plans/480b`）只做了「**删**」：从 `simback`（C 中位 7.94）往下降到 c_lo/c_hi（≈1/2 每千字）。
于是「禁比喻」那条主效应的 C 变化量级（ΔC ≈ 1.27/千字）只在**下降方向**上被测过。
C1 补的是**上升方向**：从 `simoff`（C ≈ 0，105/120 篇一个标记都没有）出发，把触发词**插回去**。

## 等长怎么做（这是本器械的关键）

`simoff` 是**删**掉触发词得到的，逐字长度已经变了。直接插回去会让两臂篇幅不等 ⇒ 篇幅成为混淆项
（P162 的存在就是为了把篇幅这件事测出来，不能再把它引回来）。所以：

- **处理臂**：在 k 个位置把触发词插回去（C +k），并在**同一句**里删掉 k 个虚词（的/了/着），字数回到 −k；
- **对照臂**：在**同样的 k 个位置**删掉 k 个虚词，不插触发词，字数也是 −k。

⇒ 两臂**逐字等长**（都 = 原长 − k），差别只剩「有没有那几个触发词」。
对照臂也做等量删除，是为了让「删虚词」这个操作在两臂里对称——否则篇幅一致但句法变化不对称。

若某篇找不到足够的虚词可删，该篇降 k 或跳过，**不硬凑**（记录在报告里）。

用法：
    python -X utf8 code/qq_c1_insert.py pilot 12    # 12 篇看 V1 门
    python -X utf8 code/qq_c1_insert.py build       # 全量 120 篇
输出：
    results/qq_c1_texts.json、results/qq_c1_edit_report.json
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

SRC = ROOT / "results" / "qq_p161_simoff_texts.json"
OUT = ROOT / "results" / "qq_c1_texts.json"
REP = ROOT / "results" / "qq_c1_edit_report.json"

ANCHOR_C = 1.39          # 人锚（与 P167 同一常数）
TARGET = 0.7             # 插回 k 个标记后 C 落在 0.7×人锚 ≈ 0.97/千字（与 c_lo 同档）
TRIG = re.compile(r"(?:好像|如同|仿佛|宛如|像)")
FILLER = "的了着"
SENT_END = "，。！？；、“”「」（）\n"


def sent_span(t: str, pos: int) -> tuple[int, int]:
    a = max((t.rfind(ch, 0, pos) for ch in SENT_END), default=-1) + 1
    b = min([i for i in (t.find(ch, pos) for ch in SENT_END) if i >= 0] or [len(t)])
    return a, b


def rebuild_with_triggers(simoff: str, base: str, k: int) -> tuple[str, int]:
    """把前 k 处被删掉的触发词插回去（按 base 与 simoff 的对齐位置），返回 (新文本, 实际插入数)。"""
    # 对齐：simoff = base 删掉若干触发词。用 difflib 拿删除位置。
    import difflib
    sm = difflib.SequenceMatcher(a=simoff, b=base, autojunk=False)
    ins = []                                   # 在 simoff 坐标系里要插回的位置与词
    for tag, i1, i2, j1, j2 in sm.get_opcodes():
        if tag == "equal":
            continue
        if tag == "insert":                    # base 有、simoff 没有 ⇒ 被删的词
            w = base[j1:j2]
            if TRIG.fullmatch(w):
                ins.append((i1, w))
    if not ins:
        return simoff, 0
    keep = ins[:k]
    cur, n = simoff, 0
    for pos, w in sorted(keep, reverse=True):
        cur = cur[:pos] + w + cur[pos:]
        n += 1
    return cur, n


def cut_fillers(text: str, k: int, avoid: tuple[int, int] | None = None) -> tuple[str, int]:
    """删掉 k 个虚词（优先句中最靠后的），返回 (新文本, 实际删除数)。"""
    cand = [m.start() for m in re.finditer("[%s]" % FILLER, text)]
    if avoid:
        cand = [c for c in cand if c < avoid[0] or c > avoid[1]]
    if len(cand) < k:
        k = len(cand)
    cur, n = text, 0
    for pos in sorted(cand[-k:], reverse=True) if k else []:
        cur = cur[:pos] + cur[pos + 1:]
        n += 1
    return cur, n


def build_one(base: str, simoff: str) -> dict | None:
    """两臂从**同一个 simoff** 出发：先做同一批虚词删除，再只在处理臂插回触发词。

    这样两臂的差异被压到最小：同样的 k 个位置、同样的 k 次删除，唯一不同是那 k 个触发词在不在。
    """
    import difflib

    L = len(hz(simoff))
    if L < 200:
        return None
    # 1) 可插回的触发词位置（base 有、simoff 无）
    sm = difflib.SequenceMatcher(a=simoff, b=base, autojunk=False)
    slots = [(i1, base[j1:j2]) for tag, i1, i2, j1, j2 in sm.get_opcodes()
             if tag == "insert" and TRIG.fullmatch(base[j1:j2])]
    # 2) 可删的虚词位置（两臂共用同一批）；删除个数 = 插回触发词的**总字符数**，两臂才逐字等长
    fills = [m.start() for m in re.finditer("[%s]" % FILLER, simoff)]
    k = min(max(1, round(TARGET * ANCHOR_C * L / 1000)), len(slots))
    if k <= 0:
        return None
    picks = slots[:k]
    need = sum(len(w) for _p, w in picks)       # 要删掉的虚词个数
    if len(fills) < need:
        while picks and len(fills) < sum(len(w) for _p, w in picks):
            picks.pop()
        need = sum(len(w) for _p, w in picks)
    if not picks or len(fills) < need:
        return None
    k = len(picks)
    del_pos = sorted(fills[-need:])
    # 3) 两臂都先删这批虚词（从后往前删，避免位移）
    def drop(t: str) -> str:
        for pos in sorted(del_pos, reverse=True):
            t = t[:pos] + t[pos + 1:]
        return t
    ctrl = drop(simoff)
    treat = drop(simoff)
    # 4) 处理臂再把触发词插回（位置按删掉的虚词个数前移）
    shifted = [(p - sum(1 for d in del_pos if d < p), w) for p, w in picks]
    for p, w in sorted(shifted, reverse=True):
        treat = treat[:p] + w + treat[p:]
    return {"base": base, "treat": treat, "ctrl": ctrl,
            "meta": {"k": k, "n_cut": k,
                     "len_treat": len(hz(treat)), "len_ctrl": len(hz(ctrl)),
                     "len_simoff": L}}


def main() -> int:
    mode = sys.argv[1] if len(sys.argv) > 1 else "build"
    limit = int(sys.argv[2]) if len(sys.argv) > 2 else None
    tx = json.loads(SRC.read_text(encoding="utf-8"))["texts"]
    keys = sorted(tx)[:limit] if limit else sorted(tx)
    texts, rep, skipped = {}, {}, []
    for key in keys:
        e = tx[key]
        r = build_one((e.get("base") or "").strip(), (e.get("new") or "").strip())
        if r is None:
            skipped.append(key)
            continue
        texts[key] = r
        ax_t = D.rates(r["treat"])
        ax_c = D.rates(r["ctrl"])
        rep[key] = {"pair": e.get("pair"), "item": e.get("item"), "k": r["meta"]["k"],
                    "len_treat": r["meta"]["len_treat"], "len_ctrl": r["meta"]["len_ctrl"],
                    "C_treat": round(ax_t["C"], 2), "C_ctrl": round(ax_c["C"], 2),
                    "dC": round(ax_t["C"] - ax_c["C"], 2),
                    "ax_treat": ax_t, "ax_ctrl": ax_c}
    OUT.write_text(json.dumps({"texts": texts}, ensure_ascii=False, indent=1), encoding="utf-8")
    dC = [v["dC"] for v in rep.values()]
    dlen = [v["len_treat"] - v["len_ctrl"] for v in rep.values()]
    summary = {"n_texts": len(texts), "n_skipped": len(skipped),
               "skipped": skipped[:20],
               "dC_median": round(st.median(dC), 3) if dC else None,
               "dC_min": min(dC) if dC else None, "dC_max": max(dC) if dC else None,
               "dlen_max_abs": max((abs(x) for x in dlen), default=0),
               "note": "两臂逐字等长；C 差由插回的触发词个数给出（其余改动对称）"}
    REP.write_text(json.dumps({"summary": summary, "texts": rep}, ensure_ascii=False, indent=1),
                   encoding="utf-8")
    print("C1 器械：%d 篇（跳过 %d 篇虚词不够/对不齐）" % (len(texts), len(skipped)))
    if dC:
        print("  ΔC 中位 %+.3f（%+.3f ~ %+.3f）｜两臂字数差最大 %d 字"
              % (summary["dC_median"], summary["dC_min"], summary["dC_max"], summary["dlen_max_abs"]))
    print("  已写 %s / %s" % (OUT.name, REP.name))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
