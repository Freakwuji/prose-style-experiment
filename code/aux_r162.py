# -*- coding: utf-8 -*-
"""辅助侧 R162：题材（市井职场 vs 宇宙宏大）是不是判者偏好的来源？

观察：R101 = 变电所/加氯泵房的市井职场；真人 r6 选段 = 宇宙/文明/生命 的宏大命题。
判者可能只是偏爱「日常职场质感」，与文风无关。

设计（客观选材，避免我主观挑段）：
在刘慈欣语料里给每个 800 字窗口算两个词表密度
  mundane（职场/日常：厂/班/车间/井/机器/工友/户口/工资/宿舍/机关/技术员…）
  cosmic （宇宙/文明/恒星/光年/时间/生命/维度/星系/纪元…）
取 mundane 高且 cosmic 低的前 3 个窗口（「最像 R101 题材」的真人段），与 R101 对打。
  - 若判者转向偏爱这些真人窗口 ⇒ 题材是主因；
  - 若仍 0/6 输 ⇒ 题材也不是主因（又一条边界）。

另外零成本记录：句长变异系数（CV）对比——判者可能偏爱句长更均匀的文本。
判者调用：AA 6 段 × 1 = 6；配对 3 组 × 2 序 × 2 重复 = 12。
"""
from __future__ import annotations

import json
import re
import statistics as st
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
import program_r53 as P  # noqa: E402
from aux_r160 import CJK  # noqa: E402

P.STORE = ROOT / "results" / "aux_r162.json"
H = P.FRAMES["H"]
CACHE = ROOT / "results" / "aux_r162_windows.json"
MUNDANE = re.compile(r"厂|班|车间|井|矿|机器|工友|户口|工资|宿舍|机关|技术员|工程|工地|单位|领导|"
                     r"上班|下班|值班|干活|工资条|食堂|操场|教室|办公室|会议室")
COSMIC = re.compile(r"宇宙|文明|恒星|星系|光年|维度|纪元|太阳系|黑洞|量子|时空|物种|生命|进化|"
                    r"亿年|万年|星际|舰队|外星")


def score(t: str) -> dict:
    h = len(CJK.findall(t)) or 1
    return {"mundane": 1000 * len(MUNDANE.findall(t)) / h,
            "cosmic": 1000 * len(COSMIC.findall(t)) / h}


def pool() -> list[dict]:
    if CACHE.exists():
        return json.loads(CACHE.read_text(encoding="utf-8"))
    src = ROOT / "作品" / "刘慈欣小说全合集-50篇短中长.txt"
    text = src.read_text(encoding="utf-8", errors="replace")
    rows = []
    for para in re.split(r"\n+", text):
        if len(CJK.findall(para)) < 800:
            continue
        for i in range(0, len(para) - 800, 400):
            seg = para[i:i + 800]
            if len(CJK.findall(seg)) < 700:
                continue
            s = score(seg)
            rows.append({"text": seg, **s})
    rows.sort(key=lambda r: -(r["mundane"] - r["cosmic"]))
    CACHE.write_text(json.dumps(rows[:40], ensure_ascii=False, indent=1), encoding="utf-8")
    return rows


def sent_cv(t: str) -> float:
    ss = [len(CJK.findall(s)) for s in re.split(r"[。！？\n]+", t) if len(CJK.findall(s)) >= 3]
    return st.pstdev(ss) / st.mean(ss) if len(ss) >= 4 else float("nan")


def main() -> None:
    rows = pool()
    top = rows[:3]
    print("最「市井职场」的真人窗口（mundane−cosmic 最高）：")
    for r in top:
        print(f"  m={r['mundane']:.1f} c={r['cosmic']:.1f}  {r['text'][:30]}…")
    r101 = [(ROOT / "results/samples_r97" / f"s{i}n12.md").read_text(encoding="utf-8") for i in (1, 2)]
    for i, t in enumerate(r101):
        s = score(t)
        print(f"  R101-s{i + 1}: m={s['mundane']:.1f} c={s['cosmic']:.1f}  句长CV={sent_cv(t):.2f}")
    print(f"  真人职场窗口句长CV：{[round(sent_cv(r['text']), 2) for r in top]}")
    print(f"  真人 r6 源句长CV：{[round(sent_cv((ROOT / f'evals/blind/r6/src/s{i}.txt').read_text(encoding='utf-8')), 2) for i in (1, 2)]}")

    doc = P.load()
    for i, r in enumerate(top):
        k = f"w{i}"
        if P.get(doc, "AA_H162", k) is None:
            P.put(doc, "AA_H162", k, {"pick": P.letter(P.ask(f"{H}\n\n【A】\n{r['text']}\n\n【B】\n{r['text']}",
                                                            cap=512, effort="none"))})
    for i in (0, 1):
        k = f"r101_{i}"
        if P.get(doc, "AA_H162", k) is None:
            P.put(doc, "AA_H162", k, {"pick": P.letter(P.ask(f"{H}\n\n【A】\n{r101[i]}\n\n【B】\n{r101[i]}",
                                                            cap=512, effort="none"))})
    ps = [v["pick"] for v in doc["data"].get("AA_H162", {}).values() if isinstance(v, dict)]
    print(f"\nAA 基线：A={ps.count('A')}/{len(ps)} = {ps.count('A') / max(len(ps), 1):.0%}")

    pairs = []
    for i, r in enumerate(top):
        for rep in range(2):
            pairs.append((f"w{i}|r{rep}", r101[i % 2], r["text"]))  # 左臂=R101
    P.run(doc, "R162C", pairs, {"H": H}, "deepseek-flash", "左臂=R101")
    r2 = {k: v for k, v in doc["data"].get("R162C", {}).items() if isinstance(v, dict)}
    ab = [v for v in r2.values() if v.get("left_is_A") and v.get("pick") in ("A", "B")]
    ba = [v for v in r2.values() if not v.get("left_is_A") and v.get("pick") in ("A", "B")]
    f_r = sum(1 for v in ba if v["pick"] == "B")
    f_l = sum(1 for v in ab if v["pick"] == "B")
    print(f"\n【关键读数】R101 在 B 位翻默认 {f_r}/{len(ba)}；市井职场真人窗口在 B 位翻默认 {f_l}/{len(ab)}")


if __name__ == "__main__":
    main()
