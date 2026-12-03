# -*- coding: utf-8 -*-
"""Bc 的构念拆解：被判成「无主小句」的，到底是不是「省主语」？

动机（`plans/92`）：N15（加规则）与 N16（给示范仿写）两种提示词干预都没能压 Bc，
病房甚至反向。抽样看命中串，多数是「草叶上露水早干了」「站台之外是一片黑」这类
**方位/状态小句**，不是「省主语的动作句」。若是这样，Bc 量的是「景物状态句密度」，
提示词当然压不动——因为模型并不觉得自己在省主语。

拆法（用检测器自己的两条触发条件）：
  Bc_verb ：小句首字是动作动词（真·无主动作，「站在槐树底下」）
  Bc_tail ：不是动词开头、以「了/满/完/掉」结尾（状态/变化小句，「露水早干了」）
  Bc_all  ：两者之和 = 现口径

然后对同一批语料重算两个口径，看**装置与真人的差距**是否还在：
若差距只在 Bc_all 上有、Bc_verb 上消失 ⇒ 现口径是构念混杂，不是装置的毛病。

用法：python -X utf8 code/probe_bc_split.py [--json]
"""
from __future__ import annotations

import argparse
import json
import re
import statistics as st
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

from defect_axes import CJK, VERBS_B, detect, hz, no_subject  # noqa: E402

AUTH = {
    "刘慈欣": None,
    "何夕": ROOT / "作品" / "何夕科幻小说合集（TXT）",
    "王晋康": ROOT / "作品" / "_H带外部" / "王晋康",
    "韩松": ROOT / "作品" / "韩松",
}
WIN, MINHZ, CAP = 800, 700, 150


def read_any(p: Path) -> str:
    for enc in ("utf-8", "gbk", "gb18030"):
        try:
            return p.read_text(encoding=enc)
        except Exception:
            continue
    return p.read_text(encoding="utf-8", errors="ignore")


def windows_of_stream(stream: str, cap: int = CAP) -> list[str]:
    out = []
    if len(CJK.findall(stream)) < WIN:
        return out
    for i in range(0, len(stream) - WIN, WIN // 2):
        seg = stream[i:i + WIN]
        if len(CJK.findall(seg)) >= MINHZ:
            out.append(seg)
            if len(out) >= cap:
                break
    return out


def human_windows(name: str) -> list[str]:
    if name == "刘慈欣":
        from split_liucixin import SRC
        return windows_of_stream(read_any(SRC))
    ws: list[str] = []
    for f in sorted(AUTH[name].rglob("*.txt")):
        stream = "".join(p for p in re.split(r"\n+", read_any(f)) if p.strip())
        ws += windows_of_stream(stream, cap=CAP - len(ws))
        if len(ws) >= CAP:
            break
    return ws[:CAP]


def split_bc(text: str) -> dict:
    """把 Bc 命中拆成 动词开头 / 以了结尾 两类（同一命中可同时属于两者）。"""
    r = detect(text)
    verb = tail = both = 0
    for h in r["hit"]["Bc"]:
        v = bool(h) and h[0] in VERBS_B
        t = h.endswith(("了", "满", "完", "掉"))
        verb += v
        tail += (t and not v)
        both += (v and t)
    n = max(r["hanzi"], 1)
    return {"n_all": r["n"]["Bc"], "n_verb": verb + both, "n_tail_only": tail,
            "bc_all": 1000.0 * r["n"]["Bc"] / n,
            "bc_verb": 1000.0 * (verb + both) / n,
            "bc_tail_only": 1000.0 * tail / n,
            "hanzi": r["hanzi"], "samples": r["hit"]["Bc"][:6]}


def group(texts: list[str]) -> dict:
    rows = [split_bc(t) for t in texts if len(CJK.findall(t)) >= 300]
    out = {"n": len(rows)}
    for k in ("bc_all", "bc_verb", "bc_tail_only"):
        v = sorted(r[k] for r in rows)
        out[k] = {"p50": round(v[len(v) // 2], 2), "max": round(v[-1], 2)} if v else {"p50": 0, "max": 0}
    tot = sum(r["n_all"] for r in rows) or 1
    out["share_verb"] = round(100.0 * sum(r["n_verb"] for r in rows) / tot, 1)
    out["share_tail_only"] = round(100.0 * sum(r["n_tail_only"] for r in rows) / tot, 1)
    return out


def samples_of(pattern: str) -> list[str]:
    out = []
    for f in sorted((ROOT / "results").glob(pattern)):
        if f.is_file() and f.suffix == ".md":
            out.append(f.read_text(encoding="utf-8", errors="replace"))
        elif f.is_dir():
            for g in sorted(f.glob("*.md")):
                out.append(g.read_text(encoding="utf-8", errors="replace"))
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()

    groups = {"真人·" + k: human_windows(k) for k in AUTH}
    groups["池 N13"] = samples_of("pool_200/s*n13_*.md")
    groups["池 N14"] = samples_of("pool_200/s*n14_*.md")
    groups["N15(s4s5)"] = samples_of("samples_bc15/s*n15_*.md")
    groups["N16(s4s5)"] = samples_of("samples_bc16/s*n16_*.md")
    groups["R101"] = samples_of("samples_r97/s*n12.md")

    print("Bc 拆解（每千汉字）：all = 现口径；verb = 动词开头（真·无主动作）；tail = 以了结尾的状态句")
    print("%-13s %4s %16s %16s %12s %s"
          % ("组", "n", "Bc_all P50/max", "Bc_verb P50/max", "命中构成", "tail 占命中"))
    res = {}
    for name, ts in groups.items():
        if not ts:
            print("%-13s —— 无文件" % name)
            continue
        s = group(ts)
        res[name] = s
        print("%-13s %4d %-16s %-16s %12s %.0f%%"
              % (name, s["n"],
                 "%.2f/%.2f" % (s["bc_all"]["p50"], s["bc_all"]["max"]),
                 "%.2f/%.2f" % (s["bc_verb"]["p50"], s["bc_verb"]["max"]),
                 "动词 %.0f%%" % s["share_verb"], s["share_tail_only"]))

    print("\n抽样命中（现装置 N14）：")
    for t in samples_of("pool_200/s4n14_0[1-2].md")[:2]:
        s = split_bc(t)
        print("  " + " | ".join(s["samples"]))

    if a.json:
        (ROOT / "results" / "bc_split.json").write_text(
            json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
        print("\n→ results/bc_split.json")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
