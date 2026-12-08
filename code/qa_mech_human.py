# -*- coding: utf-8 -*-
"""`plans/640`：**人类侧对照 + 反向压力测试**（0 calls）。

H1：对 `a_human_pub`（已出版作家正文 n=300）施加 `plans/639` 的全组合拳（条件版：只在越界时动手）。
H2：反向压力——对 `a_s2_f4` 已通过严格判据的稿子施加**盲做版**（无条件合并 3 处 + 拆 3 处 + 插「那」），数掉出。
只报读数，不打印任何正文。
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
from qa_mech_all import trim_long                          # noqa: E402
from qa_mech_dedup import dedup                            # noqa: E402
from qa_mech_full import combo, strict                     # noqa: E402
from qa_mech_o3c import LO, HI, jac, lower_o3c, o3c, pairs_of, raise_o3c  # noqa: E402


def blind(src: str, merges: int = 3, splits: int = 3):
    """**盲做版**：不管在不在带内，无条件合并 Jaccard 最低的 m 个句对、再拆 s 处，外加插「那」。"""
    t, ins, _ = dedup(src)
    for _ in range(merges):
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
    t, _ = lower_o3c(t, budget=splits)
    t, cut = trim_long(t)
    keep = len(CO.bigrams(src) & CO.bigrams(t)) / max(len(CO.bigrams(src)), 1)
    nsent = len([s for s in CO.split_sents(t) if s.strip()])
    ok = (nsent >= 5) and keep >= 0.85 and (G.CJK(src) - G.CJK(t) <= 0.15 * max(G.CJK(src), 1))
    return (t if ok else src), ins, cut, keep


def gate_profile(rows, key):
    n = len(rows)
    ln = sum(1 for r in rows if 600 <= r[key]["len"] <= 900)
    c3 = sum(1 for r in rows if r[key]["c3"] == 0)
    ob = sum(1 for r in rows if LO <= r[key]["o3c"] <= HI)
    st = sum(1 for r in rows if r[key]["strict"])
    return n, ln, c3, ob, st


def run(tag: str, glob: str) -> dict:
    d = ROOT / "results" / "pool_n19" / tag
    rows = []
    for f in sorted(d.glob(glob)):
        src = f.read_text(encoding="utf-8-sig").strip()
        out, ins, cut, pun, keep = combo(src)
        rows.append({"name": f.stem,
                     "before": {"len": G.CJK(src), "o3c": o3c(src), "c3": CD.cue_c3(src)[0], "strict": strict(src)},
                     "after": {"len": G.CJK(out), "o3c": o3c(out), "c3": CD.cue_c3(out)[0], "strict": strict(out)},
                     "ins": ins, "cut": cut, "pun": pun, "keep": round(keep, 4)})
    n, ln0, c30, ob0, st0 = gate_profile(rows, "before")
    _, ln1, c31, ob1, st1 = gate_profile(rows, "after")
    out_ = sum(1 for r in rows if r["before"]["strict"] and not r["after"]["strict"])
    inn = sum(1 for r in rows if r["after"]["strict"] and not r["before"]["strict"])
    keeps = sorted(r["keep"] for r in rows)
    med = keeps[len(keeps) // 2]
    print("%-18s n=%3d ｜严格 %.1f%% → **%.1f%%** ｜长度门 %.1f→%.1f ｜C3=0 %.1f→%.1f ｜O3c带内 %.1f→%.1f ｜出 %d 进 %d ｜keep 中位 %.3f"
          % (tag, n, 100 * st0 / n, 100 * st1 / n, 100 * ln0 / n, 100 * ln1 / n,
             100 * c30 / n, 100 * c31 / n, 100 * ob0 / n, 100 * ob1 / n, out_, inn, med))
    return {"tag": tag, "n": n, "strict0": st0, "strict1": st1, "len0": ln0, "len1": ln1,
            "c3_0": c30, "c3_1": c31, "o3c0": ob0, "o3c1": ob1, "out": out_, "in": inn,
            "keep_median": med, "rows": rows}


def reverse() -> dict:
    d = ROOT / "results" / "pool_n19" / "a_s2_f4"
    passed = []
    for f in sorted(d.glob("s*c*.md"), key=lambda p: int(p.stem[3:])):
        src = f.read_text(encoding="utf-8-sig").strip()
        if strict(src):
            passed.append((f, src))
    drops = []
    keeps = []
    for f, src in passed:
        out, ins, cut, keep = blind(src)
        keeps.append(keep)
        if not strict(out):
            drops.append({"name": f.stem, "o3c0": round(o3c(src), 1), "o3c1": round(o3c(out), 1),
                          "c3_1": CD.cue_c3(out)[0], "keep": round(keep, 3)})
    keeps.sort()
    print("反向压力（盲做版，只打在已过稿上）n=%d ｜掉出 %d（%.1f%%）｜O3c 平均挪 %+.1f ｜keep 中位 %.3f"
          % (len(passed), len(drops), 100 * len(drops) / max(len(passed), 1),
             sum(d["o3c1"] - d["o3c0"] for d in drops) / max(len(drops), 1),
             keeps[len(keeps) // 2] if keeps else 0))
    for x in drops[:8]:
        print("   ", x)
    return {"n_passed": len(passed), "dropped": len(drops), "drops": drops,
            "keep_median": keeps[len(keeps) // 2] if keeps else None}


def main() -> int:
    res = {"human": run("a_human_pub", "s1c*.md"),
           "guard": run("a_human_pub_guard", "s1c*.md"),
           "reverse": reverse()}
    p = ROOT / "results" / "qa_mech_human.json"
    p.write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
    print("\n→ %s" % p.relative_to(ROOT))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
