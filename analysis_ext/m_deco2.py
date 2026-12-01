# -*- coding: utf-8 -*-
"""M-9：逐题方向检验——修饰密度族能不能预测判者这一题选谁。

之前的臂级检验被判者 n 太小、臂级中位数互相抵消；这里改成**逐题**：
每题两张文本（正反双版本已记录甲/乙对应哪个臂），用四个假设各猜一次，看命中率：

  H1 选「的」更少的那张
  H2 选「的」更接近人类中位的那张
  H3 选明喻更少的那张
  H4 选明喻更接近人类中位的那张

数据：evals/blind/<tag>/q*.txt（含【参照】【甲】【乙】）+ ans_*.json + blind_keys/<tag>.json。
零生成、只读；结果写 out/m_deco2.json。
用法：python analysis_ext/m_deco2.py
"""
from __future__ import annotations

import json
import math
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
OUT = HERE / "out"
sys.path.insert(0, str(ROOT / "code"))

from probe_arms import feats   # noqa: E402

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

BAL = ("r14m1", "r14m2", "r15p0", "r16m3", "r17m4", "r18m5")


def C(n, k):
    return math.comb(n, k)


def binom_two_sided(k, n):
    return min(1.0, sum(C(n, i) for i in range(n + 1) if abs(i - n / 2) >= abs(k - n / 2)) / 2 ** n)


def split_q(txt: str) -> tuple[str, str] | None:
    """题文件格式：INSTR_HEAD + '\\n【参照】\\n{ref}\\n\\n【甲】\\n{a}\\n\\n【乙】\\n{b}\\n'。
    注意指令行里也有"【甲】【乙】"字样，必须按带换行的分隔符切。"""
    try:
        parts = txt.split("\n【乙】\n")
        if len(parts) < 2:
            return None
        b = parts[-1]
        a = parts[0].split("\n【甲】\n")[-1]
        a, b = a.strip(), b.strip()
        return (a, b) if a and b else None
    except IndexError:
        return None


def main() -> int:
    deco = json.loads((OUT / "m_deco.json").read_text(encoding="utf-8"))
    hmed = deco["human"]["median"]
    rows, per_tag = [], {}
    for tag in BAL:
        bl = ROOT / "evals" / "blind" / tag
        kp = ROOT / "results" / "blind_keys" / f"{tag}.json"
        if not (bl.is_dir() and kp.exists()):
            continue
        key = json.loads(kp.read_text(encoding="utf-8-sig"))
        texts = {}
        for f in sorted(bl.glob("q*.txt")):
            pair = split_q(f.read_text(encoding="utf-8", errors="replace"))
            if pair:
                texts[f.stem] = pair
        for af in sorted(bl.glob("ans_*.json")):
            ans = json.loads(af.read_text(encoding="utf-8-sig"))
            for q, pick in ans.items():
                if q not in texts or pick not in ("甲", "乙"):
                    continue
                a, b = texts[q]
                fa, fb = feats(a), feats(b)
                cand = {"甲": fa, "乙": fb}
                other = {"甲": "乙", "乙": "甲"}[pick]
                hyp = {}
                hyp["H1_de_less"] = pick if fb["de"] < fa["de"] else other
                hyp["H2_de_near"] = pick if abs(fa["de"] - hmed["de"]) < abs(fb["de"] - hmed["de"]) else other
                hyp["H3_sim_less"] = pick if fb["sim"] < fa["sim"] else other
                hyp["H4_sim_near"] = pick if abs(fa["sim"] - hmed["sim"]) < abs(fb["sim"] - hmed["sim"]) else other
                for h, pred in hyp.items():
                    rows.append({"tag": tag, "q": q, "judge": af.stem, "pick": pick,
                                 "hyp": h, "hit": int(pred == pick),
                                 "de_甲": round(fa["de"], 2), "de_乙": round(fb["de"], 2),
                                 "sim_甲": round(fa["sim"], 2), "sim_乙": round(fb["sim"], 2),
                                 "var_hit": int(pick == key.get(q, {}).get("var_label")),
                                 "variant": key.get(q, {}).get("variant")})
    if not rows:
        print("!! 没有可用判读")
        return 1
    hyps = sorted({r["hyp"] for r in rows})
    print(f"判读单元 {len(rows) // len(hyps)}（{len(rows)} 行 = 单元 × {len(hyps)} 假设）；包 {sorted({r['tag'] for r in rows})}")
    out = {"meta": {"pipeline": "python analysis_ext/m_deco2.py", "packets": BAL,
                    "human_median": hmed}, "pooled": {}, "by_tag": {}, "rows": rows}
    for h in hyps:
        rr = [r for r in rows if r["hyp"] == h]
        k, n = sum(r["hit"] for r in rr), len(rr)
        out["pooled"][h] = {"hit": k, "n": n, "acc": round(k / n, 3), "p": round(binom_two_sided(k, n), 4)}
        print(f"  {h:<12} {k}/{n} = {k/n:.1%}  p={binom_two_sided(k, n):.3f}")
        for tag in sorted({r["tag"] for r in rr}):
            r2 = [r for r in rr if r["tag"] == tag]
            k2, n2 = sum(r["hit"] for r in r2), len(r2)
            out["by_tag"].setdefault(tag, {})[h] = {"hit": k2, "n": n2,
                                                    "acc": round(k2 / n2, 3) if n2 else None,
                                                    "p": round(binom_two_sided(k2, n2), 4) if n2 else None}
    (OUT / "m_deco2.json").write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print("按包（变体命中率 = 判者选变体臂的次数）：")
    out["variant_wins"] = {}
    for tag in sorted({r["tag"] for r in rows}):
        u = [r for r in rows if r["tag"] == tag and r["hyp"] == hyps[0]]
        k, n = sum(r["var_hit"] for r in u), len(u)
        p = binom_two_sided(k, n) if n else None
        out["variant_wins"][tag] = {"variant": u[0]["variant"] if u else None, "hit": k, "n": n,
                                    "rate": round(k / n, 3) if n else None, "p": round(p, 4) if p else None}
        print(f"   {tag:<8} {u[0]['variant'] if u else '?':<3} {k}/{n} = {k/n:.1%}  p={p:.3f}" if n else f"   {tag} 无")
    (OUT / "m_deco2.json").write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
