# -*- coding: utf-8 -*-
"""给已发出的题包补**素材出处表**（不改题包本身）。

问题：`results/eval_specs/h5a.json/h5b.json` 的选项只记了 `arm` 与 `file`（摘录文件），
没记这段摘录**来自哪一部作品、哪一份臂样本**。2B 的素材复用次数（旧臂 4 份 / 新臂 2 份）
因此只能靠「语料总量」推断，无法从题包本身核对。

做法：摘录文件名是 `<tag>_<qid>_<k>.md`，生成时按「作品名/样本路径」写出，
所以用 10-gram 反查即可还原出处；结果另存 `*.provenance.json`，**不动 spec**（它已被判过）。
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(Path(__file__).resolve().parent))

SPECS = ROOT / "results" / "eval_specs"


def sh(t: str, k: int = 10) -> set[str]:
    t = "".join(ch for ch in t if not ch.isspace())
    return {t[i:i + k] for i in range(0, max(0, len(t) - k + 1))}


def sources() -> dict[str, str]:
    """把候选来源建成 10-gram → 标签 的索引（作品/臂样本各一份）。"""
    idx: dict[str, str] = {}
    # 臂样本
    for d, lab in ((ROOT / "results" / "samples_r7", "旧臂 r7·E"),
                   (ROOT / "results" / "samples_r25", "新臂 r25·N4")):
        for p in sorted(d.glob("*.md")):
            for g in sh(p.read_text(encoding="utf-8-sig")):
                idx.setdefault(g, f"{lab}/{p.name}")
    # 真人作品：只索引到「作者/作品」，避免把整库正文读进来算哈希
    from h_band_lead import HEXI_DIR, HS_DIR, WJK_DIR, dedupe, load_files, load_sections
    from split_liucixin import SRC, split_works
    from corpus_pools import clean

    def add(name: str, body: str) -> None:
        for g in sh(body):
            idx.setdefault(g, name)

    _, works, _ = split_works(SRC.read_text(encoding="utf-8-sig", errors="replace"))
    for w in works:
        body, _ = clean(w["body"], w["num"])
        add(f"刘慈欣《{w['title']}》", body)
    for nm, d, mode in (("何夕", HEXI_DIR, "files"), ("王晋康", WJK_DIR, "sections"),
                        ("韩松", HS_DIR, "sections")):
        raw = load_files(d) if mode == "files" else load_sections(d)
        kept, _ = dedupe(raw)
        for name, body in kept:
            add(f"{nm}/{name}", body)
    return idx


def main() -> int:
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:                                    # noqa: BLE001
        pass
    idx = sources()
    print(f"索引 10-gram {len(idx)} 条")
    for tag in ("h5a", "h5b"):
        spec = json.loads((SPECS / f"{tag}.json").read_text(encoding="utf-8"))
        out, unmatched = {}, 0
        for it in spec["items"]:
            rows = []
            for o in it["options"]:
                t = (ROOT / o["file"]).read_text(encoding="utf-8-sig")
                gs = sh(t)
                votes: dict[str, int] = {}
                for g in gs:
                    lab = idx.get(g)
                    if lab:
                        votes[lab] = votes.get(lab, 0) + 1
                best = max(votes.items(), key=lambda kv: kv[1]) if votes else ("?", 0)
                cover = best[1] / max(1, len(gs))
                if cover < 0.5:
                    unmatched += 1
                rows.append({"arm": o["arm"], "file": o["file"],
                             "source": best[0], "覆盖": round(cover, 3)})
            out[it["id"]] = rows
        dst = SPECS / f"{tag}.provenance.json"
        dst.write_text(json.dumps({"tag": tag, "note": "由 code/make_provenance.py 反查生成；"
                                   "spec 本身未改动（已被判过）", "items": out},
                                  ensure_ascii=False, indent=1), encoding="utf-8")
        used = {}
        for rows in out.values():
            for r in rows:
                used[r["source"]] = used.get(r["source"], 0) + 1
        arm_reuse = {k: v for k, v in used.items() if "臂" in k}
        print(f"{tag}: 覆盖<0.5 的选项 {unmatched} 个；臂素材复用 {arm_reuse}")
        print(f"  → {dst.name}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
