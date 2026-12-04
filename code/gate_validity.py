# -*- coding: utf-8 -*-
"""R370：门的效度检验——把人类原文切成 ≈1300 字片段，喂进我们自己的门。

用法：python -X utf8 code/gate_validity.py --json
判据见 plans/207z17。
"""
from __future__ import annotations

import argparse
import collections
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import path_check as P                      # noqa: E402

CJK = re.compile(r"[\u3400-\u4dbf\u4e00-\u9fff]")
SENT = re.compile(r"[^。！？…\n]+[。！？…]*")
SIZE = 1300


def pieces(text: str, size: int = SIZE) -> list[str]:
    """按句累积到 size 汉字切一片，不跨篇。"""
    # 按**整段**累积（保住段落结构，不切断段落）
    paras = [p.strip() for p in text.split("\n") if p.strip()]
    out, buf, cur = [], [], 0
    for p in paras:
        k = len(CJK.findall(p))
        if k == 0:
            continue
        buf.append(p)
        cur += k
        if cur >= size:
            out.append("\n\n".join(buf))
            buf, cur = [], 0
    if cur >= size // 2:
        out.append("\n\n".join(buf))
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    corp = json.loads((ROOT / "results" / "corpus_v2.json").read_text(encoding="utf-8"))

    rows, fail_cnt = [], collections.Counter()
    for it in corp["human"]:
        for k, pc in enumerate(pieces(it["text"]), 1):
            P.g.ENT = {}
            r = P.check_one("h%d.md" % k, pc, "A", no_ent=True)
            fails = r["fails"]
            for f in fails:
                fail_cnt[f.split(" ")[0]] += 1
            rows.append({"who": it.get("author", "?"), "piece": k, "cjk": len(CJK.findall(pc)),
                         "n_fails": len(fails), "fails": fails})

    n = len(rows)
    ok_all = sum(1 for r in rows if r["n_fails"] == 0)
    ent_key = "实体"
    no_ent = [r for r in rows if all(ent_key not in f for f in r["fails"])]
    ok_noent = sum(1 for r in no_ent if r["n_fails"] == 0)

    print("人类片段 %d 片（每片 ≈%d 汉字）" % (n, SIZE))
    print("P1 完整门通过        %d/%d = %.1f%%" % (ok_all, n, ok_all / n * 100))
    print("P2 去掉实体条后通过  %d/%d = %.1f%%" % (ok_noent, len(no_ent), ok_noent / len(no_ent) * 100))
    print("\nP3 逐条（人类被哪条杀掉）：")
    for k, v in fail_cnt.most_common():
        print("  %-10s %4d 片 (%.1f%%)" % (k, v, v / n * 100))
    if a.json:
        out = ROOT / "results" / "gate_validity.json"
        out.write_text(json.dumps({"n": n, "ok_all": ok_all, "ok_noent": ok_noent,
                                   "noent_n": len(no_ent), "fail_cnt": dict(fail_cnt),
                                   "rows": rows}, ensure_ascii=False, indent=1),
                       encoding="utf-8", newline="")
        print("\n→ " + str(out))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
