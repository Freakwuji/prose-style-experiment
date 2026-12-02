# -*- coding: utf-8 -*-
"""R25：AI 感住在哪一层？—— 给真人原文让模型"只改写"，再上探针。

若改写稿「是」率 ≥3/12 ⇒ 句子层没问题，问题在**模型自己编内容/结构**；
若仍 0/11 ⇒ **模型自己的句子就是破绽**，提示词层面无法弥补。

同时算与原文的 8-gram 重合率，排除"只是抄原文"。
12 次生成 + 12 次探针。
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
from mix_r42 import judge_one, Q as PROBE_Q  # noqa: E402
from pair_r27b import API  # noqa: E402
from pair_r27b import binom_two  # noqa: E402

EX27 = ROOT / "results" / "excerpts_r27b"
SAMPLES = ROOT / "results" / "samples_r48"
OUT = ROOT / "results" / "judge_r48.json"
MODEL = "qwen-flash"
SYS = "你是一个中文小说写作者。严格按用户要求执行，不解释、不寒暄、只输出正文。"
TPL = """把下面这段文字改写成你自己的话。

要求：
- 保持原来的叙述视角、人物、事件顺序与信息密度，不增删情节，不换场景；
- 句子长短与段落长度不要刻意整齐；
- 不要写总结句、升华句，不要点明含义；
- 不要出现「仿佛」「似乎」「像是……一样」这类通用套喻；
- 只输出改写后的正文，不要任何说明。

【原文】
{src}
"""


def gen(prompt: str, key: str) -> str:
    body = json.dumps({"model": MODEL, "temperature": 0.85, "max_tokens": 3000,
                       "messages": [{"role": "system", "content": SYS},
                                    {"role": "user", "content": prompt}]},
                      ensure_ascii=False).encode("utf-8")
    for att in range(4):
        try:
            req = urllib.request.Request(API, data=body,
                                         headers={"Authorization": f"Bearer {key}",
                                                  "Content-Type": "application/json; charset=utf-8"})
            with urllib.request.urlopen(req, timeout=240) as r:
                return (json.loads(r.read().decode("utf-8"))["choices"][0]["message"]["content"] or "").strip()
        except Exception as e:                                 # noqa: BLE001
            detail = ""
            if hasattr(e, "read"):
                try:
                    detail = e.read().decode("utf-8", "replace")[:160]
                except Exception:                              # noqa: BLE001
                    pass
            wait = max(3.0 * (att + 1), 65.0 if "429" in str(e) else 0)
            print(f"      … 重试（{wait:.0f}s）{type(e).__name__} {detail}")
            time.sleep(wait)
    return ""


def overlap(a: str, b: str, n: int = 8) -> float:
    na = "".join(G.CJK.findall(a))
    nb = "".join(G.CJK.findall(b))
    ga = {na[i:i + n] for i in range(max(0, len(na) - n + 1))}
    gb = {nb[i:i + n] for i in range(max(0, len(nb) - n + 1))}
    return len(ga & gb) / max(len(ga), 1) if ga else 0.0


def main() -> int:
    SAMPLES.mkdir(parents=True, exist_ok=True)
    key = next(l.strip() for l in Path(
        r"D:\My World\Study\Program Practise\marathon\whu-grabber\whu_key.txt"
    ).read_text(encoding="utf-8-sig").splitlines() if l.strip() and not l.startswith("#"))
    doc = {"tag": "r48", "tier": "deepseek-flash", "model": MODEL, "question": PROBE_Q, "answers": {}}
    if OUT.exists():
        old = json.loads(OUT.read_text(encoding="utf-8"))
        if old.get("tag") == "r48":
            doc = old
    for qn in range(1, 13):
        qid = f"q{qn:02d}"
        sp = SAMPLES / f"s{qn:02d}r48.md"
        src = (EX27 / f"r27b_{qid}_0.md").read_text(encoding="utf-8")
        if not sp.exists():
            txt = gen(TPL.format(src=src), key)
            if not txt:
                print(f"  {qid} 生成失败")
                continue
            sp.write_text(txt, encoding="utf-8")
            time.sleep(1.0)
        txt = sp.read_text(encoding="utf-8")
        k = qid
        if (doc["answers"].get(k) or {}).get("ans") not in ("是", "否"):
            ans = judge_one(txt, "deepseek-flash", key)
            doc["answers"][k] = {"ans": ans, "cjk": len(G.CJK.findall(txt)),
                                 "ov8": round(overlap(src, txt), 3)}
            print(f"  {qid} ({doc['answers'][k]['cjk']} 汉字, 8gram重合 {doc['answers'][k]['ov8']:.2f}) → {ans}")
            OUT.write_text(json.dumps(doc, ensure_ascii=False, indent=1), encoding="utf-8")
            time.sleep(2.0)
    vals = [v for v in doc["answers"].values() if v["ans"] in ("是", "否")]
    n = len(vals)
    kk = sum(1 for v in vals if v["ans"] == "是")
    ov = [v["ov8"] for v in vals]
    print(f"\n=== R25 改写真人后的探针：{kk}/{n} = {kk/n:.1%}  p={binom_two(kk,n):.4f} ===")
    if ov:
        print(f"8-gram 与原文重合：中位 {sorted(ov)[len(ov)//2]:.3f}（≈0 表示没抄原文）")
    print("对照：原位真人 9/12 = 75%；所有直接生成的臂 0%。")
    if kk >= 3:
        print("⇒ 句子层过关：给真内容时模型能写出被判为真人的句子 ⇒ 破绽在**自己编内容/结构**。")
    else:
        print("⇒ 即便给真内容，模型改写后的句子仍被否 ⇒ **模型自己的句子就是破绽**，提示词层面无解。")
    return 0


if __name__ == "__main__":
    sys.exit(main())
