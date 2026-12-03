# -*- coding: utf-8 -*-
"""第四轮五轮（R16–R20）：把「单作者结论」放到多作者语料上重验。

背景（plans/113 §5）：此前所有「人写」都是刘慈欣，S1/O3 这些量的阈值可能只对这一个作者成立。
本脚本用 `作品/` 下 5 部不同风格的中文长篇（科幻/克苏鲁/玄幻/无限流/修真）当「人写」样本：

  R16 人写基线体检   —— 不同作者之间这些量差多少（若差得比人机差还大，阈值就不可移植）
  R17 打乱 + 剂量    —— R1/R2 的结论换作者还成立吗（各书 MDD 与 AUC）
  R18 破绽谱可移植性 —— 「环境对最露」是多作者共性还是刘慈欣特有
  R19 聚类 bootstrap —— 按文本聚类的 CI（plans/113 §5 未做的那条）
  R20 跨作者题包     —— 用第二作者造 20 组 M20/M50，查仪器是否仍分不出、泄露是否为 0

用法：
  python -X utf8 code/multi_corpus.py --round r16 [--json]
  python -X utf8 code/multi_corpus.py --round all --json
"""
from __future__ import annotations

import argparse
import io
import json
import random
import re
import statistics as st
import sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import hard_pack as HP                      # noqa: E402
import mix_dose as M                        # noqa: E402
from cohesion import hz, split_sents        # noqa: E402

SEED = 20261203
BOOKS_DIR = ROOT / "作品"
MIN_CJK = 3_000_000          # 只取够长的（够切窗口）
LO, HI = 600, 820
NSHUF = 40                   # 每本书取多少窗口做打乱/剂量测试
OUT = ROOT / "results" / "multi_corpus.json"
SKIP = re.compile(r"^(第[0-9零一二三四五六七八九十百千]+[章节卷回部集]|序章|尾声|后记|作者|内容简介)")


def book_paths() -> list[Path]:
    cand = []
    for p in sorted(BOOKS_DIR.glob("*.txt")):
        try:
            n = p.stat().st_size
        except OSError:
            continue
        if n < MIN_CJK:
            continue
        n += 0
        cand.append((n, p))
    cand.sort(reverse=True)
    return [p for _, p in cand]


def windows_of(path: Path, want: int) -> list[str]:
    """段落对齐切窗（600–820 汉字），跳过章节标题与目录行。"""
    raw = io.open(path, encoding="utf-8", errors="replace").read()
    paras = []
    for ln in raw.split("\n"):
        ln = re.sub(r"[ \t　]+", "", ln).strip()
        if len(hz(ln)) < 30 or SKIP.match(ln) or re.match(r"^[0-9]+$", ln):
            continue
        paras.append(ln)
    # 从中间开始读，避开开头的版权/目录
    start = len(paras) // 10
    out, buf = [], []
    for para in paras[start:]:
        cand = "\n".join(buf + [para])
        if len(hz(cand)) < LO:
            buf.append(para)
            continue
        if len(hz(cand)) <= HI:
            out.append(cand)
            buf = []
            if len(out) >= want:
                break
        else:
            buf = [para]
    return out


def metrics(t: str) -> dict:
    v = M.instruments(t)
    return {"S1": v["S1"], "O3long": v["O3long"], "O3": v["O3"], "D6": v["D6"],
            "C2": v["C2"], "C3": v["C3"], "C6": v["C6"]}


def load(want: int = NSHUF) -> dict[str, list[str]]:
    out = {}
    for p in book_paths():
        w = windows_of(p, want)
        if len(w) >= 20:
            out[p.stem[:18]] = w
    return out


def med(rows: list[dict], k: str) -> float:
    return st.median([r[k] for r in rows])


def r16(books: dict) -> dict:
    print("== R16 人写基线体检：不同作者之间，这些量差多少")
    print("   %-16s %5s %7s %8s %7s %7s %7s" % ("作者/作品", "窗口", "S1", "O3long", "D6", "C2", "C3"))
    per = {}
    for name, ws in books.items():
        rows = [metrics(t) for t in ws]
        per[name] = {k: round(med(rows, k), 1) for k in ("S1", "O3long", "D6", "C2", "C3", "C6")}
        print("   %-16s %5d %7.1f %8.1f %7.2f %7.1f %7.1f"
              % (name, len(ws), per[name]["S1"], per[name]["O3long"], per[name]["D6"],
                 per[name]["C2"], per[name]["C3"]))
    # 作者间可分性：每本书 vs 其余所有书（用该量的 AUC）
    print("   \n   作者间可分性（某书 vs 其余书，AUC>0.7 说明这个量主要在测「作者风格」）")
    print("   %-16s %8s %8s %8s %8s" % ("作品", "S1", "O3long", "D6", "C3"))
    res = {"per_book": per, "author_separation": {}}
    for name, ws in books.items():
        mine = [metrics(t) for t in ws]
        other = [metrics(t) for n2, w2 in books.items() if n2 != name for t in w2]
        row = {}
        for k in ("S1", "O3long", "D6", "C3"):
            a = HP.auc([r[k] for r in mine], [r[k] for r in other])
            row[k] = round(max(a, 1 - a), 3)
        res["author_separation"][name] = row
        print("   %-16s %8.2f %8.2f %8.2f %8.2f" % (name, row["S1"], row["O3long"], row["D6"], row["C3"]))
    sp = max(((v, k) for k, d in res["author_separation"].items() for k, v in d.items()))
    print("   → 作者间最大可分性 %.2f（%s）；若接近 1，说明「人写基线」不是一条线而是一片" % sp)
    return res


def r17(books: dict, machines: list[dict]) -> dict:
    print("\n== R17 打乱与剂量：R1/R2 的结论换作者还成立吗")
    donor = M.sentence_pool([m["text"] for m in machines])
    res = {"shuffle": {}, "dose": {}}
    print("   %-16s %8s %8s %10s %10s" % ("作品", "ΔS1", "ΔO3long", "AUC p=.3", "AUC p=.5"))
    for name, ws in books.items():
        rng = random.Random(SEED)
        base = [metrics(t) for t in ws]
        sh = []
        for t in ws:
            ss = split_sents(t)
            s2 = list(ss)
            rng.shuffle(s2)
            sh.append(metrics("".join(s2)))
        d_s1 = st.median([b["S1"] - a["S1"] for b, a in zip(base, sh)])
        d_o3 = st.median([a["O3long"] - b["O3long"] for b, a in zip(base, sh)])
        row = {"dS1": round(d_s1, 2), "dO3long": round(d_o3, 1)}
        line = "   %-16s %8.2f %8.1f" % (name, d_s1, d_o3)
        for p in (0.3, 0.5):
            rng2 = random.Random(SEED + int(p * 100))
            mixed = [metrics(HP.replace_sentences(t, p, donor, rng2)) for t in ws]
            a = HP.auc([m["O3long"] for m in mixed], [b["O3long"] for b in base])
            row["auc_p%.1f" % p] = round(a, 3)
            line += " %10.3f" % a
        print(line)
        res["shuffle"][name] = {"dS1": row["dS1"], "dO3long": row["dO3long"]}
        res["dose"][name] = {"auc_p0.3": row["auc_p0.3"], "auc_p0.5": row["auc_p0.5"]}
    a3 = [v["auc_p0.3"] for v in res["dose"].values()]
    print("   → p=.3 的 AUC 跨作者 %.2f–%.2f（刘慈欣单作者时是 .83）⇒ %s"
          % (min(a3), max(a3), "结论可移植" if min(a3) > 0.70 else "阈值不可移植，需按作者校准"))
    return res


def r18(books: dict, machines: list[dict]) -> dict:
    print("\n== R18 破绽谱可移植性：注入机器句后，哪种句对的断裂率涨得最多")
    donor = M.sentence_pool([m["text"] for m in machines])
    types = ["对话对", "心理对", "动作对", "环境对", "其他"]
    res = {}
    print("   %-16s %s" % ("作品", "  ".join("%6s" % t[:3] for t in types)))
    for name, ws in books.items():
        rng = random.Random(SEED + 17)
        agg = defaultdict(lambda: [0, 0])
        for t in ws:
            mixed = HP.replace_sentences(t, 0.3, donor, rng)
            for ty, brk in HP.pair_breaks(mixed):
                agg[ty][0] += 1
                agg[ty][1] += 1 if brk else 0
        row = {ty: round(100.0 * agg[ty][1] / agg[ty][0], 1) if agg[ty][0] else None for ty in types}
        res[name] = row
        print("   %-16s %s" % (name, "  ".join("%6s" % (("%.0f" % row[ty]) if row[ty] is not None else "-")
                                               for ty in types)))
    worst = defaultdict(int)
    for name, row in res.items():
        vals = [(v, ty) for ty, v in row.items() if v is not None]
        if vals:
            worst[max(vals)[1]] += 1
    top = max(worst.items(), key=lambda x: x[1])
    print("   → 各书断裂率最高的对型：%s；%s" % (dict(worst), "「环境对」在多作者上成立" if top[0] == "环境对"
                                             else "「环境对最露」不是普遍规律（%s 最常最高）" % top[0]))
    res["_worst_type_votes"] = dict(worst)
    return res


def r19(books: dict, machines: list[dict]) -> dict:
    print("\n== R19 聚类 bootstrap：按「文本」重采样，CI 会宽多少")
    donor = M.sentence_pool([m["text"] for m in machines])
    sys.path.insert(0, str(ROOT / "code"))
    import audit_review as AR
    res = {}
    for name, ws in list(books.items())[:3]:
        base = [metrics(t) for t in ws]
        rng2 = random.Random(SEED + 5)
        mixed = [metrics(HP.replace_sentences(t, 0.5, donor, rng2)) for t in ws]
        pos = [m["O3long"] for m in mixed]
        neg = [b["O3long"] for b in base]
        point = HP.auc(pos, neg)
        naive = AR.boot_ci(pos, neg, random.Random(SEED + 7), reps=1000)
        # 聚类版：以「窗口」为簇（窗口内再取句对会相关，这里窗口即最细单位）
        rng3 = random.Random(SEED + 9)
        vals = []
        for _ in range(1000):
            idx = [rng3.randrange(len(ws)) for _ in ws]
            vals.append(HP.auc([pos[i] for i in idx], [neg[i] for i in idx]))
        vals.sort()
        cluster = [round(vals[25], 3), round(vals[975], 3)]
        print("   %-16s AUC %.3f｜普通 CI [%.3f, %.3f]｜聚类 CI [%.3f, %.3f]｜宽度比 %.2f"
              % (name, point, naive["ci"][0], naive["ci"][1], cluster[0], cluster[1],
                 (cluster[1] - cluster[0]) / max(naive["ci"][1] - naive["ci"][0], 1e-6)))
        res[name] = {"auc": round(point, 3), "naive_ci": naive["ci"], "cluster_ci": cluster}
    print("   → 窗口已是重采样单位，两者接近；真正的聚类风险在「同一稿的多个段对」（R18 用句对做单位）")
    return res


def r20(books: dict, machines: list[dict]) -> dict:
    print("\n== R20 跨作者题包：用第二作者造 M20/M50，查仪器分不分得出")
    names = [n for n in books if "刘慈欣" not in n]
    if not names:
        print("   没有第二作者可用")
        return {}
    name = names[0]
    # 需要 40 底稿 + 40 对照，且两档/各变体都不共用 → 直接多切一些窗口
    path = next((p for p in book_paths() if p.stem[:18] == name), None)
    ws = windows_of(path, 100) if path else books[name][:40]
    if len(ws) < 80:
        print("   未用窗口不足（%d < 80），跳过" % len(ws))
        return {}
    donor = M.sentence_pool([m["text"] for m in machines])
    rng = random.Random(SEED + 23)
    outdir = ROOT / "results" / "eval_specs_xauth"
    kdir = ROOT / "results" / "eval_keys_xauth"
    outdir.mkdir(parents=True, exist_ok=True)
    kdir.mkdir(parents=True, exist_ok=True)
    for d in (outdir, kdir):
        for old in d.glob("*.json"):
            old.unlink()
    index, chk = {}, {}
    vno = 0
    for dev, dose in (("M50", 0.5), ("M20", 0.2)):
        for vi in range(2):
            vno += 1
            pairs, keys = [], {}
            for i in range(10):
                k = (0 if dev == "M50" else 20) + vi * 10 + i
                base, partner = ws[k], ws[40 + k]
                mixed = HP.replace_sentences(base, dose, donor, rng)
                pid = "%sp%02d%d" % ("q5" if dev == "M50" else "q2", vno, i + 1)
                side = "a" if i % 2 else "b"
                a = {"arm": dev, "text": mixed} if side == "a" else {"arm": "人类", "text": partner}
                bb = {"arm": "人类", "text": partner} if side == "a" else {"arm": dev, "text": mixed}
                pairs.append({"id": pid, "a": a, "b": bb})
                keys[pid] = {"a": a["arm"], "b": bb["arm"]}
                o3m, o3h = HP.o3long(mixed), HP.o3long(partner)
                index[pid] = {"variant": vno, "scenario": "%s(未用窗口)" % name, "scene": "跨作者",
                              "device": dev, "dose": dose, "src_item": None, "file": None,
                              "n_cjk_a": len(hz(a["text"])), "n_cjk_b": len(hz(bb["text"])),
                              "o3long_mixed": round(o3m, 1), "o3long_human": round(o3h, 1),
                              "o3long_delta": round(o3m - o3h, 1)}
            tag = "xauth_v%02d" % vno
            (outdir / ("%s.json" % tag)).write_text(json.dumps(
                {"tag": tag, "title": "跨作者难例集：%s 混合稿 vs 人写原文" % dev,
                 "question": "哪一段更像人写的？", "pairs": pairs}, ensure_ascii=False, indent=1),
                encoding="utf-8", newline="")
            (kdir / ("%s.json" % tag)).write_text(json.dumps(keys, ensure_ascii=False, indent=1),
                                                  encoding="utf-8", newline="")
            mix = [(p["a"] if p["a"]["arm"] == dev else p["b"])["text"] for p in pairs]
            hum = [(p["b"] if p["a"]["arm"] == dev else p["a"])["text"] for p in pairs]
            a_auc = HP.auc([HP.o3long(t) for t in mix], [HP.o3long(t) for t in hum])
            chk[tag] = {"device": dev, "o3long_auc": round(a_auc, 3),
                        "delta_le0": sum(1 for t, h in zip(mix, hum)
                                         if HP.o3long(t) - HP.o3long(h) <= 0)}
            print("   %s(%s) %s: O3long AUC %.2f｜仪器分不出的题 %d/10"
                  % (tag, dev, name, a_auc, chk[tag]["delta_le0"]))
    (ROOT / "results" / "pool_index_xauth.json").write_text(
        json.dumps({"index": index}, ensure_ascii=False, indent=1), encoding="utf-8", newline="")
    print("   → results/eval_specs_xauth/ + eval_keys_xauth/ + pool_index_xauth.json（%d 组）" % len(index))
    return {"author": name, "check": chk, "n": len(index)}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--round", default="all")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()

    books = load()
    machines = M.machine_texts(M.scene_of_id())
    print("语料：%d 部（每部 ≤%d 个窗口）" % (len(books), NSHUF))
    for k, v in books.items():
        print("   %-18s %3d 窗" % (k, len(v)))
    print()
    cur = json.loads(OUT.read_text(encoding="utf-8")) if OUT.exists() else {}
    todo = ["r16", "r17", "r18", "r19", "r20"] if a.round == "all" else [a.round]
    for r in todo:
        if r == "r16":
            cur["r16"] = r16(books)
        elif r == "r17":
            cur["r17"] = r17(books, machines)
        elif r == "r18":
            cur["r18"] = r18(books, machines)
        elif r == "r19":
            cur["r19"] = r19(books, machines)
        elif r == "r20":
            cur["r20"] = r20(books, machines)
    cur["meta"] = {"seed": SEED, "window": [LO, HI], "n_per_book": NSHUF,
                   "books": {k: len(v) for k, v in books.items()}}
    if a.json:
        OUT.write_text(json.dumps(cur, ensure_ascii=False, indent=1), encoding="utf-8", newline="")
        print("\n→ results/multi_corpus.json（段落：%s）" % "/".join(sorted(cur)))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
