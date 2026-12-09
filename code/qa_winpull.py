# -*- coding: utf-8 -*-
"""`plans/712`：**窗口拉入器**——把落在 764–809 之外的稿子改写拉进窗。

与 `qa_lenfix.py` 的区别：lenfix 只在**护栏**（<600 / >900）外触发；
本工具在**人窗**（默认 764–809）外就触发，用于把"分布中心"对准人类。

用法：
  python -X utf8 code/qa_winpull.py --src-tag a_pairglue --dst-tag a_pairglue_wp --window 764,809 --dry
  python -X utf8 code/qa_winpull.py --src-tag a_pairglue --dst-tag a_pairglue_wp --window 764,809
"""
from __future__ import annotations

import json
import os
import shutil
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import cue_detect as CD           # noqa: E402
import gen_pool_n19 as G          # noqa: E402
import qa_gen_activity as A       # noqa: E402
import qa_rewrite_gen as R        # noqa: E402

BASE = os.path.join(ROOT, "results", "pool_n19")


def opt(name: str, default: str) -> str:
    if name in sys.argv:
        return sys.argv[sys.argv.index(name) + 1]
    for a in sys.argv:
        if a.startswith(name + "="):
            return a.split("=", 1)[1]
    return default


def main() -> int:
    src_tag = opt("--src-tag", "a_pairglue")
    dst_tag = opt("--dst-tag", "a_pairglue_wp")
    win = opt("--window", "764,809")
    model = opt("--model", "qwen-flash")
    wlo, whi = [int(x) for x in win.split(",")]
    mid = (wlo + whi) // 2
    lo_soft, hi_soft = mid - 20, mid + 20
    src_dir, dst_dir = os.path.join(BASE, src_tag), os.path.join(BASE, dst_tag)
    files = sorted(f for f in os.listdir(src_dir) if f.startswith("s") and ".md" in f and f.endswith(".md"))
    if not files:
        raise SystemExit("源臂没有稿子：%s" % src_dir)
    todo, inside, short, long_ = [], [], [], []
    for f in files:
        t = open(os.path.join(src_dir, f), encoding="utf-8-sig").read().strip()
        cjk = G.CJK(t)
        if cjk < wlo:
            short.append(f)
            todo.append((f, t, "short", cjk))
        elif cjk > whi:
            long_.append(f)
            todo.append((f, t, "long", cjk))
        else:
            inside.append(f)
    print("源臂 %s：%d 篇；窗内 %d、太短 %d、太长 %d → 预计 %d calls（目标带 %d–%d）"
          % (src_tag, len(files), len(inside), len(short), len(long_), len(todo), lo_soft, hi_soft))
    if "--dry" in sys.argv:
        print("短：", " ".join(short))
        print("长：", " ".join(long_))
        return 0

    A._lock_activity()                        # noqa: SLF001
    R.MODEL_NAME = model
    print("路由检查：%s；模型：%s" % (R.P.route(), model))
    os.makedirs(dst_dir, exist_ok=True)

    sel = {f: (t, k, c) for f, t, k, c in todo}
    done, calls, bad, still = 0, 0, 0, []
    for f in files:
        dst = os.path.join(dst_dir, f)
        if f not in sel:
            if not os.path.exists(dst):
                shutil.copyfile(os.path.join(src_dir, f), dst)
            continue
        if os.path.exists(dst) and os.path.exists(dst + ".meta.json"):
            continue
        t, kind, cjk = sel[f]
        tpl = R.TPL if kind == "short" else R.TPL_TRIM
        try:
            out, _ = R.call(tpl.format(lo=lo_soft, hi=hi_soft, src=t))
            calls += 1
        except SystemExit as e:
            print("  失败 %s：%s" % (f, e))
            bad += 1
            if os.path.exists(dst):
                os.unlink(dst)
            continue
        with open(dst, "w", encoding="utf-8") as fh:
            fh.write(out)
        c2 = G.CJK(out)
        ok = wlo <= c2 <= whi
        if not ok:
            still.append((f, c2))
        print("  %-11s %s 字 %4d → %4d ｜C3 %d → %d%s"
              % (f, kind, cjk, c2, CD.cue_c3(t)[0], CD.cue_c3(out)[0], "" if ok else "  ← 仍在窗外"))
        with open(dst + ".meta.json", "w", encoding="utf-8") as fh:
            json.dump({"winpull": kind, "model": model, "cjk_before": cjk, "cjk_after": c2},
                      fh, ensure_ascii=False, indent=1)
        done += 1
    print("完成：拉入 %d 篇，失败 %d 篇，共 %d calls；仍窗外 %d 篇 %s"
          % (done, bad, calls, len(still), " ".join("%s(%d)" % x for x in still)))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
