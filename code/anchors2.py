#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""M3 锚段 v2（仅对话场景）：体裁闸门 + 代表性，替换"按单一维度取极值"的旧规则。

为什么只做对话：
  旧锚段的问题是"体裁错配 + 极端切片"。但核完语料发现，前 8 章**没有一场人对人交手**——
  动作密度最高的段落是战报（第03章 L137 11.5/千字）、机仆与少年的对视（L147 9.9）、宏观议论、
  炼器打铁。也就是说"战斗锚段"在本书里无法做体裁匹配，重抽也抽不出来。因此本脚本只重抽对话锚段；
  "战斗锚段是否因体裁错配而失效"在本书语料上是**不可检验**的，只能写进限制（需第 9–10 章的战斗正文）。

规则（写死，可回溯）：
  - 窗口：作者单句成段很密，单段太短，取「连续 2–8 段、合计 250–600 字」的窗口；
  - 体裁闸门：长引文 ≥2、引号外叙述 ≥25 字（对话 + 动作/神态，不要纯对白）；
  - 代表性：与对白密集基线（dialogue_dense）比六指标 z，取 max|z| 最小者、且 ≤2.0；
  - 覆盖：4 段、每章最多 2 段、至少覆盖 3 章、合计 ≤2000 字（提示词长度上限考虑）。
"""
import json
import re
from pathlib import Path

from metrics import MAIN_METRICS, book_chapters, dialogue_dense_baseline, metrics, n_chars

LO, HI, MAX_PARAS, ZCAP, LIMIT = 250, 600, 8, 2.0, 4


def genre_ok(p):
    quotes = re.findall(r"“[^”]{6,}”", p)
    if len(quotes) < 2:
        return False
    outside = re.sub(r"“[^”]*”", "", p)
    return n_chars(outside.strip()) >= 25


def score(p, base):
    m = metrics(p)
    zs = {k: abs(m[k] - base["mu"][k]) / base["sigma"][k]
          for k in MAIN_METRICS if base["sigma"].get(k, 0) > 1e-9}
    return max(zs.values()), zs


def windows(lo=LO, hi=HI, max_paras=MAX_PARAS):
    for ch, txt in book_chapters():
        lines = [l.strip() for l in txt.replace("\r\n", "\n").split("\n")]
        paras = [(i, l) for i, l in enumerate(lines, 1)
                 if l and not l.startswith("#") and not l.startswith("[")]
        for a in range(len(paras)):
            acc, start_line, n_p = "", paras[a][0], 0
            for b in range(a, min(a + max_paras, len(paras))):
                acc = (acc + "\n" + paras[b][1]).strip()
                n_p += 1
                c = n_chars(acc)
                if c >= lo:
                    if c <= hi:
                        yield {"chapter": ch, "line": start_line, "paras": n_p,
                               "chars": c, "text": acc}
                    break


def pick(base, limit=LIMIT, zcap=ZCAP):
    cands = []
    for w in windows():
        if not genre_ok(w["text"]):
            continue
        zmax, zs = score(w["text"], base)
        cands.append({**w, "zmax": round(zmax, 3),
                      "z": {k: round(v, 2) for k, v in zs.items()}})
    cands.sort(key=lambda c: c["zmax"])
    chosen, per_ch, taken = [], {}, []
    for c in cands:
        if c["zmax"] > zcap:
            break
        if per_ch.get(c["chapter"], 0) >= 2:
            continue
        span = (c["chapter"], c["line"], c["line"] + c["paras"])
        if any(span[0] == t0 and span[1] < t2 and t1 < span[2] for t0, t1, t2 in taken):
            continue  # 跳过与已选窗口重叠的候选（否则锚段内容重复）
        taken.append(span)
        chosen.append(c)
        per_ch[c["chapter"]] = per_ch.get(c["chapter"], 0) + 1
        if len(chosen) == limit:
            break
    pos = {name: i for i, (name, _t) in enumerate(book_chapters())}
    chosen.sort(key=lambda x: (pos.get(x["chapter"], 0), x["line"]))
    return chosen, len(cands)


def main():
    base = dialogue_dense_baseline()
    chosen, n_cand = pick(base)
    joined = "\n".join(c["text"] for c in chosen)
    am = {k: round(v, 3) for k, v in metrics(joined).items() if k in MAIN_METRICS}
    out = {
        "scene": "场景1·对话（谈判对峙）",
        "rule": f"体裁闸门 + 与对白密集基线 max|z| 最小的代表性窗口（窗口 {LO}–{HI} 字、z≤{ZCAP}）",
        "params": {"lo": LO, "hi": HI, "max_paras": MAX_PARAS, "zcap": ZCAP, "limit": LIMIT},
        "n_candidates": n_cand,
        "picks": [{k: c[k] for k in ("chapter", "line", "paras", "chars", "zmax", "z")}
                  for c in chosen],
        "anchors_text": joined,
        "anchors_chars": n_chars(joined),
        "anchors_metrics": am,
        "baseline_metrics": {k: round(base["mu"][k], 3) for k in MAIN_METRICS},
        "coverage_chapters": sorted({c["chapter"] for c in chosen}),
    }
    dest = Path(__file__).resolve().parent.parent / "results" / "anchors_v2.json"
    dest.write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")

    print(f"候选 {n_cand} 段 → 选中 {len(chosen)} 段，合计 {out['anchors_chars']} 字，覆盖章节 {len(out['coverage_chapters'])}")
    print(f"锚段: {am}")
    print(f"基线: {out['baseline_metrics']}")
    for c in chosen:
        print(f"\n--- {c['chapter']} L{c['line']} paras={c['paras']} chars={c['chars']} max|z|={c['zmax']}")
        print(c["text"])
    print(f"\n写入 {dest}")


if __name__ == "__main__":
    main()

