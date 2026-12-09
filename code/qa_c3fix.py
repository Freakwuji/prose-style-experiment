# -*- coding: utf-8 -*-
"""`plans/557`：**补最后一遍 `C3` 定点修**——只改"还有词语顶针"的稿子（`C3 > 0`）。

为什么（0 calls 实测）：`a_qwf_lenfix_q4_s3` 干净稿 83.3%、`C3` **6.7%**，其中 **8 篇** `C3 > 0`：
`s3c104 s3c110 s3c135 s3c155 s3c162 s3c177 s3c192 s3c196`
——它们是 `lenfix` 整篇改写的副产物（`A129`：整篇改写会重新造接缝）。

策略：对这些稿子再跑一次 `TPL_C3LIST`（把顶针逐条列出、要求换掉尾部重复），其余原样复制。
放在链条**最末**，符合 `A131`（`C3` 修复必须最后做）。

用法：
  python -X utf8 code/qa_c3fix.py --src-tag a_qwf_lenfix_q4_s3 --dst-tag a_qwf_chain3_q4_s3 \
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


def opt(name: str, default: str) -> str:
    if name in sys.argv:
        return sys.argv[sys.argv.index(name) + 1]
    for a in sys.argv:
        if a.startswith(name + "="):
            return a.split("=", 1)[1]
    return default


def main() -> int:
    src_tag = opt("--src-tag", "a_qwf_lenfix_q4_s3")
    dst_tag = opt("--dst-tag", "a_qwf_chain3_q4_s3")
    window = opt("--window", "680,830")
    lo_soft, hi_soft = [int(x) for x in window.split(",")]
    max_del = int(opt("--max-del", "40"))     # 护栏（`plans/757`）：输出比原稿少 >max_del 汉字即拒收
    model = opt("--model", "qwen-flash")

    src_dir, dst_dir = BASE / src_tag, BASE / dst_tag
    files = sorted(src_dir.glob("s*c*.md"))
    if not files:
        raise SystemExit("源臂没有稿子：%s" % src_dir)

    todo = []
    for f in files:
        t = f.read_text(encoding="utf-8-sig").strip()
        n, _den, _ex = CD.cue_c3(t)
        if n > 0:
            todo.append((f, t, n))
    print("源臂 %s：%d 篇；`C3 > 0` 的 %d 篇将被再修一遍（预计 %d calls）"
          % (src_tag, len(files), len(todo), len(todo)))
    if "--dry" in sys.argv:
        print("名单：", " ".join(f.name for f, _t, _n in todo))
        return 0

    A._lock_activity()                       # noqa: SLF001
    R.MODEL_NAME = model
    print("路由检查：%s；模型：%s" % (R.P.route(), model))
    dst_dir.mkdir(parents=True, exist_ok=True)

    sel = {f.name: (t, n) for f, t, n in todo}
    done, calls, bad = 0, 0, 0
    for f in files:
        name = f.name
        dst = dst_dir / name
        if name not in sel:
            if not dst.exists():
                shutil.copyfile(f, dst)
            continue
        if dst.exists() and (dst_dir / (name + ".meta.json")).exists():
            continue
        t, n0 = sel[name]
        seams = R.seam_block(t)
        try:
            out, _ = R.call(R.TPL_C3LIST.format(lo_soft=lo_soft, hi_soft=hi_soft,
                                                src=t, seams=seams, n_seam=n0))
            calls += 1
        except SystemExit as e:
            print("  失败 %s：%s" % (name, e))
            bad += 1
            if dst.exists():
                dst.unlink()
            continue
        dst.write_text(out, encoding="utf-8")
        n2 = CD.cue_c3(out)[0]
        n_out, n_in = G.CJK(out), G.CJK(t)
        if n_out < n_in - max_del:                      # 护栏：删字超限 ⇒ 回滚原稿（`plans/757`）
            dst.write_text(t, encoding="utf-8")
            print("  %-11s **拒收**（字 %4d → %4d，删 %d > %d）｜保留原稿 ｜C3 仍 %d"
                  % (name, n_in, n_out, n_in - n_out, max_del, n0))
            (dst_dir / (name + ".meta.json")).write_text(json.dumps(
                {"c3fix": False, "rejected": True, "reason": "max_del", "max_del": max_del,
                 "n_in": n_in, "n_out": n_out, "c3": n0},
                ensure_ascii=False, indent=1), encoding="utf-8")
            done += 1
            continue
        print("  %-11s C3 %d → %d ｜字 %4d → %4d" % (name, n0, n2, n_in, n_out))
        (dst_dir / (name + ".meta.json")).write_text(json.dumps(
            {"c3fix": True, "model": model, "c3_before": n0, "c3_after": n2},
            ensure_ascii=False, indent=1), encoding="utf-8")
        done += 1
    print("完成：补修 %d 篇，失败 %d 篇，共 %d calls" % (done, bad, calls))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
