"""P150：篇幅是不是判官线索的「因」？——判官侧长度截断操纵。

P149 发现观察性相关：机器窗越长，判官越不准（rho=-0.15）。但那是观察性的，
且机器文本长度由生成器控制（可能是实现产物）。本实验**直接操纵长度**：

对同一篇机器文本，做两个版本：full（原样）与 trunc（截到原汉字数的 60%，在句末切），
各自与同一个人类窗配对、双顺序判定。若「变短 ⇒ 判官更准」，则长度是因果线索。

判据（先写死）：Δacc = acc(trunc) − acc(full) ≥ 0.03 且 ≥2 批同号；否则「长度相关是共变而非因果」。
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
import program_r53 as P  # noqa: E402

POOL = ROOT / "results" / "pool_n19"
PAIRS = [("A", "p140_L6c", "p128_C"), ("B", "p140_L6a", "p138_Cn"),
         ("C", "p140_L6b", "p139_Cn"), ("D", "p141_L6d", "p141_Nd"),
         ("E", "p142_L6e", "p142_Ne"), ("F", "p142_L6f", "p142_Nf")]
BATCH = int(sys.argv[1]) if len(sys.argv) > 1 else 1
LIMIT = int(sys.argv[2]) if len(sys.argv) > 2 else 10**9
OUT = ROOT / "results" / ("qq_p150_len_trunc.json" if BATCH == 1
                          else "qq_p150_len_trunc_b%d.json" % BATCH)
NITEM = 10
CUT = 0.6
INSTR = "哪一段更像真人作家写的？只回答 甲 或 乙，不要解释。"
SENT = re.compile(r"[。！？!?…]+")
BAD = ("目录", "访谈", "请谈谈", "创作谈", "后记", "前言", "作品集", "自序", "答问", "问：")


def read(p: Path) -> str:
    for enc in ("utf-8", "utf-8-sig", "gb18030", "utf-16"):
        try:
            return p.read_text(encoding=enc)
        except Exception:  # noqa: BLE001
            continue
    return ""


def cjk(t: str) -> int:
    return sum(1 for ch in t if "\u4e00" <= ch <= "\u9fff")


def is_fiction(t: str) -> bool:
    return not any(b in t[:400] for b in BAD) and len(t) >= 400 and ("“" in t or t.count("他") >= 5)


def truncate(t: str, frac: float) -> str:
    target = int(cjk(t) * frac)
    out, n = [], 0
    for seg in SENT.split(t):
        out.append(seg)
        n += cjk(seg)
        if n >= target:
            break
    s = "。".join(out)
    return s + ("。" if not s.endswith("。") else "")


def human_pool(n: int):
    import qq_arrangement_axes as Q
    d = ROOT / "作品" / "何夕科幻小说合集（TXT）"
    raw = Q.chroma(sorted(d.glob("*.txt")), want=max(240, n * 8))
    return [x for x in raw if is_fiction(x)][:n]


def ask_pair(a: str, b: str) -> str:
    prompt = "【甲】\n%s\n\n【乙】\n%s\n\n%s" % (a.strip(), b.strip(), INSTR)
    raw = P.ask(prompt, cap=16, effort="none")
    t = (raw or "").strip()
    for ch in "甲乙":
        if ch in t[:6]:
            return ch
    return "?"


def main() -> int:
    start = 0 if BATCH == 1 else NITEM
    hums = human_pool(NITEM * 2)[start:start + NITEM]
    if OUT.exists():
        state = json.loads(OUT.read_text(encoding="utf-8"))
    else:
        state = {"records": {}, "meta": {"batch": BATCH, "cut": CUT, "n_item": NITEM}}
    rec = state["records"]
    added = 0
    for name, lt, _nt in PAIRS:
        fs = sorted((POOL / lt).glob("s1c*.md"))[start:start + NITEM]
        for i, p in enumerate(fs):
            full = read(p)
            if not full:
                continue
            short = truncate(full, CUT)
            for variant, mach in (("full", full), ("trunc", short)):
                for order in ("MH", "HM"):
                    k = "%s|%s|%02d|%s" % (name, variant, i + start, order)
                    if k in rec:
                        continue
                    if added >= LIMIT:
                        OUT.write_text(json.dumps(state, ensure_ascii=False, indent=1), encoding="utf-8")
                        print("达到上限，已存 %d 条（总 %d）" % (added, len(rec)))
                        return 0
                    a, b = (mach, hums[i]) if order == "MH" else (hums[i], mach)
                    try:
                        v = ask_pair(a, b)
                    except Exception as e:  # noqa: BLE001
                        print("!! 调用失败：%r" % (e,))
                        OUT.write_text(json.dumps(state, ensure_ascii=False, indent=1), encoding="utf-8")
                        return 0
                    if v == "?":
                        continue
                    human_side = "甲" if order == "HM" else "乙"
                    rec[k] = {"pick": v, "correct": int(v == human_side), "pair": name,
                              "variant": variant, "item": i + start, "order": order,
                              "cjk_full": cjk(full), "cjk_used": cjk(mach)}
                    added += 1
                    if added % 20 == 0:
                        OUT.write_text(json.dumps(state, ensure_ascii=False, indent=1), encoding="utf-8")
                        print("  已落 %d 条" % added)
    OUT.write_text(json.dumps(state, ensure_ascii=False, indent=1), encoding="utf-8")
    print("本次新增 %d 条，总计 %d" % (added, len(rec)))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
