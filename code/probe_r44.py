# -*- coding: utf-8 -*-
"""R21：定性改造臂（r44）的探针测量。

把 r44 样本各切 480 汉字（取 25% 处，与既有口径一致），单段问「是否出自刘慈欣已发表作品？是/否」。
校准表（R18）：纯伪作 0%，纯真人 75%。四臂（c/t/d/q）均为 0%（R19）。
"""
from __future__ import annotations

import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
import gate_axes as G  # noqa: E402
from mix_r42 import Q, judge_one  # noqa: E402
from pair_r27b import binom_two  # noqa: E402

SRC = ROOT / "results" / "samples_r44"
EX = ROOT / "results" / "excerpts_r44"
OUT = ROOT / "results" / "judge_r44.json"
SKIP = {"s4r44.md"}          # 拉丁 2.0%，踩线（_audit_samples 判脏）
WIN = 480


def cut(t: str) -> str:
    m = list(G.CJK.finditer(t))
    if len(m) <= WIN:
        return t
    a = min(int(.25 * len(m)), len(m) - WIN)
    return t[m[a].start(): m[a + WIN - 1].end()]


def main() -> int:
    EX.mkdir(parents=True, exist_ok=True)
    key = next(l.strip() for l in Path(
        r"D:\My World\Study\Program Practise\marathon\whu-grabber\whu_key.txt"
    ).read_text(encoding="utf-8-sig").splitlines() if l.strip() and not l.startswith("#"))
    doc = {"tag": "r44", "tier": "deepseek-flash", "question": Q, "answers": {}}
    if OUT.exists():
        old = json.loads(OUT.read_text(encoding="utf-8"))
        if old.get("tag") == "r44":
            doc = old
    files = sorted([p for p in SRC.glob("s*r44.md") if p.name not in SKIP],
                   key=lambda p: int(p.stem[1:].split("r")[0]))
    print(f"样本 {len(files)} 份（跳过 {sorted(SKIP)}）")
    for p in files:
        k = p.stem
        if (doc["answers"].get(k) or {}).get("ans") in ("是", "否"):
            continue
        txt = cut(p.read_text(encoding="utf-8"))
        (EX / f"r44_{k}.md").write_text(txt, encoding="utf-8")
        ans = judge_one(txt, "deepseek-flash", key)
        doc["answers"][k] = {"ans": ans}
        print(f"  {k} ({len(G.CJK.findall(txt))} 汉字) → {ans}")
        OUT.write_text(json.dumps(doc, ensure_ascii=False, indent=1), encoding="utf-8")
        time.sleep(2.0)
    vals = [v["ans"] for v in doc["answers"].values() if v["ans"] in ("是", "否")]
    n, k = len(vals), sum(1 for v in vals if v == "是")
    print(f"\n=== R21 定性臂探针：{k}/{n} = {k/n:.1%}  p={binom_two(k,n):.4f} ===")
    print("对照：纯伪作 0/12；c/t/d/q 均 0%；纯真人 9/12 = 75%。")
    if k > 0:
        print("★ 首次出现非零「是」率 → 定性改造可能是杠杆，值得放大样本。")
    else:
        print("仍为 0 → 这条提示词层面的定性改造也没跨过去。")
    return 0


if __name__ == "__main__":
    sys.exit(main())
