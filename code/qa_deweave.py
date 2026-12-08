# -*- coding: utf-8 -*-
"""`plans/553`：**去咬合**（`deweave`）——把"相邻句重复得太厉害"的稿子拉下带。

此前所有工序都在**抬** `O3c`（`weave`/`weave2`/`c3list` 的副作用）；这一族做反向：
把 Jaccard 最高的相邻句对逐条列出，要求**删掉重复的实字、换成别的说法**，让句子各自站稳。

只对 `O3c > HI` 的稿子动手；其余原样复制（保证目的臂齐全、可逐篇配对）。

用法：
  python -X utf8 code/qa_deweave.py --src-tag a_qwf_final_q4_s3 --dst-tag a_qwf_deweave_q4_s3 \
      --scene 3 --window "650,800" --model qwen-flash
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

TPL_DEWEAVE = (
    "下面是一段中文小说片段。它的问题是**相邻的句子重复得太厉害**：后一句把前一句用过的实字又用了一遍，"
    "读起来像在绕圈子。检测器把最重复的 {n_pair} 处列在下面（列前 12 对）：\n{pairs}\n\n"
    "请**只在这些位置做减重**，硬要求：\n"
    "1. 每一对里，**后一句换掉与前一句重复的那个实字**（换成同义或换个角度写），"
    "让两句各自独立；**不要**因此加解释、不要加新情节；\n"
    "2. **不要改变情节、人物、场景、顺序、语气**；不要加标题、说明、总结；\n"
    "3. 保持全文 {lo_soft}–{hi_soft} 汉字（不足就往细节里补，超出就删枝节）；\n"
    "4. 除这些句对处尽量逐字保留；**不要原样返回**。\n"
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


def dense_block(src: str, cap: int = 12) -> tuple[str, int]:
    """列出 Jaccard 最高的相邻句对（排除短句与对话行）。"""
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
        rows.append((len(ca & cb) / len(ca | cb), a, b))
    rows.sort(key=lambda r: -r[0])
    out = []
    for k, (j, a, b) in enumerate(rows[:cap], 1):
        out.append("  %2d) 重合%.2f 前句「%s」 → 后句「%s」" % (k, j, a[-16:], b[:16]))
    return "\n".join(out), len(rows)


def main() -> int:
    src_tag = opt("--src-tag", "a_qwf_final_q4_s3")
    dst_tag = opt("--dst-tag", "a_qwf_deweave_q4_s3")
    window = opt("--window", "650,800")
    lo_soft, hi_soft = [int(x) for x in window.split(",")]
    model = opt("--model", "qwen-flash")

    src_dir, dst_dir = BASE / src_tag, BASE / dst_tag
    files = sorted(src_dir.glob("s*c*.md"))
    if not files:
        raise SystemExit("源臂没有稿子：%s" % src_dir)

    rows, sel = [], []
    for f in files:
        t = f.read_text(encoding="utf-8-sig").strip()
        v = BS.feat(t)["O3c"]
        rows.append((f, t, v))
        if v > HI:
            sel.append(f.name)
    print("源臂 %s：%d 篇；带上（>%.2f）%d 篇将被减重（预计 %d calls）"
          % (src_tag, len(files), HI, len(sel), len(sel)))
    if "--dry" in sys.argv:
        print("名单：", " ".join(sel))
        return 0

    A._lock_activity()                       # noqa: SLF001
    R.MODEL_NAME = model
    print("路由检查：%s；模型：%s" % (R.P.route(), model))
    dst_dir.mkdir(parents=True, exist_ok=True)

    done, calls, bad = 0, 0, 0
    for f, t, v in rows:
        dst = dst_dir / f.name
        if f.name not in sel:
            if not dst.exists():
                shutil.copyfile(f, dst)
            continue
        if dst.exists() and (dst_dir / (f.name + ".meta.json")).exists():
            continue
        pairs, npair = dense_block(t)
        try:
            out, _ = R.call(TPL_DEWEAVE.format(lo_soft=lo_soft, hi_soft=hi_soft, src=t,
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
        print("  %-11s O3c %5.1f → %5.1f ｜字 %4d → %4d" % (f.name, v, v2, R.CJK(t), R.CJK(out)))
        (dst_dir / (f.name + ".meta.json")).write_text(json.dumps(
            {"deweave": True, "model": model, "o3c_before": round(v, 2),
             "o3c_after": round(v2, 2)}, ensure_ascii=False, indent=1), encoding="utf-8")
        done += 1
    print("完成：减重 %d 篇，失败 %d 篇，共 %d calls" % (done, bad, calls))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
