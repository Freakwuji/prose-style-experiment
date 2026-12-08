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
import cue_detect as CD           # noqa: E402
import cohesion as CO             # noqa: E402

BASE = ROOT / "results" / "pool_n19"
CJK = G.CJK

TPL = (
    "下面是一段中文小说片段。请把它**补写**到全文 {lo}–{hi} 汉字。\n"
    "要求：只增加动作、环境、物件细节与对话；**不要改变情节走向、人物、场景、语气**；"
    "不要加标题、不要加说明、不要总结、不要分条；保持原有的句法习惯与节奏。\n"
    "写完自己数一遍汉字数：不足 {lo} 就继续补写，超过 {hi} 就删到 {hi} 以内。\n\n"
    "原稿如下：\n\n{src}\n"
)

# `plans/509`：**C3 守卫**（生成后第二道）。只改"同字顶针"那类接缝，不碰情节。
TPL_TRIM = (
    "下面是一段中文小说片段，它**写得太长了**（需要删到 {lo}–{hi} 汉字）。\n"
    "请**只做删减**：删掉重复的修饰、枝节的描写、可省的铺垫与过渡；\n"
    "**不要改写情节、人物、场景、顺序、语气**；不要重写整段，能删就删；**不要添加任何新内容**；\n"
    "不要加标题、说明、总结。写完自己数一遍汉字数：仍超过 {hi} 就继续删。\n"
    "只输出改后的正文。\n\n"
    "原稿如下：\n\n{src}\n"
)


def weave_block(src: str, cap: int = 25) -> str:
    """列出 `O3c` 口径下**最不咬合**的相邻句对（实字 Jaccard 最低者），给模型做「衔接加固」。
    排除：任一句太短（<10 字）、或含引号（对话行，重合天然为 0，无意义）。"""
    ss = CO.split_sents(src)
    rows = []
    for i in range(1, len(ss)):
        a, b = ss[i - 1], ss[i]
        if len(a) < 10 or len(b) < 10:
            continue
        if "“" in a or "”" in a or "「" in a or "」" in a or "“" in b or "”" in b:
            continue
        ca, cb = set(CO.content(a)), set(CO.content(b))
        if not ca or not cb:
            continue
        rows.append((len(ca & cb) / len(ca | cb), i))
    rows.sort()
    out = []
    clean = lambda t: " ".join(t.split())
    for k, (j, i) in enumerate(rows[:cap], 1):
        out.append("  %2d) 前句结尾「%s」 重合%.2f 后句开头「%s」"
                   % (k, clean(ss[i - 1])[-14:], j, clean(ss[i])[:14]))
    return "\n".join(out)


TPL_WEAVE = (
    "下面是一段中文小说。它有一个毛病：有些**相邻的两句几乎不共享任何实词**，读起来像两块拼接。\n"
    "检测器把最不咬合的 25 处列在下面（前面是前句结尾，后面是后句开头）：\n{seams}\n\n"
    "请**只在这些位置做加固**：让后一句自然地回指前一句里的某个具体物件、动作或称呼"
    "（共用实词、或用代词回指那件东西），使两句读起来是接着说的。要求：\n"
    "1. **至少真正改掉 12 处**（不是原样返回）；\n"
    "2. **不要添加新情节**、不要改顺序与语气、不要加标题说明；\n"
    "3. 全文保持 {lo_soft}–{hi_soft} 汉字；除加固处外尽量逐字保留；\n"
    "4. 只输出正文，不要解释。\n\n"
    "原稿如下：\n\n{src}\n"
)


def seam_block(src: str, cap: int = 25) -> str:
    """把 `cue_detect.cue_c3` 检出的「尾/首重叠」逐条列成清单（给模型看的是**位置与字面**，不是分数）。"""
    n, _den, ex = CD.cue_c3(src)
    lines = []
    for k, e in enumerate(ex[:cap], 1):
        lines.append("  %2d) 前句结尾「%s」 ‖%s‖ 后句开头「%s」" % (k, e.split(" ‖")[0], e.split("‖")[1], e.split("‖ ")[-1]))
    if n > cap:
        lines.append("  ……另有 %d 处同类接缝" % (n - cap))
    return "\n".join(lines)


TPL_C3LIST = (
    "下面是一段中文小说片段。它有一批**同字顶针**的接缝：相邻小句之间，上一句结尾的词被下一句开头重复。\n"
    "检测器已在下面逐条列出（共 {n_seam} 处，列前 25 条）：\n{seams}\n\n"
    "请**只改这些接缝**：让每个接缝处的后句开头不再重复前句结尾的字词。要求：\n"
    "1. **不要改变情节、人物、场景、顺序、语气**；不要加标题、说明、总结；\n"
    "2. 保持全文 {lo_soft}–{hi_soft} 汉字；\n"
    "3. 除接缝处外尽量逐字保留；**不要原样返回**。\n"
    "只输出改后的正文，不要解释。\n\n"
    "原稿如下：\n\n{src}\n"
)



TPL_C3 = (
    "下面是一段中文小说片段。它有一个毛病：有不少句子用**同字顶针**把两句缝在一起——"
    "上一句结尾的字（常见是「的」「了」「着」「就」「他」「她」这类）被下一句的开头又重复一遍。\n"
    "请**逐处找出这些接缝并改掉**（通常有 10–30 处；**至少改 12 处**），"
    "让每句的开头不再承接上一句结尾的字。要求：\n"
    "1. **不要改变情节、人物、场景、顺序、语气**；不要加标题、说明、总结；\n"
    "2. 保持全文 {lo_soft}–{hi_soft} 汉字；不要把句子改短，也不要把段落合并；\n"
    "3. 除接缝处的措辞外，其余尽量逐字保留；**不要原样返回不改**。\n"
    "写完自己数一遍汉字数，不要写任何解释。\n\n"
    "原稿如下：\n\n{src}\n"
)



TPL_C3WEAVE = (
    "下面是一段中文小说片段，需要做两处修改（互相独立，一次做完）：\n\n"
    "【A. 拆顶针】相邻小句之间，上一句结尾的词被下一句开头重复，检测器列出如下"
    "（共 {n_seam} 处，列前 25 条）：\n{seams}\n"
    "  ⇒ 让每个接缝处的后句开头不再重复前句结尾的字词。\n\n"
    "【B. 补咬合】下面这些相邻句对**几乎不共享实字**（读起来跳），请在不改情节的前提下"
    "让后句与前句有实质的词义承接（共用一两个实字、指代明确、动作连续）：\n{weave}\n\n"
    "总要求：\n"
    "1. 两条都做；**不要改变情节、人物、场景、顺序、语气**；不要加标题、说明、总结；\n"
    "2. 保持全文 {lo_soft}–{hi_soft} 汉字；\n"
    "3. 除上述两处外尽量逐字保留；**不要原样返回**。\n"
    "只输出改后的正文，不要解释。\n\n"
    "原稿如下：\n\n{src}\n"
)


MODEL_NAME = G.MODEL          # 可用 --model 覆盖（换模型复现用，plans/533）


def call(prompt: str, retries: int = 4) -> tuple[str, float]:
    body = {"model": MODEL_NAME, "temperature": G.TEMP, "max_tokens": 3500,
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
    mode = opt("--mode", "lengthen")
    if mode not in ("lengthen", "c3", "c3list", "trim", "weave", "c3weave"):
        raise SystemExit("--mode 只能是 lengthen / c3 / c3list / trim / weave / c3weave")
    global MODEL_NAME
    MODEL_NAME = opt("--model", MODEL_NAME)
    tpl = {"lengthen": TPL, "c3": TPL_C3, "c3list": TPL_C3LIST,
           "trim": TPL_TRIM, "weave": TPL_WEAVE, "c3weave": TPL_C3WEAVE}[mode]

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
            if mode == "c3list":
                out, dt = call(tpl.format(lo_soft=lo, hi_soft=hi, src=src,
                                          seams=seam_block(src), n_seam=CD.cue_c3(src)[0]))
            elif mode == "weave":
                out, dt = call(tpl.format(lo_soft=lo, hi_soft=hi, src=src, seams=weave_block(src)))
            elif mode == "c3weave":
                out, dt = call(tpl.format(lo_soft=lo, hi_soft=hi, src=src,
                                          seams=seam_block(src), n_seam=CD.cue_c3(src)[0],
                                          weave=weave_block(src, cap=12)))
            else:
                out, dt = call(tpl.format(lo=lo, hi=hi, lo_soft=lo, hi_soft=hi, src=src))
        except SystemExit as e:
            print("  [%3d/%3d] %-14s 失败：%s" % (i, len(todo), f.name, e))
            bad += 1
            continue
        (dst_dir / f.name).write_text(out, encoding="utf-8")
        meta = {"src_tag": src_tag, "src_md5": hashlib.md5(src.encode()).hexdigest()[:10],
                "window": [lo, hi], "model": MODEL_NAME, "temp": G.TEMP,
                "src_cjk": CJK(src), "out_cjk": CJK(out), "secs": round(dt, 2)}
        (dst_dir / (f.name + ".meta.json")).write_text(
            json.dumps(meta, ensure_ascii=False, indent=1), encoding="utf-8")
        print("  [%3d/%3d] %-14s 源 %4d 字 → 新 %4d 字  %.1fs"
              % (i, len(todo), f.name, CJK(src), CJK(out), time.time() - t0))
    print("完成：失败 %d 篇" % bad)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
