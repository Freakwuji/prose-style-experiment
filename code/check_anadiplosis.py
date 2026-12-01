# -*- coding: utf-8 -*-
"""R3：顶针检测器修正后的验收 + 四源重测。

两件事：
 1. **验收**：`evals/cases/anadiplosis.json` 的 20 条已知答案，窄（span=2）与宽（span=4）
    都必须全过。修之前 16/20（窄）——4 条漏在「末字是了/的/看」。
 2. **重测**：作者（参考/留出）、何夕、网文、我的 288 份，各报四个数：
    `旧口径窄`（扣 STOP）/ `新口径窄` / `新口径宽` / `跨句宽`。
    只报「新口径」而不报旧口径，等于悄悄改历史数字——四个数一起给。

退出码 = 用例失败数（0 = 全过）。结果写 `results/r3_anadiplosis.json`。

用法：python code/check_anadiplosis.py
"""
from __future__ import annotations

import json
import statistics as st
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "code"))

from metrics import n_chars, sentences                    # noqa: E402
from repetition_probe import (anadiplosis, anadiplosis_stopfiltered,  # noqa: E402
                              clauses)
from narrative_dims import narr_dims                       # noqa: E402
from run_batch import author_windows                        # noqa: E402
from split_liucixin import SRC, split_works                 # noqa: E402
from calibrate_stratum import load_hexie                    # noqa: E402

RES = ROOT / "results"

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass


def cross_sentence(t: str, span: int = 4) -> int:
    """跨句顶针：上一**句**末字复现在下一**句**开头 span 字内（an-20 那条）。"""
    ss = [s for s in sentences(t) if s.strip()]
    hits = 0
    for a, b in zip(ss, ss[1:]):
        a = a.rstrip("。！？…，、；：\"”）』」 ")
        if not a:
            continue
        last = a[-1]
        if "\u4e00" <= last <= "\u9fff" and last in [c for c in b[:span] if "\u4e00" <= c <= "\u9fff"]:
            hits += 1
    return hits


def per1k(n: int, chars: int) -> float:
    return round(1000.0 * n / chars, 2) if chars else 0.0


def verify_cases() -> int:
    cases = json.loads((ROOT / "evals/cases/anadiplosis.json").read_text(encoding="utf-8"))
    items = cases["cases"] if isinstance(cases, dict) else cases
    print("=" * 92)
    print("R3 验收：顶针 20 条已知答案（窄 span=2 / 宽 span=4）")
    print("=" * 92)
    bad = 0
    for c in items:
        t = c["text"]
        n2 = anadiplosis(t, span=2)
        n4 = anadiplosis(t, span=4)
        old = anadiplosis_stopfiltered(t, span=2)
        ok = (n2 == c["expected_narrow"]) and (n4 == c["expected_wide"])
        if not ok:
            bad += 1
        flag = "OK  " if ok else "FAIL"
        extra = "" if old == n2 else f"  (旧口径 {old})"
        print(f"{flag}{c['id']:<7}{n2}/{c['expected_narrow']}  宽 {n4}/{c['expected_wide']}"
              f"  {c['group']}{extra}")
    print(f"\n通过 {len(items) - bad}/{len(items)}，失败 {bad}")
    return bad


def measure(name: str, texts: list[str]) -> dict:
    texts = [t for t in texts if n_chars(t) >= 200]
    if not texts:
        return {"n": 0}
    rows = {"old_narrow": [], "new_narrow": [], "new_wide": [], "cross_wide": []}
    for t in texts:
        c = n_chars(t) or 1
        rows["old_narrow"].append(per1k(anadiplosis_stopfiltered(t, 2), c))
        rows["new_narrow"].append(per1k(anadiplosis(t, 2), c))
        rows["new_wide"].append(per1k(anadiplosis(t, 4), c))
        rows["cross_wide"].append(per1k(cross_sentence(t, 4), c))
    out = {"n": len(texts)}
    for k, v in rows.items():
        out[k] = {"median": round(st.median(v), 2),
                  "mean": round(st.mean(v), 2),
                  "zero_share": round(100 * sum(1 for x in v if x == 0) / len(v), 1)}
    return out


def main() -> int:
    bad = verify_cases()

    print("\n" + "=" * 92)
    print("R3 四源重测（每千字，窗口 700–1300）")
    print("=" * 92)
    pools = json.loads((RES / "corpus_pools.json").read_text(encoding="utf-8"))
    _, works, _ = split_works(SRC.read_text(encoding="utf-8-sig", errors="replace"))
    by = {w["num"]: w for w in works}
    ref = author_windows(pools["pools"]["reference"]["nums"], by)
    held = author_windows(pools.get("hold_out_nums", []), by)
    hx = load_hexie()
    web = []
    for p in sorted((ROOT / "data/corpora/webnovels").glob("*.txt")):
        t = p.read_text(encoding="utf-8", errors="replace")
        paras = [x.strip() for x in t.splitlines() if x.strip()]
        step = max(1, len(paras) // 135)
        buf = ""
        for x in paras[::step]:
            buf = (buf + "\n" + x) if buf else x
            if len(buf) >= 700:
                if len(buf) <= 1300:
                    web.append(buf)
                buf = ""
    mine = []
    for d in sorted(RES.glob("samples_reg*")):
        for p in sorted(d.glob("*.md")):
            if not p.name.startswith("_"):
                mine.append(p.read_text(encoding="utf-8", errors="replace"))

    srcs = {"作者-参考": ref, "作者-留出": held, "作者-Q0": [w for w in ref if narr_dims(w)["dialogue_line_share"] < 5],
            "何夕": hx, "网文": web, "我的288": mine}

    print(f"\n{'来源':<10}{'n':>5}{'旧窄':>9}{'新窄':>9}{'新宽':>9}{'跨句宽':>9}{'新窄=0 占比':>12}")
    table = {}
    for k, ws in srcs.items():
        r = measure(k, ws)
        table[k] = r
        if not r.get("n"):
            continue
        print(f"{k:<10}{r['n']:>5}{r['old_narrow']['median']:>9.2f}"
              f"{r['new_narrow']['median']:>9.2f}{r['new_wide']['median']:>9.2f}"
              f"{r['cross_wide']['median']:>9.2f}{r['new_narrow']['zero_share']:>12.1f}")

    print("\n判定要点：")
    a = table.get("作者-参考", {})
    m = table.get("我的288", {})
    if a and m:
        print(f"  · 作者新窄中位 {a['new_narrow']['median']:.2f} vs 我的 {m['new_narrow']['median']:.2f}"
              f"（旧口径 {a['old_narrow']['median']:.2f} vs {m['old_narrow']['median']:.2f}）")
        print(f"  · 「人类全 0」这个说法的现状：作者窗口里新窄=0 的占 {a['new_narrow']['zero_share']:.1f}%"
              f"（不是 100%）")

    (RES / "r3_anadiplosis.json").write_text(json.dumps(
        {"cases_failed": bad, "sources": table}, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"\n写入 {RES / 'r3_anadiplosis.json'}")
    return bad


if __name__ == "__main__":
    sys.exit(main())
