# -*- coding: utf-8 -*-
"""建池·第三步：把 200 份生成稿裁到等长，配真人锚段，切成 20 个变体（每变体 10 组）。

设计（用户 2026-12-03：200+ 份；机制 A 预编译多版本）：
- **机器侧**：`results/pool_200/*.md`（5 场景 × 2 装置 × 20 份），按 `make_h7_spec.clip`
  同口径裁到 ≈680 汉字；
- **真人侧**：四位作者语料里抽 ≤40 段等长锚段（不重复用在同一变体内）；
- **变体**：20 个，每个 10 组，200 个池条目**各出现一次**（无重复、无遗漏）；
- 组 id = `vNNpKK`，tag 统一为 `pool`，臂名只写进答案键（页面不暴露）。

用法：python -X utf8 code/build_pool_specs.py
输出：results/eval_specs/pool_v01..v20.json、results/eval_keys/pool_v01..v20.json、
      results/pool_index.json（池条目 → 变体/组/场景/装置/锚段 对照）
"""
from __future__ import annotations

import json
import random
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import re                          # noqa: E402
import gate_axes as G              # noqa: E402
import h_band as HB                # noqa: E402
from make_h7_spec import clip      # noqa: E402

POOL = ROOT / "results" / "pool_200"
SPECS = ROOT / "results" / "eval_specs"
KEYS = ROOT / "results" / "eval_keys"
TARGET = 680
N_VARIANTS = 20
PER_VARIANT = 10
N_ANCHORS = 40
SCENE_CHARS = {"1": "研究所机房", "2": "夜班水厂", "3": "暴雨中继站", "4": "病房夜谈", "5": "末班车厢"}
SENT_END = re.compile(r"[。！？…」』]")


def trim(t: str, target: int) -> str:
    """裁到「不超过 target 汉字、且落在句末」——用于把同组两段拉到同一长度。"""
    cnt, cut = 0, None
    for i, ch in enumerate(t):
        if G.CJK.match(ch):
            cnt += 1
        if cnt >= target:
            cut = i + 1
            break
    if cut is None:
        return t
    s = t[:cut]
    ends = list(SENT_END.finditer(s))
    if ends:
        cand = s[:ends[-1].end()]
        if len(G.CJK.findall(cand)) >= 600:
            return cand
    return s


def human_anchors(n: int = N_ANCHORS) -> list[str]:
    """从四位作者语料抽等长锚段（按作品抽样，避免同一部作品占满）。"""
    out = []
    for nm, cands in HB.PEERS.items():
        for mode, d in cands:
            works = HB.load_files(d) if mode == "files" else HB.load_sections(d)
            for stem, t in works:
                c = clip(t, TARGET)
                if len(G.CJK.findall(c)) >= 600:
                    out.append(c)
                if len(out) >= n * 6:
                    break
            break
    # 去重（Jaccard 0.5 以上视作同一段）
    keep = []
    for t in out:
        a = set(G.CJK.findall(t))
        if all(len(a & set(G.CJK.findall(k))) / max(1, len(a | set(G.CJK.findall(k)))) < 0.5
               for k in keep):
            keep.append(t)
        if len(keep) >= n:
            break
    return keep


def main() -> int:
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("--wave", type=int, default=1, help="1=首版（顺序切块）；2=分层版（每变体五场景×两装置）")
    ap.add_argument("--strata", action="store_true", help="按 场景×装置 分层切变体")
    ap.add_argument("--id-prefix", default="", help="组 id 前缀（默认 v；分层版建议 w）")
    ap.add_argument("--waves-note", default="", help="写进 index 的说明")
    ap.add_argument("--pool", default="results/pool_200", help="机器稿目录")
    ap.add_argument("--with-h7", default="", help="把 h7 的 4 组固定题嵌进每个变体（给 spec 路径）")
    a = ap.parse_args()

    global POOL
    POOL = ROOT / a.pool

    suffix = "" if a.wave == 1 else "_v%d" % a.wave
    specs = SPECS if a.wave == 1 else ROOT / "results" / ("eval_specs" + suffix)
    keys = KEYS if a.wave == 1 else ROOT / "results" / ("eval_keys" + suffix)
    index_path = ROOT / "results" / ("pool_index%s.json" % suffix)
    pref = a.id_prefix or ("v" if a.wave == 1 else "w")
    pid_fmt = pref + "%02dp%02d"
    tag_fmt = "pool_v%02d" if a.wave == 1 else "pool%d_v%%02d" % a.wave

    files = sorted(POOL.glob("s*n1[34]_*.md"))
    if len(files) < N_VARIANTS * PER_VARIANT:
        raise SystemExit("!! 池里只有 %d 份，需要 %d 份；先跑 gen_pool.py"
                         % (len(files), N_VARIANTS * PER_VARIANT))
    items = []
    for f in files:
        name = f.stem                      # s1n13_01
        sc, dev, _k = name.split("_")[0][1], name.split("_")[0][2:], name.split("_")[1]
        txt = clip(f.read_text(encoding="utf-8", errors="replace"), TARGET)
        n = len(G.CJK.findall(txt))
        if n < 600:
            print("  跳过过短：%s（%d 汉字）" % (name, n))
            continue
        items.append({"file": "results/pool_200/" + f.name, "scenario": sc,
                      "device": dev.upper(), "n_cjk": n, "text": txt})
    if len(items) < N_VARIANTS * PER_VARIANT:
        raise SystemExit("!! 裁后可用只有 %d 份" % len(items))
    items = items[:N_VARIANTS * PER_VARIANT]

    slots = []                       # 每个变体的 10 个槽位：(场景, 装置)
    if a.strata:
        from collections import defaultdict
        by = defaultdict(list)
        for it in items:
            by[(it["scenario"], it["device"])].append(it)
        for k in range(PER_VARIANT):
            sc = str(k % 5 + 1)
            dev = "N13" if (k // 5 + int(sc)) % 2 == 0 else "N14"
            slots.append((sc, dev))
        lack = [s for s in slots if len(by[s]) < N_VARIANTS]
        if lack:
            raise SystemExit("!! 分层槽位不足：%s" % lack[:3])

    anchors = human_anchors()
    print("池 %d 份；真人锚段 %d 段（等长 %d 汉字档）" % (len(items), len(anchors), TARGET))
    if len(anchors) < PER_VARIANT:
        raise SystemExit("!! 锚段不足")

    specs.mkdir(parents=True, exist_ok=True)
    keys.mkdir(parents=True, exist_ok=True)
    index = {}
    for v in range(1, N_VARIANTS + 1):
        pairs, key = [], {}
        for j in range(PER_VARIANT):
            it = (by[slots[j]][v - 1] if a.strata
                  else items[(v - 1) * PER_VARIANT + j])
            pid = pid_fmt % (v, j + 1)
            # 等长：以较短者为目标反复对齐（句末回退会让一边多丢一点，迭代收住）
            anchor = anchors[(v * PER_VARIANT + j) % len(anchors)]
            ma, hu = it["text"], anchor
            for _ in range(5):
                na, nb = len(G.CJK.findall(ma)), len(G.CJK.findall(hu))
                if max(na, nb) == 0 or abs(na - nb) / max(na, nb) <= 0.02:
                    break
                t = min(na, nb)
                ma, hu = trim(ma, t), trim(hu, t)
            na, nb = len(G.CJK.findall(ma)), len(G.CJK.findall(hu))
            if abs(na - nb) / max(na, nb) > 0.15:      # 换一个锚段再试一次
                anchor = anchors[(v * PER_VARIANT + j + 7) % len(anchors)]
                ma, hu = it["text"], anchor
                for _ in range(5):
                    na, nb = len(G.CJK.findall(ma)), len(G.CJK.findall(hu))
                    if abs(na - nb) / max(na, nb) <= 0.02:
                        break
                    t = min(na, nb)
                    ma, hu = trim(ma, t), trim(hu, t)
                na, nb = len(G.CJK.findall(ma)), len(G.CJK.findall(hu))
            pairs.append({"id": pid,
                          "a": {"arm": it["device"], "text": ma},
                          "b": {"arm": "人类", "text": hu}})
            key[pid] = {"a": it["device"], "b": "人类"}
            index[pid] = {"variant": v, "scenario": it["scenario"],
                          "scene": SCENE_CHARS.get(it["scenario"], "?"),
                          "device": it["device"], "file": it["file"],
                          "n_cjk_a": len(G.CJK.findall(ma)),
                          "n_cjk_b": len(G.CJK.findall(hu))}
        # 可选：把 h7 的 4 组固定题嵌进每个变体（一次访问 = 10 池组 + 4 h7 组）
        if a.with_h7:
            hs = json.loads((ROOT / a.with_h7).read_text(encoding="utf-8"))
            hk = json.loads((ROOT / "results" / "eval_keys" / "h7.json").read_text(encoding="utf-8"))
            extra = []
            for i, hp in enumerate(hs["pairs"], 1):
                hid = "h%02dp%d" % (v, i)
                extra.append({"id": hid,
                              "a": {"arm": hk[hp["id"]]["a"], "text": hp["a"]["text"]},
                              "b": {"arm": hk[hp["id"]]["b"], "text": hp["b"]["text"]}})
                key[hid] = {"a": hk[hp["id"]]["a"], "b": hk[hp["id"]]["b"]}
                index[hid] = {"variant": v, "instrument": "h7", "h7_pair": hp["id"],
                              "scene": "h7对照", "device": hk[hp["id"]]["a"],
                              "b_arm": hk[hp["id"]]["b"],
                              "n_cjk_a": len(G.CJK.findall(hp["a"]["text"])),
                              "n_cjk_b": len(G.CJK.findall(hp["b"]["text"]))}
            # 交错插入，避免 4 组 h7 全挤在末尾
            pos = sorted(random.Random(v).sample(range(PER_VARIANT + len(extra)), len(extra)))
            merged, src = [], list(pairs)
            it_extra = list(extra)
            for k in range(PER_VARIANT + len(extra)):
                if k in pos:
                    merged.append(it_extra.pop(0))
                else:
                    merged.append(src.pop(0))
            pairs = merged

        tag = tag_fmt % v
        spec = {"tag": tag,
                "title": "文字评读（第 %d 组）" % v,
                "question": "这两段里，哪一段更像是真人作家写的？",
                "pairs": pairs}
        (specs / (tag + ".json")).write_text(json.dumps(spec, ensure_ascii=False, indent=1),
                                            encoding="utf-8")
        (keys / (tag + ".json")).write_text(json.dumps(key, ensure_ascii=False, indent=1),
                                           encoding="utf-8")
    n_h7 = 0
    if a.with_h7:
        n_h7 = len(json.loads((ROOT / a.with_h7).read_text(encoding="utf-8"))["pairs"])
    index_path.write_text(
        json.dumps({"n_items": len(items), "n_anchors": len(anchors),
                    "variants": N_VARIANTS,
                    "per_variant": PER_VARIANT + n_h7,
                    "n_pool_items": PER_VARIANT,
                    "with_h7": bool(a.with_h7), "n_h7": n_h7,
                    "strata": bool(a.strata), "wave": a.wave, "id_prefix": pref,
                    "note": a.waves_note, "index": index},
                   ensure_ascii=False, indent=1), encoding="utf-8")
    print("→ %d 个变体 × %d 组 = %d 组；%s"
          % (N_VARIANTS, PER_VARIANT, N_VARIANTS * PER_VARIANT,
             index_path.relative_to(ROOT)))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
