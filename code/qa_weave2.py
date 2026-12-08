# -*- coding: utf-8 -*-
"""`plans/549`：**强剂量补咬合**（`weave2`）——只给"实在咬不上"的句对，要求"每对至少共享一个实字"。

与 `qa_rewrite_gen.py --mode weave` 的区别：
  · `weave` 给 25 对"最不咬合"的，措辞较软（"在不改情节的前提下让后句与前句有实质承接"）；
  · 本脚本给**全部 Jaccard == 0 的相邻句对**（上限 40），并给出**可判定的硬要求**：
    "让后句至少复用前句的一个实字（名词/动词/形容词）"。

只对**缺口 ≤ `--deficit-max`** 的稿子动手（`plans/548` 的 `A137`：缺口越大越救不动）；
其余稿子原样复制，保证目的臂 120 篇齐全、可与源臂逐篇配对。

用法：
  python -X utf8 code/qa_weave2.py --src-tag a_qwf_c3list_q4_s3 --dst-tag a_qwf_weave2_q4_s3 \
      --scene 3 --window "650,800" --model qwen-flash --deficit-max 100
"""
from __future__ import annotations

import json
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import band_twoside as BS          # noqa: E402
import cohesion as CO              # noqa: E402
import qa_gen_activity as A        # noqa: E402
import qa_rewrite_gen as R         # noqa: E402

BASE = ROOT / "results" / "pool_n19"
LO, HI = 39.13, 78.26

TPL_WEAVE2 = (
    "下面是一段中文小说片段。它的问题是**句子之间咬不上**：相邻两句几乎不共享任何实字，"
    "读起来像一条条互不相干的句子。检测器已把这类句对逐条列出（共 {n_pair} 对，列前 40 对）：\n{pairs}\n\n"
    "请**只针对这些句对**做修改，硬要求：\n"
    "1. 每一对里，让**后一句至少复用前一句的一个实字**（名词、动词或形容词），"
    "自然融进句子里（指代、动作承接、同一物件继续写，都算）；**不要**为此加解释性旁白；\n"
    "2. **不要改变情节、人物、场景、顺序、语气**；不要加标题、说明、总结；\n"
    "3. 保持全文 {lo_soft}–{hi_soft} 汉字；不要整体重写，除这些句对处尽量逐字保留；\n"
    "4. **不要原样返回**。\n"
    "只输出改后的正文，不要解释。\n\n"
    "原稿如下：\n\n{src}\n"
)


def opt(name: str, default: str) -> str:
    if name in sys.argv:
        return sys.argv[sys.argv.index(name) + 1]
    for a in sys.argv:
        if a.startswith(name + "="):
            return a.split("=", 1)[1]
    return default


def pair_block(src: str, cap: int = 40) -> tuple[str, int]:
    """列出 Jaccard == 0 的相邻句对（排除任一句 <10 字或含引号的对话行）。"""
    ss = CO.split_sents(src)
    rows = []
    for i in range(1, len(ss)):
        a, b = ss[i - 1].strip(), ss[i].strip()
        if len(a) < 10 or len(b) < 10:
            continue
        if any(q in a + b for q in "「」“”\""):
            continue
        ca, cb = set(CO.content(a)), set(CO.content(b))
        if not ca or not cb:
            continue
        j = len(ca & cb) / len(ca | cb)
        if j <= 0.0:
            rows.append((j, a, b))
    rows.sort(key=lambda r: r[0])
    out = []
    for k, (_j, a, b) in enumerate(rows[:cap], 1):
        out.append("  %2d) 前句「%s」 → 后句「%s」" % (k, a[-14:], b[:14]))
    return "\n".join(out), len(rows)


def main() -> int:
    src_tag = opt("--src-tag", "a_qwf_c3list_q4_s3")
    dst_tag = opt("--dst-tag", "a_qwf_weave2_q4_s3")
    window = opt("--window", "650,800")
    lo_soft, hi_soft = [int(x) for x in window.split(",")]
    model = opt("--model", "qwen-flash")
    dmax = float(opt("--deficit-max", "100"))
    dry = "--dry" in sys.argv

    src_dir, dst_dir = BASE / src_tag, BASE / dst_tag
    files = sorted(src_dir.glob("s*c*.md"))
    if not files:
        raise SystemExit("源臂没有稿子：%s" % src_dir)

    sel, meta_rows = [], []
    for f in files:
        t = f.read_text(encoding="utf-8-sig").strip()
        v = BS.feat(t)["O3c"]
        dfc = LO - v
        meta_rows.append((f, t, v, dfc))
        if 0 < dfc <= dmax:
            sel.append(f.name)
    print("源臂 %s：%d 篇；缺口 ≤%.0f 的 %d 篇将被重做（预计 %d calls）"
          % (src_tag, len(files), dmax, len(sel), len(sel)))
    if dry:
        print("名单：", " ".join(sel))
        return 0

    A._lock_activity()                       # noqa: SLF001
    R.MODEL_NAME = model
    print("路由检查：%s；模型：%s" % (R.P.route(), model))
    dst_dir.mkdir(parents=True, exist_ok=True)

    done, calls, bad = 0, 0, 0
    for f, t, v, dfc in meta_rows:
        dst = dst_dir / f.name
        if f.name not in sel:
            if not dst.exists():
                shutil.copyfile(f, dst)
            continue
        if dst.exists() and (dst_dir / (f.name + ".meta.json")).exists():
            continue
        pairs, npair = pair_block(t)
        if npair == 0:
            print("  %-11s 缺口 %5.1f 但没有 Jaccard==0 的句对，跳过" % (f.name, dfc))
            if not dst.exists():
                shutil.copyfile(f, dst)
            continue
        try:
            out, _ = R.call(TPL_WEAVE2.format(lo_soft=lo_soft, hi_soft=hi_soft, src=t,
                                              pairs=pairs, n_pair=npair))
            calls += 1
        except SystemExit as e:
            print("  失败 %s：%s" % (f.name, e))
            bad += 1
            if dst.exists():
                dst.unlink()
            continue
        dst.write_text(out, encoding="utf-8")
        v2 = BS.feat(out)["O3c"]
        print("  %-11s 缺口 %5.1f ｜O3c %5.1f → %5.1f ｜字 %4d → %4d"
              % (f.name, dfc, v, v2, R.CJK(t), R.CJK(out)))
        (dst_dir / (f.name + ".meta.json")).write_text(json.dumps(
            {"weave2": True, "model": model, "deficit": round(dfc, 2),
             "o3c_before": round(v, 2), "o3c_after": round(v2, 2)}, ensure_ascii=False, indent=1),
            encoding="utf-8")
        done += 1
    print("完成：重做 %d 篇，失败 %d 篇，共 %d calls" % (done, bad, calls))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
