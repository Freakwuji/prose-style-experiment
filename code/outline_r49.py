# -*- coding: utf-8 -*-
"""R27：内容是杠杆，还是残留措辞？

R25 发现：给真人原文让模型改写，探针「是」率 3/9 = 33%（直接生成是 0%）。
但改写稿与原文仍有 8-gram 重合（中位 0.19），所以有两种解释：
  ① 内容层：真人提供了"写什么"，句子由模型自己出 ⇒ 可行；
  ② 残留措辞：改写保留了原句骨架，探针认的是那些片段。

本实验切断解释②：两步走。
  A 只写梗概：读真人 480 字，输出 200–300 字的事件梗概（明确要求不保留原句）；
  B 只看梗概：从一个干净上下文中写 1200 字片段（完全看不到原文）；
  C 探针。
若「是」率仍 >0 ⇒ 内容层是杠杆（可操作）；若跌回 0 ⇒ 是残留措辞。36 次调用。
"""
from __future__ import annotations

import json
import sys
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
import gate_axes as G  # noqa: E402
from mix_r42 import Q as PROBE_Q, judge_one  # noqa: E402
from pair_r27b import API, binom_two  # noqa: E402

EX27 = ROOT / "results" / "excerpts_r27b"
OUTL = ROOT / "results" / "outlines_r49"
SAMP = ROOT / "results" / "samples_r49"
OUT = ROOT / "results" / "judge_r49.json"
MODEL = "qwen-flash"
SYS = "你是一个中文小说写作者。严格按要求执行，不解释、不寒暄、只输出正文。"
P_OUTLINE = """读下面这段小说片段，写出它的**内容梗概**：
- 只写"发生什么"：谁、在哪、做什么、争的是什么、按顺序列出事件；
- 保留关键物件、读数、术语、人物关系的具体信息；
- **不要保留任何原句**，全部用你自己的话；
- 200–300 字，不分段，不评论，不点题。

【片段】
{src}
"""
P_WRITE = """根据下面的内容梗概，写一段约 1200 字的中文科幻小说片段。
你没看过原稿，只能依据梗概写；梗概里的人和事必须都写到，可以自己补细节。

要求：句子长短不刻句，段落长短不齐；不要总结句或升华句；
不要用「仿佛」「似乎」「像是……一样」这类套喻；结尾停在一个具体动作上。

【梗概】
{outline}
"""


def gen(prompt: str, key: str, cap: int = 4000) -> str:
    body = json.dumps({"model": MODEL, "temperature": 0.85, "max_tokens": cap,
                       "messages": [{"role": "system", "content": SYS},
                                    {"role": "user", "content": prompt}]},
                      ensure_ascii=False).encode("utf-8")
    for att in range(6):
        try:
            req = urllib.request.Request(API, data=body,
                                         headers={"Authorization": f"Bearer {key}",
                                                  "Content-Type": "application/json; charset=utf-8"})
            with urllib.request.urlopen(req, timeout=240) as r:
                time.sleep(3.0)
                return (json.loads(r.read().decode("utf-8"))["choices"][0]["message"]["content"] or "").strip()
        except Exception as e:                                 # noqa: BLE001
            time.sleep(max(4.0 * (att + 1), 65.0 if "429" in str(e) else 0))
    return ""


def ov8(a: str, b: str) -> float:
    na, nb = "".join(G.CJK.findall(a)), "".join(G.CJK.findall(b))
    ga = {na[i:i + 8] for i in range(max(0, len(na) - 7))}
    gb = {nb[i:i + 8] for i in range(max(0, len(nb) - 7))}
    return len(ga & gb) / max(len(ga), 1) if ga else 0.0


def main() -> int:
    OUTL.mkdir(parents=True, exist_ok=True)
    SAMP.mkdir(parents=True, exist_ok=True)
    key = next(l.strip() for l in Path(
        r"D:\My World\Study\Program Practise\marathon\whu-grabber\whu_key.txt"
    ).read_text(encoding="utf-8-sig").splitlines() if l.strip() and not l.startswith("#"))
    doc = {"tag": "r49", "tier": "deepseek-flash", "question": PROBE_Q, "answers": {}}
    if OUT.exists():
        old = json.loads(OUT.read_text(encoding="utf-8"))
        if old.get("tag") == "r49":
            doc = old
    for qn in range(1, 13):
        qid = f"q{qn:02d}"
        src = (EX27 / f"r27b_{qid}_0.md").read_text(encoding="utf-8")
        op, sp = OUTL / f"o{qn:02d}.md", SAMP / f"s{qn:02d}r49.md"
        if not op.exists():
            o = gen(P_OUTLINE.format(src=src), key, 4000)
            if not o:
                print(f"  {qid} 梗概失败")
                continue
            op.write_text(o, encoding="utf-8")
        if not sp.exists():
            w = gen(P_WRITE.format(outline=op.read_text(encoding="utf-8")), key, 8000)
            if not w:
                print(f"  {qid} 写作失败")
                continue
            sp.write_text(w, encoding="utf-8")
        txt = sp.read_text(encoding="utf-8")
        k = qid
        if (doc["answers"].get(k) or {}).get("ans") not in ("是", "否"):
            ans = judge_one(txt, "deepseek-flash", key)
            doc["answers"][k] = {"ans": ans, "cjk": len(G.CJK.findall(txt)),
                                 "ov8": round(ov8(src, txt), 3)}
            print(f"  {qid} ({doc['answers'][k]['cjk']} 汉字, 8gram重合 {doc['answers'][k]['ov8']:.3f}) → {ans}")
            OUT.write_text(json.dumps(doc, ensure_ascii=False, indent=1), encoding="utf-8")
            time.sleep(2.0)
    vals = [v for v in doc["answers"].values() if v["ans"] in ("是", "否")]
    n, kk = len(vals), sum(1 for v in vals if v["ans"] == "是")
    if n == 0:
        print("!! 无有效回答，检查生成是否为空")
        return 1
    ovs = sorted(v["ov8"] for v in vals)
    print(f"\n=== R27 只看梗概重写：{kk}/{n} = {kk/n:.1%}  p={binom_two(kk,n):.4f} ===")
    if ovs:
        print(f"8-gram 与原文重合：中位 {ovs[len(ovs)//2]:.3f}（R25 改写为 0.19）")
    print("对照：原位真人 9/12 = 75%；直接生成 0%；R25 改写 3/9 = 33%。")
    if kk >= 3:
        print("⇒ 梗概版仍能拿到「是」⇒ **内容层是杠杆**，且与残留措辞无关。")
    else:
        print("⇒ 梗概版跌回 0 ⇒ R25 的 33% 来自残留措辞/原句骨架，不是内容层。")
    return 0


if __name__ == "__main__":
    sys.exit(main())
