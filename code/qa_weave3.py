# -*- coding: utf-8 -*-
"""`plans/582`：**中等咬合补强**（`weave3`）——针对 `0 < Jaccard <= 0.30` 的"轻微共享"句对。

与 `qa_weave2.py` 的分工（`plans/581` 的 `A161`）：
  · `weave2` 只修 `Jaccard == 0`（完全无共享）的句对；这类句对在 2–3 轮改写后被清空
    ⇒ 到那时 `weave2` 无出手目标，回带率必然为 0（与其能力无关）。
  · 残留带下稿的句对**几乎全部**落在 `0 < Jaccard <= 0.30`（中位 14/15、12/12）
    ⇒ 本脚本专门打这一档：要求"轻微共享"升级为**显式承接**（复用前句一个具体名词并写明关系）。

只对**缺口 > 0**（`O3c < LO`）且中等咬合句对 **>= --min-pair** 的稿子动手，其余原样复制。

用法：
  python -X utf8 code/qa_weave3.py --src-tag a_qwf_chain6_q4_s3 --dst-tag a_qwf_w3_s3 \
      --window "680,830" --model qwen-flash --deficit-max 100 --min-pair 3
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
QUOTES = "「」“”\""

TPL_WEAVE3 = (
    "下面是一段中文小说片段。它的问题**不是句子之间毫无关系，而是关系太弱**："
    "相邻两句只共用一个字眼，读起来仍像两条并列的陈述，没有承接。"
    "检测器已把这类句对逐条列出（共 {n_pair} 对，列前 40 对）：\n{pairs}\n\n"
    "请**只针对这些句对**做修改，硬要求：\n"
    "1. 每一对里，把后句改成**接着前句往下写**：后句要复用前句的**一个具体名词**"
    "（人、物、地点、身体部位皆可），并让读者看出两者的关系——"
    "是同一物件被继续摆弄、是因果、是同一动作的下一步、还是对照；\n"
    "2. 只改这两句的衔接处，**不要**为此加解释性旁白、不要加心理总结；\n"
    "3. **不要改变情节、人物、场景、顺序、语气**；不要加标题、说明、总结；\n"
    "4. 保持全文 {lo_soft}–{hi_soft} 汉字；除这些句对处尽量逐字保留；\n"
    "5. **不要原样返回**。\n"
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


def mid_block(src: str, cap: int = 40) -> tuple[str, int]:
    """列出 `0 < Jaccard <= 0.30` 的相邻句对（排除短句与含引号的对话行）。"""
    ss = CO.split_sents(src)
    rows = []
    for i in range(1, len(ss)):
        a, b = ss[i - 1].strip(), ss[i].strip()
        if len(a) < 10 or len(b) < 10:
            continue
        if any(q in a + b for q in QUOTES):
            continue
        ca, cb = set(CO.content(a)), set(CO.content(b))
        if not ca or not cb:
            continue
        j = len(ca & cb) / len(ca | cb)
        if 0.0 < j <= 0.30:
            rows.append((j, a, b))
    rows.sort(key=lambda r: r[0])          # 先修最弱的
    out = []
    for k, (j, a, b) in enumerate(rows[:cap], 1):
        out.append("  %2d) 咬合%.2f｜前句「%s」 → 后句「%s」" % (k, j, a[-14:], b[:14]))
    return "\n".join(out), len(rows)


def main() -> int:
    src_tag = opt("--src-tag", "")
    dst_tag = opt("--dst-tag", "")
    if not src_tag or not dst_tag:
        raise SystemExit("需要 --src-tag 与 --dst-tag")
    window = opt("--window", "680,830")
    lo_soft, hi_soft = [int(x) for x in window.split(",")]
    model = opt("--model", "qwen-flash")
    dmax = float(opt("--deficit-max", "100"))
    min_pair = int(opt("--min-pair", "3"))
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
            _blk, nmid = mid_block(t)
            if nmid >= min_pair:
                sel.append(f.name)
    print("源臂 %s：%d 篇；缺口 ≤%.0f 且中等咬合 ≥%d 对的 %d 篇将被重做（预计 %d calls）"
          % (src_tag, len(files), dmax, min_pair, len(sel), len(sel)))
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
        pairs, npair = mid_block(t)
        if npair < min_pair:
            if not dst.exists():
                shutil.copyfile(f, dst)
            continue
        try:
            out, _ = R.call(TPL_WEAVE3.format(lo_soft=lo_soft, hi_soft=hi_soft, src=t,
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
            {"weave3": True, "model": model, "deficit": round(dfc, 2), "n_mid": npair,
             "o3c_before": round(v, 2), "o3c_after": round(v2, 2)}, ensure_ascii=False, indent=1),
            encoding="utf-8")
        done += 1
    print("完成：重做 %d 篇，失败 %d 篇，共 %d calls" % (done, bad, calls))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
