# -*- coding: utf-8 -*-
"""N18：修掉提示词里那条自伤约束（T20 之前的一步实验，不是新装置）。

## 发现（本文件的前提，可复核）

`results/prompts_pool/s*n*.txt` 里同时写着两条**互相打脸**的规则：

  正面：「相邻的两句之间，要有一个实词能接住上一句，不要每一句都换一批新词。」
  禁令：「一、相邻的两个分句、相邻的两句，不许共用同一个实词。」
       「上一句末尾那个词，绝不许出现在下一句的任何位置——不是『不许出现在开头』，是任何位置。」

后者被写在「新增三条（人评指出的毛病，必须守）」下面，措辞是绝对禁止，模型当然听后者。
后果可以直接量到：wave1 机器稿**相邻句零实词重叠率 92.5%**（`plans/104`/`plans/106`），
人锚只有 636/千句的水平——**我们为了治「顶针（C3）」把「衔接」一起禁掉了**。

## 本实验只改这一处（单因素）

把禁令收窄成「不许**紧贴下一句开头**」（这才是评者骂的顶针），并显式要求句中复现/同义承接；
再补一条「每两三句至少一句用承接词开头」（S1）。其余提示词**一字不动**，以便把差异归因到这一处。

  python -X utf8 code/gen_pool_n18.py --n 6 --scenes 1,2          # 生成 12 份 → results/pool_n18
  python -X utf8 code/gen_pool_n18.py --score                     # 打分对照（不花钱）
  python -X utf8 code/gen_pool_n18.py --diff                      # 只看提示词改了什么
"""
from __future__ import annotations

import argparse
import json
import statistics as st
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

PROMPTS = ROOT / "results" / "prompts_pool"
OUT = ROOT / "results" / "pool_n18"
CJK = lambda t: sum(1 for ch in t if "\u4e00" <= ch <= "\u9fff")  # noqa: E731

# 要改的三处（原文必须精确命中，否则报错退出——不给「大概改了一下」留口子）
OLD = {
    "pos": "相邻的两句之间，要有一个实词能接住上一句，不要每一句都换一批新词。",
    "ban": "一、相邻的两个分句、相邻的两句，不许共用同一个实词。",
    "abs": "上一句末尾那个词，绝不许出现在下一句的任何位置——不是「不许出现在开头」，是任何位置。",
}
NEW = {
    "pos": "相邻的两句之间，至少要有一个实词（名词/动词/形容词）在下一句里复现，或者用同义说法接住；"
           "不许每一句都换一批新词。",
    "ban": "一、顶针才是毛病：上一句末尾的那个词，不许出现在下一句开头的三个字里（只限开头三字，"
           "句中复现是**要求**，不是毛病）。",
    "abs": "上一句末尾那个词不许挪到下一句开头，但要让它（或它的同义说法）在下一句的其余位置出现，"
           "好让两句接得上。",
}
EXTRA = ("\n【衔接】每两三句里至少有一句用承接词开头（于是、所以、但是、然后、后来、因此、不过），"
         "不要整段都是名词或代词起头。\n")


def patched(base: str) -> str:
    t = (PROMPTS / base).read_text(encoding="utf-8")
    for k in ("pos", "ban", "abs"):
        if OLD[k] not in t:
            raise SystemExit("!! 提示词里没找到要改的那句（%s）：%s\n   提示词可能已被改过，先核对。" % (k, OLD[k][:30]))
        t = t.replace(OLD[k], NEW[k])
    if "【衔接】" not in t:
        t = t.rstrip() + "\n" + EXTRA
    return t


def show_diff() -> None:
    for base in ("s1n13.txt",):
        t0 = (PROMPTS / base).read_text(encoding="utf-8")
        t1 = patched(base)
        print("== %s：%d → %d 字" % (base, len(t0), len(t1)))
        for k in ("pos", "ban", "abs"):
            print("  [-]" + OLD[k][:60])
            print("  [+]" + NEW[k][:60])
        print("  [+]" + EXTRA.strip()[:60])


def gen(scenes: list[int], n: int, workers: int) -> int:
    from concurrent.futures import ThreadPoolExecutor, as_completed
    from gen_r102 import MODEL, TEMP, call

    OUT.mkdir(parents=True, exist_ok=True)
    jobs = []
    for sc in scenes:
        base = "s%dn13.txt" % sc
        p = patched(base)
        for k in range(1, n + 1):
            name = "s%dc%02d.md" % (sc, k)      # c = cohesion-patched
            jobs.append((name, p, 900000 + sc * 100 + k))
    jobs = [(nm, p, sd) for nm, p, sd in jobs if not (OUT / nm).exists()]
    print("待生成 %d 份（已存在的跳过），并发 %d" % (len(jobs), workers))
    t0, done = time.time(), 0
    with ThreadPoolExecutor(max_workers=workers) as ex:
        futs = {ex.submit(call, p, sd): (nm, sd) for nm, p, sd in jobs}
        for f in as_completed(futs):
            nm, sd = futs[f]
            try:
                txt, secs = f.result()
            except Exception as e:                       # noqa: BLE001
                print("[ERR] %-10s %s: %s" % (nm, type(e).__name__, e), flush=True)
                continue
            (OUT / nm).write_text(txt + "\n", encoding="utf-8")
            (OUT / (nm + ".meta.json")).write_text(json.dumps({
                "file": nm, "patch": "cohesion（顶针禁令收窄到句首三字 + 显式要求复现 + 要求承接词）",
                "seed": sd, "model": MODEL, "temperature": TEMP, "n_cjk": CJK(txt),
                "seconds": round(secs, 1),
                "generated_at": time.strftime("%Y-%m-%dT%H:%M:%S+0800"),
            }, ensure_ascii=False, indent=1), encoding="utf-8")
            done += 1
            print("[%2d/%2d] %-10s %4d 汉字 %5.1fs" % (done, len(jobs), nm, CJK(txt), secs), flush=True)
    print("完成 %d 份（%.1f 分钟）→ results/pool_n18" % (done, (time.time() - t0) / 60.0))
    return 0


def score(scenes: list[int]) -> int:
    import cohesion as K
    import cue_detect as C
    import defect_axes as D
    from make_controls import shuffle_sentences

    def row(t: str) -> dict:
        r = dict(K.rates(t))
        cu = C.score(t) or {}
        for code in ("C2", "C3", "C6"):
            v = cu.get(code) or {}
            r[code] = float(v.get("rate", 0) or 0)
        ax = D.rates(t)
        for k, v in ax.items():
            r["ax_" + k] = v
        return r

    groups = {}
    for nm in ("n18", "n13"):
        if nm == "n18":
            files = sorted(OUT.glob("s*c*.md"))
        else:
            files = [f for sc in scenes for f in sorted((ROOT / "results" / "pool_200").glob("s%dn13_*.md" % sc))]
        groups[nm] = [row(f.read_text(encoding="utf-8-sig")) for f in files if not f.name.endswith(".meta.json")]
    if not groups["n18"]:
        raise SystemExit("!! results/pool_n18 里没有稿件，先跑生成")

    keys = [("S1", "S1 承接词 ↑像人"), ("O3", "O3 零重叠 ↓"), ("O1", "O1 悬空指代 ↓"),
            ("C2", "C2 短句罗列 ↓"), ("C3", "C3 顶针 ↓"), ("C6", "C6 形容词裸用 ↓")]
    print("场景 %s；N18 %d 份 vs N13 同场景 %d 份（中位）"
          % (scenes, len(groups["n18"]), len(groups["n13"])))
    print("  %-18s %9s %9s %9s" % ("指标", "N18", "N13", "变化"))
    out = {}
    for k, label in keys:
        a = st.median([r[k] for r in groups["n18"]])
        b = st.median([r[k] for r in groups["n13"]])
        out[k] = {"n18": round(a, 1), "n13": round(b, 1), "delta": round(a - b, 1)}
        print("  %-18s %9.1f %9.1f %+9.1f" % (label, a, b, a - b))
    print("  --- 六轴（缺陷，越大越差）")
    for ax in D.AXES:
        a = st.median([r.get("ax_" + ax, 0) for r in groups["n18"]])
        b = st.median([r.get("ax_" + ax, 0) for r in groups["n13"]])
        print("  %-18s %9.2f %9.2f %+9.2f" % (ax, a, b, a - b))
        out["ax_" + ax] = {"n18": round(a, 2), "n13": round(b, 2), "delta": round(a - b, 2)}
    hz18 = st.median([r["n_hz"] for r in groups["n18"]])
    hz13 = st.median([r["n_hz"] for r in groups["n13"]])
    print("  长度中位：N18 %d 汉字 ／ N13 %d 汉字" % (hz18, hz13))
    (ROOT / "results" / "n18_scores.json").write_text(
        json.dumps({"scenes": scenes, "n_n18": len(groups["n18"]), "n_n13": len(groups["n13"]),
                    "median": out}, ensure_ascii=False, indent=1), encoding="utf-8")
    print("→ results/n18_scores.json")
    return 0


REWRITE_TMPL = """=== 原文 ===
{TEXT}
=== 原文结束 ===

上面这段是原文。现在照着下面三条，把它改写一遍。

只做一件事：让**相邻的句子**之间接得上。每两处相邻句，至少用一种手法：
1. 复现：把上一句里的一个实词（名词/动词/形容词）放回下一句，或换成同义说法；
2. 指代：用「他/她/它/这/那」接住上一句里的人或物；
3. 承接：用「于是/所以/但是/然后/后来/因此/不过」起头，接上上一句的结果或转折。

不许改的：情节、人物、场景、对话的内容与顺序、事件数量。
不许加的：新的比喻、新的描写、新的细节。字数与原稿相差不超过 10%。

直接输出改写后的正文。不要复述原文，不要解释，不要标题。"""


def rewrite(n: int) -> int:
    """事后改写：只加「让句子接上」这一条指令，看 O3/S1 能不能被推动。"""
    import cohesion as K
    import cue_detect as C
    from gen_r102 import call

    srcs = sorted((ROOT / "results" / "pool_200").glob("s1n13_*.md"))[:n]
    dst = ROOT / "results" / "pool_n18" / "rw"
    dst.mkdir(parents=True, exist_ok=True)
    rows = []
    for f in srcs:
        out = dst / f.name
        t0 = f.read_text(encoding="utf-8-sig")
        if not out.exists():
            txt, _ = call(REWRITE_TMPL.replace("{TEXT}", t0), 700000 + int(f.stem[-2:]))
            out.write_text(txt + "\n", encoding="utf-8")
            print("  改写 %-12s %d → %d 汉字" % (f.name, CJK(t0), CJK(txt)), flush=True)
        t1 = out.read_text(encoding="utf-8-sig")
        a, b = K.rates(t0), K.rates(t1)
        ca, cb = C.score(t0) or {}, C.score(t1) or {}
        rows.append({"file": f.name, "before": a, "after": b,
                     "C2_before": (ca.get("C2") or {}).get("rate", 0),
                     "C2_after": (cb.get("C2") or {}).get("rate", 0),
                     "C6_before": (ca.get("C6") or {}).get("rate", 0),
                     "C6_after": (cb.get("C6") or {}).get("rate", 0)})
    print("\n事后改写配对（n=%d，原文 s1n13 → 改写稿）：" % len(rows))
    print("  %-10s %8s %8s %9s %9s" % ("指标", "改写前", "改写后", "Δ中位", "变好/变差"))
    summ = {}
    for k in ("S1", "O3", "O1", "C2", "C6"):
        key = k if k in rows[0]["before"] else k + "_before"
        if k in rows[0]["before"]:
            b = [r["before"][k] for r in rows]
            a = [r["after"][k] for r in rows]
        else:
            b = [r[k + "_before"] for r in rows]
            a = [r[k + "_after"] for r in rows]
        better = sum(1 for x, y in zip(b, a) if (y > x if k == "S1" else y < x))
        print("  %-10s %8.1f %8.1f %+9.1f %d/%d %s"
              % (k, st.median(b), st.median(a), st.median(a) - st.median(b), better, len(rows),
                 "（S1 越大越好）" if k == "S1" else ""))
        summ[k] = {"before": round(st.median(b), 1), "after": round(st.median(a), 1),
                   "delta": round(st.median(a) - st.median(b), 1),
                   "better": better, "n": len(rows)}
    (ROOT / "results" / "n18_rewrite.json").write_text(
        json.dumps({"n": len(rows), "median": summ}, ensure_ascii=False, indent=1), encoding="utf-8")
    print("→ results/n18_rewrite.json")
    return 0


def score_pair(files_a, files_b, label_a: str, label_b: str, out_json: str) -> dict:
    """通用两组对照：中位逐指标比较（A vs B）。给后续方案复用。"""
    import cohesion as K
    import cue_detect as C
    import defect_axes as D

    def row(t: str) -> dict:
        r = dict(K.rates(t))
        cu = C.score(t) or {}
        for code in ("C2", "C3", "C6"):
            r[code] = float((cu.get(code) or {}).get("rate", 0) or 0)
        for k, v in D.rates(t).items():
            r["ax_" + k] = v
        return r

    A = [row(f.read_text(encoding="utf-8-sig")) for f in files_a]
    B = [row(f.read_text(encoding="utf-8-sig")) for f in files_b]
    if not A or not B:
        raise SystemExit("!! 两组里有一组是空的：%s %d / %s %d" % (label_a, len(A), label_b, len(B)))
    keys = [("S1", "S1 承接词 ↑像人"), ("O3", "O3 零重叠 ↓"), ("O1", "O1 悬空指代 ↓"),
            ("C2", "C2 短句罗列 ↓"), ("C3", "C3 顶针 ↓"), ("C6", "C6 形容词裸用 ↓")]
    print("%s %d 份 vs %s %d 份（中位）" % (label_a, len(A), label_b, len(B)))
    print("  %-18s %9s %9s %9s" % ("指标", label_a, label_b, "变化"))
    out = {}
    for k, label in keys:
        a = st.median([r[k] for r in A])
        b = st.median([r[k] for r in B])
        out[k] = {label_a: round(a, 1), label_b: round(b, 1), "delta": round(a - b, 1)}
        print("  %-18s %9.1f %9.1f %+9.1f" % (label, a, b, a - b))
    print("  --- 六轴（缺陷，越大越差）")
    for ax in D.AXES:
        a = st.median([r.get("ax_" + ax, 0) for r in A])
        b = st.median([r.get("ax_" + ax, 0) for r in B])
        out["ax_" + ax] = {label_a: round(a, 2), label_b: round(b, 2), "delta": round(a - b, 2)}
        print("  %-18s %9.2f %9.2f %+9.2f" % (ax, a, b, a - b))
    print("  长度中位：%s %d ／ %s %d 汉字"
          % (label_a, st.median([r["n_hz"] for r in A]), label_b, st.median([r["n_hz"] for r in B])))
    (ROOT / out_json).write_text(json.dumps(
        {"a": label_a, "b": label_b, "n_a": len(A), "n_b": len(B), "median": out},
        ensure_ascii=False, indent=1), encoding="utf-8")
    print("→ " + out_json)
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--n", type=int, default=6, help="每场景份数")
    ap.add_argument("--scenes", default="1,2")
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--score", action="store_true")
    ap.add_argument("--diff", action="store_true")
    ap.add_argument("--rewrite", type=int, default=0, help="事后改写 n 份（测「轴能不能被推动」）")
    a = ap.parse_args()
    scenes = [int(x) for x in a.scenes.split(",") if x.strip()]
    if a.diff:
        show_diff()
        return 0
    if a.score:
        return score(scenes)
    if a.rewrite:
        return rewrite(a.rewrite)
    return gen(scenes, a.n, a.workers)


if __name__ == "__main__":
    raise SystemExit(main())
