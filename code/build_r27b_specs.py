# -*- coding: utf-8 -*-
"""R4-b：把 h5b 的两个「真刘慈欣」格子留下，把两个伪作格子换成 r27 的 c / t 两臂，
生成 r27b 题包 + 答案键 + 摘录（12 题 × 4 段，700 汉字，从 45% 位置起）。

为什么要这样换：h5b 的两段真人已经按长度配对好了，只换伪作才能保持「难度不变、只变臂」。
c 臂与 t 臂**同生成器、同温度、只差一行 prompt**，所以这是严格的单变量配对实验。

用法：python code/build_r27b_specs.py
"""
from __future__ import annotations

import json
import re
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
import gate_axes as G  # noqa: E402

SRC_SPEC = ROOT / "results" / "eval_specs" / "h5b.json"
C_DIR = ROOT / "results" / "samples_r27"
OUT_EX = ROOT / "results" / "excerpts_r27b"
TARGET_LEN = 480      # 四段一律 480 汉字：最短的臂样本只有 781 汉字，从 25% 起也只够 480
START_FRAC = 0.25      # 从 25% 位置起截，避开开头（防认原文）
ARMS = {"c": "r27·c", "t": "r27·t"}


def sample(arm: str, qid: str) -> str:
    """按题号在 4 份样本里轮转取（每份素材会被复用 3 次，必须在结论里声明）。"""
    idx = (int(re.sub(r"\D", "", qid)) - 1) % 4 + 1
    p = C_DIR / f"s{idx}{arm}.md"
    return G.read_any(p)


def cut(t: str, n: int = TARGET_LEN, start_frac: float = START_FRAC) -> str:
    """按汉字序号定位，从 start_frac 位置起截**恰好 n 个汉字**（保留标点）。

    旧实现靠「子串里每个字往后 find」找回位置，遇到重复字会把区间推歪，
    结果截出 285 字的残段——这是错的，长度差本身就是判者的线索。
    """
    idx = [i for i, ch in enumerate(t) if "\u4e00" <= ch <= "\u9fff"]
    if len(idx) <= n:
        return t.strip()
    a = int(len(idx) * start_frac)
    b = min(len(idx) - 1, a + n - 1)
    return t[idx[a]:idx[b] + 1].strip()


def main() -> int:
    spec = json.loads(SRC_SPEC.read_text(encoding="utf-8"))
    keys = json.loads((ROOT / "results" / "eval_keys" / "h5b.json").read_text(encoding="utf-8"))
    OUT_EX.mkdir(parents=True, exist_ok=True)
    items, newkeys, reuse = [], {}, {}
    for it in spec["items"]:
        qid = it["id"]
        reals = [o for o in it["options"] if o["arm"] == "刘慈欣"]
        if len(reals) != 2:
            raise SystemExit(f"!! {qid} 真人段不是 2 个：{len(reals)}")
        opts, kk = [], []
        want = TARGET_LEN
        for i, o in enumerate(reals):
            dst = OUT_EX / f"r27b_{qid}_{i}.md"
            raw = (ROOT / o["file"]).read_text(encoding="utf-8-sig")
            dst.write_text(cut(raw, want), encoding="utf-8")
            opts.append({"arm": "刘慈欣", "file": str(dst.relative_to(ROOT))})
            kk.append("刘慈欣")
        # 两段真人的汉字数，用来把伪作裁到相近长度
        rl = [len(G.CJK.findall((ROOT / o["file"]).read_text(encoding="utf-8-sig")))
              for o in reals]
        want = TARGET_LEN
        for j, arm in enumerate(("c", "t")):
            txt = cut(sample(arm, qid), want)
            n = len(G.CJK.findall(txt))
            reuse[ARMS[arm]] = reuse.get(ARMS[arm], 0) + 1
            dst = OUT_EX / f"r27b_{qid}_{2 + j}.md"
            dst.write_text(txt, encoding="utf-8")
            opts.append({"arm": ARMS[arm], "file": str(dst.relative_to(ROOT)), "n_cjk": n})
            kk.append(ARMS[arm])
        items.append({"id": qid, "options": opts})
        newkeys[qid] = kk
        gaps = [o.get("n_cjk") for o in opts if o.get("n_cjk")]
        print(f"{qid}: 真={rl} 伪={gaps}")

    (ROOT / "results" / "eval_specs" / "r27b.json").write_text(json.dumps({
        "tag": "r27b",
        "title": "② 2B 单变量配对（c=旧 prompt / t=新 prompt，同生成器 qwen-flash）",
        "question": "这四段里，哪一段是刘慈欣写的？",
        "n_options": 4,
        "caveats": [
            "2 段真人（取自 h5b，已按长度配对）+ 1 段 r27·c + 1 段 r27·t",
            "c 与 t 同生成器 qwen-flash、同温度 0.85、同 seed 段，只差一行 prompt",
            "每臂只有 4 份独立素材，12 题里各复用 3 次——独立性缺陷必须随结论一起报",
            "旧臂 r7·E / r25·N4 无版本戳；本包两臂有版本戳（results/samples_r27/stamp.json）",
        ],
        "items": items,
    }, ensure_ascii=False, indent=1), encoding="utf-8")
    (ROOT / "results" / "eval_keys" / "r27b.json").write_text(json.dumps({
        "tag": "r27b", "question": "这四段里，哪一段是刘慈欣写的？",
        "keys": newkeys,
        "reuse": reuse,
        "note": "每臂 4 份独立素材，各复用 3 次；McNemar 的有效独立素材只有 4 对。",
    }, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"\n→ results/eval_specs/r27b.json + eval_keys/r27b.json + {len(list(OUT_EX.iterdir()))} 个摘录")
    print(f"复用：{reuse}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
