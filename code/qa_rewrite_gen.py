# -*- coding: utf-8 -*-
"""`plans/507`：**生成后**路线——把已有稿子「只补长度」地扩写到目标窗口，其余要求逐字不动。

为什么需要（`plans/506`）：
  · `A95`：提示词级的长度约束反向有效（窗口 700–900 的臂中位只有 461）；
  · `A96`：同一条自检句把 `C3` 从 44% 砍到 23%、内带率抬到 73.7%，只差长度；
  ⇒ 那就**不要重写整篇**，只让模型在原稿上补长度。

与既有脚本的分工：本脚本**不生成新题面**，输入是另一个 tag 的成品稿；
`qa_gen_activity._lock_activity()` 的 key 纪律照旧（官方 key 清空、路由必须 activity）。

用法：
  python -X utf8 code/qa_rewrite_gen.py --src-tag a_win700_s2_h --dst-tag a_win700_s2_h_rew \
      --scene 2 --window "700,900" --n 300
"""
from __future__ import annotations

import hashlib
import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import gen_pool_n19 as G          # noqa: E402
import program_r53 as P           # noqa: E402
import qa_gen_activity as A       # noqa: E402

BASE = ROOT / "results" / "pool_n19"
CJK = G.CJK

TPL = (
    "下面是一段中文小说片段。请把它**补写**到全文 {lo}–{hi} 汉字。\n"
    "要求：只增加动作、环境、物件细节与对话；**不要改变情节走向、人物、场景、语气**；"
    "不要加标题、不要加说明、不要总结、不要分条；保持原有的句法习惯与节奏。\n"
    "写完自己数一遍汉字数：不足 {lo} 就继续补写，超过 {hi} 就删到 {hi} 以内。\n\n"
    "原稿如下：\n\n{src}\n"
)


def call(prompt: str, retries: int = 4) -> tuple[str, float]:
    body = {"model": G.MODEL, "temperature": G.TEMP, "max_tokens": 3500,
            "reasoning_effort": "none",
            "messages": [{"role": "user", "content": prompt}]}
    last = ""
    for k in range(retries):
        t0 = time.time()
        try:
            d = P.chat(body, timeout=600)
            txt = (d["choices"][0]["message"]["content"] or "").strip()
            if len(txt) < 60:
                raise RuntimeError("过短（%d 字）" % len(txt))
            return txt, time.time() - t0
        except Exception as e:                     # noqa: BLE001
            last = "%s: %s" % (type(e).__name__, e)
            time.sleep(1.5 * (k + 1))
    raise SystemExit("!! 调用失败：%s" % last)


def main() -> int:
    argv = sys.argv[1:]

    def opt(name, default):
        return argv[argv.index(name) + 1] if name in argv else default

    src_tag = opt("--src-tag", "a_win700_s2_h")
    dst_tag = opt("--dst-tag", src_tag + "_rew")
    scene = opt("--scene", "2")
    lo, hi = [int(x) for x in opt("--window", "700,900").split(",")]
    limit = int(opt("--n", "300"))

    src_dir, dst_dir = BASE / src_tag, BASE / dst_tag
    if not src_dir.is_dir():
        raise SystemExit("!! 源 tag 不存在：%s" % src_dir)
    dst_dir.mkdir(parents=True, exist_ok=True)
    files = sorted(src_dir.glob("s%sc*.md" % scene))[:limit]
    todo = [f for f in files if not (dst_dir / f.name).exists()]
    print("源 %d 篇，已完成 %d 篇，待补 %d 篇（窗口 %d–%d）"
          % (len(files), len(files) - len(todo), len(todo), lo, hi))
    if not todo:
        return 0

    A._lock_activity()                            # noqa: SLF001
    print("路由检查：%s" % P.route())
    bad = 0
    for i, f in enumerate(todo, 1):
        src = f.read_text(encoding="utf-8-sig").strip()
        t0 = time.time()
        try:
            out, dt = call(TPL.format(lo=lo, hi=hi, src=src))
        except SystemExit as e:
            print("  [%3d/%3d] %-14s 失败：%s" % (i, len(todo), f.name, e))
            bad += 1
            continue
        (dst_dir / f.name).write_text(out, encoding="utf-8")
        meta = {"src_tag": src_tag, "src_md5": hashlib.md5(src.encode()).hexdigest()[:10],
                "window": [lo, hi], "model": G.MODEL, "temp": G.TEMP,
                "src_cjk": CJK(src), "out_cjk": CJK(out), "secs": round(dt, 2)}
        (dst_dir / (f.name + ".meta.json")).write_text(
            json.dumps(meta, ensure_ascii=False, indent=1), encoding="utf-8")
        print("  [%3d/%3d] %-14s 源 %4d 字 → 新 %4d 字  %.1fs"
              % (i, len(todo), f.name, CJK(src), CJK(out), time.time() - t0))
    print("完成：失败 %d 篇" % bad)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
