# -*- coding: utf-8 -*-
"""`plans/638`：**只改标点能不能把 `O3c` 打进带**（0 calls）。

`O3c = 1000 × 相邻句实字 Jaccard 的平均`（`cohesion.char_overlap`）⇒ 合并/拆分句子会改变被平均的句对。
G1 升：`O3c<39.13` 时反复合并 Jaccard 最低的句对（句号→逗号），≤6 次。
G2 降：`O3c>78.26` 时反复把 Jaccard 最高句对里较长的那句在内部逗号处拆开，≤6 次。
G3：只在"其它门已过、只差 `O3c`"的稿子上做。汉字数必须不变、句数 ≥5、`keep` = 1.000。
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import cohesion as CO        # noqa: E402
import cue_detect as CD      # noqa: E402
import gen_pool_n19 as G     # noqa: E402

LO, HI = 39.13, 78.26
SENT_END = "。！？"
COMMA = "，；：、"


def o3c(t: str) -> float:
    """**与闸门同口径**：`band_twoside.feat` 在句数 ≥20 时只取前 20 句（这里的"前 20 句"= `split_sents` 的前 20 项）。"""
    ss = CO.split_sents(t)
    return CO.char_overlap("".join(ss[:20]) if len(ss) >= 20 else t)["O3c"]


def c3(t: str) -> int:
    return CD.cue_c3(t)[0]


def keep(src: str, out: str) -> float:
    a, b = CO.bigrams(src), CO.bigrams(out)
    return len(a & b) / max(len(a), 1)


def pairs_of(t: str):
    """返回 (前句, 后句, 分隔符在原文中的位置)。"""
    segs, pos = [], 0
    buf = ""
    for i, ch in enumerate(t):
        if ch in SENT_END:
            segs.append((buf, i))
            buf = ""
        elif ch == "\n":
            buf = ""
        else:
            buf += ch
    return segs


def jac(a: str, b: str) -> float:
    x, y = set(CO.content(a)), set(CO.content(b))
    if not x or not y:
        return 0.0
    return len(x & y) / len(x | y)


def raise_o3c(t: str, budget: int = 6) -> tuple[str, int]:
    n = 0
    while o3c(t) < LO and n < budget:
        segs = pairs_of(t)
        if len(segs) < 4:
            break
        best, bi = 2.0, -1
        for i in range(len(segs) - 1):
            j = jac(segs[i][0], segs[i + 1][0])
            if j < best:
                best, bi = j, i
        if bi < 0:
            break
        p = segs[bi][1]
        t = t[:p] + "，" + t[p + 1:]
        n += 1
    return t, n


def lower_o3c(t: str, budget: int = 6) -> tuple[str, int]:
    n = 0
    while o3c(t) > HI and n < budget:
        segs = pairs_of(t)
        if len(segs) < 3:
            break
        best, bi = -1.0, -1
        for i in range(len(segs) - 1):
            j = jac(segs[i][0], segs[i + 1][0])
            if j > best:
                best, bi = j, i
        if bi < 0:
            break
        # 在较长的句子里找一个内部逗号切开
        cand = max((bi, bi + 1), key=lambda k: len(segs[k][0]))
        s, start = t, 0
        idxs = [i for i, ch in enumerate(t) if ch in COMMA]
        target = None
        for i in idxs:
            # 该逗号把哪两个句子分开？粗略：只看位于目标句范围内
            pass
        # 简化：直接在目标句内部第一个逗号处切成句号
        seg_text = segs[cand][0]
        if len(seg_text) < 20:
            break
        # 定位该句在原文中的起点
        offset = t.find(seg_text)
        if offset < 0:
            break
        inner = [offset + i for i, ch in enumerate(seg_text) if ch in COMMA]
        if not inner:
            break
        mid = inner[len(inner) // 2]
        t = t[:mid] + "。" + t[mid + 1:]
        n += 1
    return t, n


def run(tag: str) -> dict:
    d = ROOT / "results" / "pool_n19" / tag
    only_o3c, fixed, o3_after = [], 0, []
    for f in sorted(d.glob("s*c*.md"), key=lambda p: int(p.stem[3:])):
        src = f.read_text(encoding="utf-8-sig").strip()
        n0 = G.CJK(src)
        v0 = o3c(src)
        if not (600 <= n0 <= 900) or c3(src) != 0 or (LO <= v0 <= HI):
            continue
        only_o3c.append(f.stem)
        out, used = (raise_o3c(src) if v0 < LO else lower_o3c(src))
        n1, v1 = G.CJK(out), o3c(out)
        nsent = len([s for s in CO.split_sents(out) if s.strip()])
        ok = (n1 == n0) and nsent >= 5 and keep(src, out) == 1.0 and (LO <= v1 <= HI) and c3(out) == 0
        if ok:
            fixed += 1
            o3_after.append(v1)
    tot = len(only_o3c)
    med = sorted(o3_after)[len(o3_after) // 2] if o3_after else 0.0
    print("%-18s 只差 O3c %2d 篇 ｜进带 %2d（%3.0f%%）｜进带后 O3c 中位 %5.1f ｜示例 %s"
          % (tag, tot, fixed, 100 * fixed / max(tot, 1), med, ",".join(only_o3c[:6])))
    return {"tag": tag, "only_o3c": tot, "fixed": fixed, "o3c_after_median": med, "names": only_o3c}


def main() -> int:
    tags = sys.argv[1:] or ["a_s2_f4", "a_qwf_w3b_s2", "a_s1_w6"]
    res = [run(t) for t in tags]
    out = ROOT / "results" / "qa_mech_o3c.json"
    out.write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
    print("\n→ %s" % out.relative_to(ROOT))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
