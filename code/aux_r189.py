# -*- coding: utf-8 -*-
"""辅助侧 R189：H 帧在「人类文本内部」是否完全饱和？——跨作者三对。

已知 H 帧：真人内部同作者两段（s1 vs s3、s1 vs s4）全部零翻默认（R167、R187）；
但「真人 vs R101」给 16/16 且方向与人评相反（R150F），「R101 vs N4」也选 R101。
本轮问：四位**人类**作者之间，H 帧是否仍有偏好？

【预注册，运行前写定；判据按每对 6 次核算】
  预测：三对（刘 vs 何、刘 vs 王、刘 vs 韩）**全部零翻默认**（每对 @B == 0）。
  理由：若 H 帧是「人味」轴，四位都是人类作家，它没有理由排序。
  判据：三对全部 @B == 0 ⇒ 预测成立（H 帧在人类文本内部完全饱和，只在「人 vs 机」上有信号且方向反常）；
        任一出现 @A>0 且 @B>0 ⇒ 预测失败（H 帧按作者风格切分，需进一步定位是哪种风格属性）。
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
import program_r53 as P  # noqa: E402
from aux_r160 import CJK  # noqa: E402

P.STORE = ROOT / "results" / "aux_r189.json"
H = P.FRAMES["H"]
SRC = {
    "刘": ROOT / "作品" / "刘慈欣小说全合集-50篇短中长.txt",
    "何": ROOT / "作品" / "何夕科幻小说合集（TXT）",
    "王": ROOT / "作品" / "_H带外部" / "王晋康",
    "韩": ROOT / "作品" / "韩松",
}
WIN, IDX = 800, 5


def read_any(p: Path) -> str:
    for enc in ("utf-8", "gbk", "gb18030"):
        try:
            t = p.read_text(encoding=enc)
            if len(CJK.findall(t)) > 100:
                return t
        except Exception:
            continue
    return p.read_text(encoding="utf-8", errors="ignore")


def stream(author: str) -> str:
    files = sorted(SRC[author].rglob("*.txt")) if SRC[author].is_dir() else [SRC[author]]
    return "".join("".join(p for p in re.split(r"\n+", read_any(f)) if p.strip()) for f in files)


def main() -> None:
    print("【预注册】H 帧 刘 vs 何 / 刘 vs 王 / 刘 vs 韩 ⇒ 预测三对全部零翻默认（@B == 0）\n")
    txt = {a: stream(a) for a in SRC}
    win = {}
    for a, s in txt.items():
        start = IDX * WIN
        w = s[start:start + WIN]
        win[a] = w
        print(f"{a}: 窗口 {len(w)} 字符（汉字 {len(CJK.findall(w))}）")
    doc = P.load()
    for a in ("刘", "何"):
        for rep in (0, 1):
            key = f"{a}|r{rep}"
            if P.get(doc, "AA_H189", key) is None:
                P.put(doc, "AA_H189", key, {"pick": P.letter(P.ask(f"{H}\n\n【A】\n{win[a]}\n\n【B】\n{win[a]}",
                                                                  cap=512, effort="none"))})
    aa = [v["pick"] for v in doc["data"].get("AA_H189", {}).values() if isinstance(v, dict)]
    print(f"\nA/A 抽查：A={aa.count('A')}/{len(aa)}")

    pairs = [(f"{a}|r{rep}", win["刘"], win[a]) for a in ("何", "王", "韩") for rep in range(3)]
    P.run(doc, "R189H", pairs, {"H": H}, "deepseek-flash", "左臂=刘慈欣窗口 · 右臂=其他作者窗口")

    bad = []
    for a in ("何", "王", "韩"):
        r = {k: v for k, v in doc["data"].get("R189H", {}).items() if isinstance(v, dict) and k.startswith(f"{a}|")}
        x = [v for v in r.values() if v.get("left_is_A") and v.get("pick") in ("A", "B")]
        b = [v for v in r.values() if not v.get("left_is_A") and v.get("pick") in ("A", "B")]
        wa, wb = sum(1 for v in x if v["pick"] == "A"), sum(1 for v in b if v["pick"] == "B")
        kind = "内容偏好" if wa > 0 and wb > 0 else ("A位锁·无信息" if wb == 0 else "偏置")
        print(f"刘 vs {a}: 左臂 @A {wa}/{len(x)}、@B {wb}/{len(b)} ⇒ {wa + wb}/{len(x) + len(b)}  {kind}")
        if wb > 0:
            bad.append(a)
    print(f"\n判据（三对全部 @B == 0）：{'✅ 预测成立（H 帧在人类文本内部饱和）' if not bad else f'❌ 预测失败（{bad} 有翻默认）'}")


if __name__ == "__main__":
    main()
