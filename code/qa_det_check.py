# -*- coding: utf-8 -*-
"""判定：`qa_matvar.one(premise, k)` 在同 k 下是否**逐字复现**。

若是 ⇒ 种子决定输出，`A627`–`A632` 的 Δ_rep 只能来自「种子不同」，批次漂移可排除。
若不是 ⇒ 存在**非种子随机性**，所有 Δ_rep 的解释都要改（预注册 §五 的漏洞被证实）。

只读既有稿 + 3 次重算（3 calls），不覆盖任何池文件。
"""
from __future__ import annotations

import difflib
import hashlib
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import qa_matvar as MV                                # noqa: E402

CELL = os.environ.get("DET_CELL", "a_mat3_p2")
POOL = os.path.join(ROOT, "results", "pool_n19", CELL)
OUT = os.path.join(ROOT, "_agent", "runs", "2026-12-21-night", "det")
KS = (1, 2, 3)


def sha(t: str) -> str:
    return hashlib.sha1(t.strip().encode("utf-8")).hexdigest()[:16]


def main() -> int:
    os.makedirs(OUT, exist_ok=True)
    body = open(os.path.join(POOL, "_premise.md"), encoding="utf-8-sig").read().strip()
    print("素材 %s sha1=%s" % (CELL, sha(body)))
    same = 0
    for k in KS:
        old_p = os.path.join(POOL, "m%02d.md" % k)
        old = open(old_p, encoding="utf-8-sig").read().strip()
        new = MV.one(body, k, 1200, "").strip()
        open(os.path.join(OUT, "k%02d_new.md" % k), "w", encoding="utf-8", newline="").write(new + "\n")
        eq = sha(old) == sha(new)
        same += eq
        print("k=%d 旧 %s (%d 字) ｜ 新 %s (%d 字) ｜ 逐字相同=%s"
              % (k, sha(old), len(old), sha(new), len(new), eq))
        if not eq:
            sm = difflib.SequenceMatcher(None, old, new)
            print("   相似度 %.3f" % sm.ratio())
            for line in list(difflib.unified_diff(old.split("\n"), new.split("\n"),
                                                  lineterm="", n=0))[2:8]:
                print("   " + line[:100])
    print("\n结论：%d/3 逐字复现 ⇒ %s"
          % (same, "种子决定输出（批次漂移可排除）" if same == 3
             else "存在非种子随机性 ⇒ 所有 Δ_rep 的解释须改"))
    return 0 if same == 3 else 1


if __name__ == "__main__":
    raise SystemExit(main())
