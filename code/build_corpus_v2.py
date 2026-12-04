# -*- coding: utf-8 -*-
"""A1/A2/D2 语料重建：给人写语料补 provenance，并抽 42/42 独立样本。

做三件事：
 1) 用 12 篇已知人写稿的首句去 作品/**/*.txt 里定位来源文件与偏移（provenance 复原）；
 2) 从**未用于原 12 篇的位置**抽 42 段人写窗（每段 ≈1500 汉字）；
 3) 从 results/pool_200 抽 42 篇机器稿（排除与原 12 篇完全重复的），
    连同 meta（model/temperature/prompt 版本）一起记入（D3）。

输出：results/corpus_v2.json，字段含 provenance / used_for / seed，可复查。

用法：python -X utf8 code/build_corpus_v2.py [--n 42] [--json]
"""
from __future__ import annotations

import json
import random
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
R = ROOT / "results"
SEED = 20261204
WINDOW = 1500
CJK = re.compile(r"[\u4e00-\u9fff]")


def hz(s: str) -> int:
    return len(CJK.findall(s))


def read_text(p: Path) -> str | None:
    for enc in ("utf-8", "utf-8-sig", "gb18030", "gbk"):
        try:
            return p.read_text(encoding=enc)
        except Exception:
            continue
    return None


def main() -> int:
    ap = __import__("argparse").ArgumentParser()
    ap.add_argument("--n", type=int, default=42)
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    rng = random.Random(SEED)

    known = json.loads((R / "judge_abs_inputs.json").read_text(encoding="utf-8"))["items"]
    hum12 = [x for x in known if x["queue"] == "human"]
    mac12 = [x for x in known if x["queue"] == "machine"]
    print("== A1 语料重建：原样本 %d 人写 / %d 机器" % (len(hum12), len(mac12)))

    files = sorted((ROOT / "作品").rglob("*.txt"))
    print("   扫描作品文件 %d 个" % len(files))
    index = {}
    for p in files:
        t = read_text(p)
        if t and hz(t) > 3000:
            index[p] = t
    print("   可用长文本 %d 个" % len(index))

    # ---- 1) provenance 复原 ----
    used = []       # (file, offset, probe)
    prov = []
    for it in hum12:
        probe = re.sub(r"[^\u4e00-\u9fff]", "", it["text"])[:16]
        hit = None
        for p, t in index.items():
            o = t.find(probe)
            if o >= 0:
                hit = (p, o)
                break
        prov.append({"aid": it["aid"], "probe": probe,
                     "file": hit[0].relative_to(ROOT).as_posix() if hit else None,
                     "offset": hit[1] if hit else None})
        if hit:
            used.append((hit[0], hit[1]))
    found = sum(1 for x in prov if x["file"])
    print("   provenance：%d/%d 篇定位到来源文件" % (found, len(prov)))
    for x in prov:
        if x["file"]:
            print("     %s ← %s @%d" % (x["aid"], Path(x["file"]).name, x["offset"]))

    # ---- 2) 抽 42 段新人写窗（每段 ≈1300 汉字，与机器稿等长） ----
    TARGET = 1300

    def cut_window(t: str, start: int):
        seg = t[start:start + TARGET * 3]
        cnt = 0
        for i, ch in enumerate(seg):
            if "\u4e00" <= ch <= "\u9fff":
                cnt += 1
                if cnt >= TARGET:
                    m = re.search(r"[。！？]", seg[i:])
                    return seg[: i + (m.end() if m else 0)].strip()
        return None
    def far_from_used(p, o):
        return all(not (q == p and abs(o - u) < 6000) for q, u in used)

    cands = []
    for p, t in index.items():
        n = hz(t)
        if n < WINDOW + 500:
            continue
        # 只按字符长度切：作品文本多为单行
        for start in range(0, max(1, len(t) - WINDOW * 2), WINDOW):
            seg = t[start:start + WINDOW * 2]
            if hz(seg) < WINDOW:
                continue
            if far_from_used(p, start):
                cands.append((p, start))
    rng.shuffle(cands)
    picked, seen_files = [], {}
    for p, start in cands:
        if seen_files.get(p, 0) >= 2:      # 每个来源最多 2 段，避免单一作者主导
            continue
        picked.append((p, start))
        seen_files[p] = seen_files.get(p, 0) + 1
        if len(picked) >= a.n:
            break

    human_items = []
    for i, (p, start) in enumerate(picked, 1):
        t = cut_window(index[p], start)
        if not t:
            continue
        human_items.append({"cid": "H%02d" % (len(human_items) + 1), "queue": "human", "text": t,
                            "source_file": p.relative_to(ROOT).as_posix(),
                            "offset": start, "n_cjk": hz(t)})

    # ---- 3) 抽 42 篇机器稿（排除与原样本重复） ----
    mactext = {re.sub(r"\s", "", x["text"])[:120] for x in mac12}
    pool = sorted((R / "pool_200").glob("*.md"))
    mc = []
    for p in pool:
        t = read_text(p)
        if not t or hz(t) < 800:
            continue
        if re.sub(r"\s", "", t)[:120] in mactext:
            continue
        meta_p = p.with_suffix(".md.meta.json")
        meta = json.loads(meta_p.read_text(encoding="utf-8")) if meta_p.exists() else {}
        mc.append((p, t, meta))
    rng.shuffle(mc)
    machine_items = []
    for i, (p, t, meta) in enumerate(mc[:a.n], 1):
        machine_items.append({"cid": "M%02d" % i, "queue": "machine", "text": t.strip(),
                              "source_file": p.relative_to(R).as_posix(),
                              "gen": {k: meta.get(k) for k in ("model", "temperature", "patch", "seed")},
                              "n_cjk": hz(t)})

    print("\n   人写窗 %d 段（来源 %d 个文件，每文件 ≤2 段）"
          % (len(human_items), len({x["source_file"] for x in human_items})))
    print("   机器稿 %d 篇（已排除与原 12 篇重复者；候选 %d）" % (len(machine_items), len(mc)))
    hi = [x["n_cjk"] for x in human_items]
    mi = [x["n_cjk"] for x in machine_items]
    print("   汉字数：人写 均 %.0f（%d–%d）｜机器 均 %.0f（%d–%d）"
          % (sum(hi) / len(hi), min(hi), max(hi), sum(mi) / len(mi), min(mi), max(mi)))

    out = {"seed": SEED, "window": WINDOW, "provenance_12": prov,
           "human": human_items, "machine": machine_items}
    if a.json:
        (R / "corpus_v2.json").write_text(json.dumps(out, ensure_ascii=False, indent=1),
                                          encoding="utf-8", newline="")
        print("\n→ results/corpus_v2.json")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
