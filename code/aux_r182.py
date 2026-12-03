# -*- coding: utf-8 -*-
"""辅助侧 R182：把 §30 的「两段真人」扩到四段。

R180/R180b：r145（qwen 臂）对真人 s1/s2 合计 **11/12 胜**。但 §30.3 的边界是「个别段落未必代表刘慈欣总体风格」。
本轮加测 r6 的 s3、s4：r145-1 分别对 s3、s4，各 2 序 × 3 重复 = 6 次，共 12 次；AA 抽查 4 次。
  四段合并若仍显著偏向 r145 ⇒ 「L 帧把生成物排在刘慈欣之上」不再是两段个案；
  若 s3/s4 打平或反向 ⇒ §30 降回个案，必须写明「仅 s1/s2」。
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
import program_r53 as P  # noqa: E402

P.STORE = ROOT / "results" / "aux_r182.json"
L = P.FRAMES["L"]
Q = ROOT / "results/samples_r145/qwen38flash_1.md"
REAL = {f"real{i}": ROOT / f"evals/blind/r6/src/s{i}.txt" for i in (3, 4)}


def tally(doc, pid: str) -> str:
    r = {k: v for k, v in doc["data"].get("R182C", {}).items() if isinstance(v, dict) and k.startswith(f"{pid}|")}
    a = [v for v in r.values() if v.get("left_is_A") and v.get("pick") in ("A", "B")]
    b = [v for v in r.values() if not v.get("left_is_A") and v.get("pick") in ("A", "B")]
    wa, wb = sum(1 for v in a if v["pick"] == "A"), sum(1 for v in b if v["pick"] == "B")
    tag = "内容偏好（两侧一致）" if wa > 0 and wb > 0 else ("位置锁定/单侧" if (wa == 0) != (wb == 0) else "无信号")
    return f"左臂 @A {wa}/{len(a)}、@B {wb}/{len(b)} ⇒ {wa + wb}/{len(a) + len(b)}  {tag}"


def main() -> None:
    doc = P.load()
    q = Q.read_text(encoding="utf-8")
    txt = {k: p.read_text(encoding="utf-8") for k, p in REAL.items()}

    for k, t in txt.items():
        for rep in (0, 1):
            key = f"{k}|r{rep}"
            if P.get(doc, "AA_L182", key) is None:
                P.put(doc, "AA_L182", key, {"pick": P.letter(P.ask(f"{L}\n\n【A】\n{t}\n\n【B】\n{t}",
                                                                  cap=512, effort="none"))})
    aa = [v["pick"] for v in doc["data"].get("AA_L182", {}).values() if isinstance(v, dict)]
    print(f"A/A 抽查：A={aa.count('A')}/{len(aa)}")

    pairs = []
    for pid, rk in (("s3", "real3"), ("s4", "real4")):
        for rep in range(3):
            pairs.append((f"{pid}|r{rep}", q, txt[rk]))   # 左臂=r145
    P.run(doc, "R182C", pairs, {"L": L}, "deepseek-flash", "左臂=qwen-r145 · 右臂=真人")
    for pid in ("s3", "s4"):
        print(f"{pid}（r145 vs 真人）: {tally(doc, pid)}")
    print("\n合并：s1/s2 已测 11/12（r145 胜）；本轮 s3/s4 见上。")


if __name__ == "__main__":
    main()
