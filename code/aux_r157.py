# -*- coding: utf-8 -*-
"""辅助侧 R157：自然实验——高细节密度的「真人刘」窗口，判者还偏不偏爱 R101？

假设 H_d：判者的 H 帧偏爱由**可核验细节密度**驱动（R101 的器械密度是刘基线 76 倍，§15）。
若 H_d 成立，则从刘慈欣已发表语料里挑出密度最高（最接近 R101 那种「器械+操作」质感）的窗口，
判者应当转向偏爱这些真人窗口；若这些窗口仍 0/6 输给 R101，则密度不是充分原因。

优点：**不造新文本**（无改写者混杂），用既有语料做自然实验；缺点：密度仍远低于 R101（真人语料本身低）。
判者调用：3 个高密度窗口 × 2 序 × 2 重复 = 12（H 帧 A/A 基线 12/12 = 100%）。
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
import program_r53 as P  # noqa: E402
from aux_detail_density import rate, CJK  # noqa: E402

P.STORE = ROOT / "results" / "aux_r157.json"
H = P.FRAMES["H"]
CACHE = ROOT / "results" / "aux_r157_windows.json"


def windows(n: int = 120, win: int = 800) -> list[str]:
    src = ROOT / "作品" / "刘慈欣小说全合集-50篇短中长.txt"
    text = src.read_text(encoding="utf-8", errors="replace")
    paras = [p.strip() for p in re.split(r"\n+", text) if len(CJK.findall(p)) >= win]
    out = []
    for p in paras:
        for i in range(0, len(CJK.findall(p)) - win, win // 2):
            seg = p[i:i + win]
            if len(CJK.findall(seg)) >= win * .8:
                out.append(seg)
            if len(out) >= n:
                return out
    return out


def ranked() -> list[dict]:
    import json
    if CACHE.exists():
        return json.loads(CACHE.read_text(encoding="utf-8"))
    rows = []
    for w in windows(120):
        r = rate(w)
        rows.append({"text": w, "density": sum(r.values()), **r})
    rows.sort(key=lambda x: -x["density"])
    CACHE.write_text(json.dumps(rows[:20], ensure_ascii=False, indent=1), encoding="utf-8")
    return rows[:20]


def main() -> None:
    top = ranked()
    print(f"刘慈欣 120 个 800 字窗口按细节密度排序，前 5：")
    for r in top[:5]:
        print(f"  density={r['density']:6.2f} instr={r['instr']:5.2f} proc={r['proc']:5.2f}  "
              f"{r['text'][:34]}…")
    mid = top[len(top) // 2]
    print(f"  中位 density={mid['density']:.2f}（R101 为 49.2、真人 r6 为 7.2）")

    doc = P.load()
    pairs = []
    r101 = [ROOT / "results/samples_r97" / f"s{i}n12.md" for i in (1, 2)]
    for idx, r in enumerate(top[:3]):
        for rep in range(2):
            left = r101[idx % 2].read_text(encoding="utf-8")
            pairs.append((f"hi{idx}|r{rep}", left, r["text"]))  # 左臂=R101
    P.run(doc, "R157C", pairs, {"H": H}, "deepseek-flash",
          "左臂=R101（细节密度更高）")
    rows = {k: v for k, v in doc["data"].get("R157C", {}).items() if isinstance(v, dict)}
    ab = [v for v in rows.values() if v.get("left_is_A") and v.get("pick") in ("A", "B")]
    ba = [v for v in rows.values() if not v.get("left_is_A") and v.get("pick") in ("A", "B")]
    f_r101 = sum(1 for v in ba if v["pick"] == "B")
    f_liu = sum(1 for v in ab if v["pick"] == "B")
    print(f"\n【关键读数】R101 在 B 位翻默认 {f_r101}/{len(ba)}；高密度真人窗口在 B 位翻默认 {f_liu}/{len(ab)}")


if __name__ == "__main__":
    main()
