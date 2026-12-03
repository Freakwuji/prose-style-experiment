# -*- coding: utf-8 -*-
"""辅助侧 R195：配对判定本身是否稳定？——两个独立区块重跑。

§44 发现**绝对分**在歧义文本（s3）上极差可达 2。自然的问题：**配对比较**是否也同样不稳？
本轮选两对，各跑两个独立区块（每区块 2 序 × 3 重复 = 6 次）：
  P1 = 真人-s1 vs 真人-s3     （缺口宽 2.67–3.67，历史 6/6）
  P2 = R101-s2 vs 真人-s2     （缺口 2.00–2.33，**最贴近阈值的信号案例**，历史 6/6）

【预注册，判据按每区块 6 次核算】
  预测：两对的每个区块都保持双侧信号（@A>0 且 @B>0，合计 ≥5/6）。
  判据：四区块全满足 ⇒ 配对判定稳定，规程无需「跑两次」；
        任一区块 @B==0 ⇒ 配对也随文本歧义摇摆，规程须加「同一配对至少跑两次、两次同向才采信」。
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
import program_r53 as P  # noqa: E402

P.STORE = ROOT / "results" / "aux_r195.json"
L = P.FRAMES["L"]
F = {
    "s1": ROOT / "evals/blind/r6/src/s1.txt",
    "s2": ROOT / "evals/blind/r6/src/s2.txt",
    "s3": ROOT / "evals/blind/r6/src/s3.txt",
    "R101-s2": ROOT / "results/samples_r97/s2n12.md",
}
PAIRS = {"P1": ("s1", "s3"), "P2": ("R101-s2", "s2")}
BLOCKS = 2


def tally(doc, pid: str, blk: int) -> tuple:
    pre = f"{pid}b{blk}|"
    rows = {k: v for k, v in doc["data"].get("R195", {}).items() if isinstance(v, dict) and k.startswith(pre)}
    x = [v for v in rows.values() if v.get("left_is_A") and v.get("pick") in ("A", "B")]
    y = [v for v in rows.values() if not v.get("left_is_A") and v.get("pick") in ("A", "B")]
    return sum(1 for v in x if v["pick"] == "A"), len(x), sum(1 for v in y if v["pick"] == "B"), len(y)


def main() -> None:
    print("【预注册】两对 × 两区块，均须 @A>0 且 @B>0、合计 ≥5/6\n")
    doc = P.load()
    txt = {k: p.read_text(encoding="utf-8") for k, p in F.items()}
    for pid, (a, b) in PAIRS.items():
        for blk in range(BLOCKS):
            pairs = [(f"{pid}b{blk}|r{rep}", txt[a], txt[b]) for rep in range(3)]
            P.run(doc, "R195", pairs, {"L": L}, "deepseek-flash", f"左臂={a}")
            wa, na, wb, nb = tally(doc, pid, blk)
            ok = wa > 0 and wb > 0 and wa + wb >= 5
            print(f"  {pid} 区块{blk}: @A {wa}/{na}、@B {wb}/{nb} ⇒ {wa + wb}/{na + nb}  {'✅ 双侧信号' if ok else '❌ 不是双侧信号'}")

    print("\n=== 汇总 ===")
    bad = []
    for pid in PAIRS:
        blocks = [tally(doc, pid, b) for b in range(BLOCKS)]
        signs = ["A" if (w[0] > 0 and w[2] > 0) else "零翻" for w in blocks]
        print(f"  {pid}: " + " | ".join(f"{w[0] + w[2]}/{w[1] + w[3]}" for w in blocks) + f"  区块形态 {signs}")
        if any(s == "零翻" for s in signs):
            bad.append(pid)
    print(f"\n判据：{'❌ 有配对区块出现零翻，配对判定不稳' if bad else '✅ 四区块全为双侧信号，配对判定稳定'}"
          f"{'' if not bad else f'（{bad}）'}")


if __name__ == "__main__":
    main()
