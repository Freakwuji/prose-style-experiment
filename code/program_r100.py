# -*- coding: utf-8 -*-
"""R100：三选一强制排序 —— d_uneven vs r44 vs t（L 问句，六个排列各 12 组）。

两两比较时 d_uneven > r44 > t 但差异被"真人/生成"层压平；本实验检验强制三选一能否恢复梯度。
"""
from __future__ import annotations

import itertools
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
import program_r53 as P  # noqa: E402

Q3 = "下面三段中文小说片段，哪一段更像刘慈欣已发表作品的文风？只回答 A、B 或 C。"
OUT66 = ROOT / "results" / "samples_r66"


def r100(doc):
    du = sorted(OUT66.glob("s*du.md"))
    r44 = P.r44_files()
    t = P.tfiles()
    n = 12
    tris = [(f"k{i}", du[i % len(du)], r44[i % len(r44)], t[i % len(t)]) for i in range(n)]
    for key, x, y, z in tris:
        for perm in itertools.permutations([("du", x), ("r44", y), ("t", z)]):
            k = f"{key}|{''.join(p[0] + '-' for p in perm)}"
            if P.get(doc, "R100", k) is not None:
                continue
            body = "\n\n".join(f"【{chr(65+j)}】\n{perm[j][1]}" for j in range(3))
            ans = P.letter(P.ask(f"{Q3}\n\n{body}"))
            P.put(doc, "R100", k, {"pick": ans, "order": [p[0] for p in perm]})
            P.time.sleep(1.0)
    from collections import Counter
    cnt = Counter()
    for k, v in doc["data"].get("R100", {}).items():
        if not isinstance(v, dict) or v.get("pick") not in ("A", "B", "C"):
            continue
        cnt[v["order"]["ABC".index(v["pick"])]] += 1
    tot = sum(cnt.values())
    print("\n=== R100 三选一（L 问句）===")
    for a, c in cnt.most_common():
        print(f"  {a:<8} {c}/{tot} = {c/max(tot,1):.1%}")


if __name__ == "__main__":
    r100(P.load())
