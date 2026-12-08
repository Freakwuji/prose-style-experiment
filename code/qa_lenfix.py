# -*- coding: utf-8 -*-
"""`plans/555`：**定点修长度**——只把"出了长度门"的稿子补齐/删到窗口内，其余一字不动。

为什么需要（0 calls 实测，`a_qwf_chain_q4_s3`）：
  · 长度门 **72.5%**（87/120）：**太短 14 篇**（496–593，两篇被压成 112/197）、**太长 19 篇**（910–1792）；
  · 干净稿 70.8%、严格率 63.3%，而**干净稿里在带的有 76/85 = 89.4%**
  ⇒ **闸门的瓶颈就是长度**，`C3` 与 `O3c` 已基本对齐。

策略：
  · `汉字数 < 600` ⇒ 用 `TPL`（补写：只加动作/环境/物件/对话，不改情节语气）；
  · `汉字数 > 900` ⇒ 用 `TPL_TRIM`（只删减，不添加）；
  · 其余原样复制。

用法：
  python -X utf8 code/qa_lenfix.py --src-tag a_qwf_chain_q4_s3 --dst-tag a_qwf_lenfix_q4_s3 \
      --scene 3 --window "680,830" --model qwen-flash
"""
from __future__ import annotations

import json
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import cue_detect as CD            # noqa: E402
import gen_pool_n19 as G           # noqa: E402
import qa_gen_activity as A        # noqa: E402
import qa_rewrite_gen as R         # noqa: E402

BASE = ROOT / "results" / "pool_n19"
GATE = (600, 900)


def opt(name: str, default: str) -> str:
    if name in sys.argv:
        return sys.argv[sys.argv.index(name) + 1]
    for a in sys.argv:
        if a.startswith(name + "="):
            return a.split("=", 1)[1]
    return default


def main() -> int:
    src_tag = opt("--src-tag", "a_qwf_chain_q4_s3")
    dst_tag = opt("--dst-tag", "a_qwf_lenfix_q4_s3")
    window = opt("--window", "680,830")
    lo_soft, hi_soft = [int(x) for x in window.split(",")]
    model = opt("--model", "qwen-flash")

    src_dir, dst_dir = BASE / src_tag, BASE / dst_tag
    files = sorted(src_dir.glob("s*c*.md"))
    if not files:
        raise SystemExit("源臂没有稿子：%s" % src_dir)

    todo, short, long_ = [], [], []
    for f in files:
        t = f.read_text(encoding="utf-8-sig").strip()
        cjk = G.CJK(t)
        if cjk < GATE[0]:
            short.append(f.name)
            todo.append((f, t, "short", cjk))
        elif cjk > GATE[1]:
            long_.append(f.name)
            todo.append((f, t, "long", cjk))
    print("源臂 %s：%d 篇；太短 %d 篇、太长 %d 篇 ⇒ 预计 %d calls"
          % (src_tag, len(files), len(short), len(long_), len(todo)))
    if "--dry" in sys.argv:
        print("短：", " ".join(short))
        print("长：", " ".join(long_))
        return 0

    A._lock_activity()                       # noqa: SLF001
    R.MODEL_NAME = model
    print("路由检查：%s；模型：%s" % (R.P.route(), model))
    dst_dir.mkdir(parents=True, exist_ok=True)

    done, calls, bad = 0, 0, 0
    sel = {f.name: (t, k, c) for f, t, k, c in todo}
    for f in files:
        name = f.name
        dst = dst_dir / name
        if name not in sel:
            if not dst.exists():
                shutil.copyfile(f, dst)
            continue
        if dst.exists() and (dst_dir / (name + ".meta.json")).exists():
            continue
        t, kind, cjk = sel[name]
        tpl = R.TPL if kind == "short" else R.TPL_TRIM
        try:
            out, _ = R.call(tpl.format(lo_soft=lo_soft, hi_soft=hi_soft, src=t))
            calls += 1
        except SystemExit as e:
            print("  失败 %s：%s" % (name, e))
            bad += 1
            if dst.exists():
                dst.unlink()
            continue
        dst.write_text(out, encoding="utf-8")
        c2 = G.CJK(out)
        print("  %-11s %s 字 %4d → %4d ｜C3 %d → %d"
              % (name, kind, cjk, c2, CD.cue_c3(t)[0], CD.cue_c3(out)[0]))
        (dst_dir / (name + ".meta.json")).write_text(json.dumps(
            {"lenfix": kind, "model": model, "cjk_before": cjk, "cjk_after": c2},
            ensure_ascii=False, indent=1), encoding="utf-8")
        done += 1
    print("完成：修长度 %d 篇，失败 %d 篇，共 %d calls" % (done, bad, calls))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
