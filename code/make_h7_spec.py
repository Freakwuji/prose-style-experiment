# -*- coding: utf-8 -*-
"""h7 题包：选文、等长裁剪、写 spec 与答案键。

## 这一轮问什么
h6 已经知道「人评一眼看出 R101 不像人」（12:2，p=0.013）。h7 要问的是：
**只给规则盲写出来的 R102 / R103，人还看得出来吗？** 外加一个机器内部对照：
新装置（R102/R103）比旧装置（R101）更像人吗？

四组：
  p1 R102-s1  vs 真人-s3      新装置 vs 人（场景一）
  p2 R103-s1b vs 真人-s4      新装置 vs 人（场景一，另一稿）
  p3 R102-s2  vs R101-s1      新装置 vs 旧装置（场景二 vs 场景一，靠长度与体裁打平）
  p4 R103-s2  vs R101-s2      新装置 vs 旧装置

**为什么真人锚点换成 s3/s4**：h6 用的是 s1/s2，同一批评者可能记得内容；换两篇没见过的，
保住「没读过」这个前提。R102/R103 与 R101 的模型路径不同（plans/60 §4.2），
所以 p3/p4 读的是「哪种文本更像人」，不是「哪个装置更强」。

## 等长裁剪
同一组两段的汉字数差必须小：否则评者会拿长度当线索（h6 是 665–694）。
规则：从开头按自然段累加，到 ≥660 汉字停；若超 780，回退到该段最后一个句末标点。
两组取两段中较短者做统一目标，保证同组同长。

用法：python -X utf8 code/make_h7_spec.py
输出：results/eval_specs/h7.json；页面与答案键由 make_eval_page.py 生成
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

CJK = re.compile(r"[\u4e00-\u9fff]")
TARGET = 680

# (pair id, 甲臂名, 甲文件, 乙臂名, 乙文件)
PAIRS = [
    ("p1", "R102", "results/samples_r102/s1n13.md", "人类", "evals/blind/r6/src/s3.txt"),
    ("p2", "R103", "results/samples_r103/s1n14b.md", "人类", "evals/blind/r6/src/s4.txt"),
    ("p3", "R102", "results/samples_r102/s2n13.md", "R101", "results/samples_r97/s1n12.md"),
    ("p4", "R103", "results/samples_r103/s2n14.md", "R101", "results/samples_r97/s2n12.md"),
    # T29（2026-12-04）：N19 = 今晚的流水线成品（holdobj 配置 → 整句两遍法 → 丢 C3≠0，成品率 50%）。
    # 人锚换成 h_band 三位作者里两段没被 h6/h7 用过的（h1/h2 由 code/make_n19_pool.py 落地）。
    ("p5", "N19", "results/n19_pool/n19_04.md", "人类", "evals/blind/r7/src/h1.txt"),
]


def n_cjk(t: str) -> int:
    return len(CJK.findall(t))


def clip(text: str, target: int) -> str:
    """按自然段累加到 target 汉字，超 1.2 倍就回退到句末标点。"""
    paras = [p.strip() for p in re.split(r"\n\s*\n", text.strip()) if p.strip()]
    out, n = [], 0
    for p in paras:
        if n >= target:
            break
        out.append(p)
        n += n_cjk(p)
    s = "\n\n".join(out)
    if n_cjk(s) > target * 1.2:
        # 回退到最接近 target 的句末标点
        pos, acc = 0, 0
        for m in re.finditer(r"[。！？”]", s):
            acc = n_cjk(s[:m.end()])
            if acc >= target:
                pos = m.end()
                break
        if pos:
            s = s[:pos]
    return s.strip()


def hard_clip(text: str, target: int) -> str:
    """裁到 target 汉字：在句末标点处断，取「不超过 target 的最后一个句末」；
    若通篇都超（第一句就长），退而取「第一个超过 target 的句末」。"""
    text = text.strip()
    ends = [m.end() for m in re.finditer(r"[。！？”]", text)]
    if not ends:
        return text
    below = [e for e in ends if n_cjk(text[:e]) <= target]
    if below:
        cut = below[-1]
        # 别把最后一句砍得太狠：距 target 少于 120 字时再往前找一句
        if target - n_cjk(text[:cut]) > 120 and len(below) > 1:
            cut = below[-2] if target - n_cjk(text[:below[-2]]) < 200 else cut
    else:
        cut = ends[0]
    return text[:cut].strip()


def main() -> int:
    specs, keys, report = [], {}, []
    for pid, aname, arel, bname, brel in PAIRS:
        a_raw = (ROOT / arel).read_text(encoding="utf-8", errors="replace")
        b_raw = (ROOT / brel).read_text(encoding="utf-8", errors="replace")
        # 同组同长：目标 = 两段都能裁到的长度，两边都按句末强制裁
        tgt = min(TARGET, n_cjk(a_raw) - 20, n_cjk(b_raw) - 20)
        a, b = hard_clip(a_raw, tgt), hard_clip(b_raw, tgt)
        na, nb = n_cjk(a), n_cjk(b)
        for _ in range(6):                    # 逐步压低目标，直到差 ≤20
            if abs(na - nb) <= 20:
                break
            tgt -= 30
            a, b = hard_clip(a_raw, tgt), hard_clip(b_raw, tgt)
            na, nb = n_cjk(a), n_cjk(b)
        specs.append({"id": pid, "a": {"text": a, "arm": aname}, "b": {"text": b, "arm": bname}})
        keys[pid] = {"a": aname, "b": bname}
        report.append((pid, aname, na, bname, nb, abs(na - nb)))
        print("%s  %-5s %4d 字  vs  %-5s %4d 字   差 %d" % (pid, aname, na, bname, nb, abs(na - nb)))

    spec = {
        "tag": "h7",
        "title": "两段文字，哪一段更像真人写的",
        "question": "这两段里，哪一段更像是真人作家写的？",
        "pairs": specs,
    }
    dst = ROOT / "results" / "eval_specs" / "h7.json"
    dst.parent.mkdir(parents=True, exist_ok=True)
    dst.write_text(json.dumps(spec, ensure_ascii=False, indent=1), encoding="utf-8")
    (ROOT / "results" / "eval_keys" / "h7.json").write_text(
        json.dumps(keys, ensure_ascii=False, indent=1), encoding="utf-8")
    print("\n→ %s（%d 组）" % (dst.relative_to(ROOT), len(specs)))
    print("→ results/eval_keys/h7.json")
    worst = max(r[5] for r in report)
    print("同组最大长度差：%d 字 %s" % (worst, "（可接受）" if worst <= 40 else "（偏大，检查）"))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
