# -*- coding: utf-8 -*-
"""辅助侧 R161：嵌入性扩样复测（R160 的 4:1 方向是否站得住）。

R160：高嵌入窗口在 B 位翻默认 4/6、低嵌入 1/6（n 小、候选池仅 13 窗口）。
本轮放宽候选池（含细节句 ≥4、窗口 700 字），取最高/最低各 4 个，配对 4 组 × 2 序 × 2 重复 = 16 次，
另对本轮实际 8 段材料测 AA 基线（8 次）。合计 24 次判者调用。

已知混杂（须在结论里声明）：窗口来自不同篇目，篇目本身的差异无法与嵌入性完全分离。
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
import program_r53 as P  # noqa: E402
from aux_r160 import embed_score, CJK  # noqa: E402

P.STORE = ROOT / "results" / "aux_r161.json"
H = P.FRAMES["H"]
CACHE = ROOT / "results" / "aux_r161_windows.json"
WIN = 700


def pool() -> list[dict]:
    if CACHE.exists():
        return json.loads(CACHE.read_text(encoding="utf-8"))
    src = ROOT / "作品" / "刘慈欣小说全合集-50篇短中长.txt"
    text = src.read_text(encoding="utf-8", errors="replace")
    rows = []
    for para in re.split(r"\n+", text):
        if len(CJK.findall(para)) < WIN:
            continue
        for i in range(0, len(para) - WIN, WIN // 2):
            seg = para[i:i + WIN]
            if len(CJK.findall(seg)) < WIN * .85:
                continue
            e, tot = embed_score(seg)
            if tot >= 4 and e == e:
                rows.append({"text": seg, "embed": e, "det_sents": tot})
    rows.sort(key=lambda x: -x["embed"])
    CACHE.write_text(json.dumps(rows, ensure_ascii=False, indent=1), encoding="utf-8")
    return rows


def main() -> None:
    rows = pool()
    hi = rows[:4]
    lo = rows[-4:][::-1]
    print(f"候选 {len(rows)} 个。高嵌入 embed={[round(r['embed'], 2) for r in hi]}  "
          f"低嵌入 embed={[round(r['embed'], 2) for r in lo]}")
    for tag, rs in (("高", hi), ("低", lo)):
        for r in rs:
            print(f"  {tag} {r['embed']:.2f} {r['text'][:26]}…")

    doc = P.load()
    for i in range(4):
        for side, t in (("hi", hi[i]["text"]), ("lo", lo[i]["text"])):
            k = f"w{i}|{side}"
            if P.get(doc, "AA_H161", k) is None:
                P.put(doc, "AA_H161", k, {"pick": P.letter(P.ask(f"{H}\n\n【A】\n{t}\n\n【B】\n{t}",
                                                                cap=512, effort="none"))})
    ps = [v["pick"] for v in doc["data"].get("AA_H161", {}).values() if isinstance(v, dict)]
    print(f"\nAA 基线：A={ps.count('A')}/{len(ps)} = {ps.count('A') / max(len(ps), 1):.0%}")

    pairs = []
    for i in range(4):
        for rep in range(2):
            pairs.append((f"w{i}|r{rep}", hi[i]["text"], lo[i]["text"]))
    P.run(doc, "R161C", pairs, {"H": H}, "deepseek-flash", "左臂=高嵌入窗口")
    r2 = {k: v for k, v in doc["data"].get("R161C", {}).items() if isinstance(v, dict)}
    ab = [v for v in r2.values() if v.get("left_is_A") and v.get("pick") in ("A", "B")]
    ba = [v for v in r2.values() if not v.get("left_is_A") and v.get("pick") in ("A", "B")]
    fh = sum(1 for v in ba if v["pick"] == "B")
    fl = sum(1 for v in ab if v["pick"] == "B")
    print(f"\n【关键读数】高嵌入在 B 位翻默认 {fh}/{len(ba)}；低嵌入在 B 位翻默认 {fl}/{len(ab)}")
    print(f"  合计：高嵌入胜 {sum(1 for v in ab if v['pick'] == 'A') + fh}/{len(ab) + len(ba)}")


if __name__ == "__main__":
    main()
