# -*- coding: utf-8 -*-
"""`plans/545`：**逐稿条件化**的两遍——只对"出了带"的稿子补做 `weave`→`c3list`，其余原样保留。

为什么需要（`A134`）：`weave` 的收益与「上一遍造成的出带篇数」成正比；
无出带篇的源上它会净亏（`deepseek` 51.7→46.7）。⇒ 那就**不要整批 weave**，只对出带那些稿子做。

流程：
  1. 读源臂（默认 `a_qwf_c3list_q4_s3`）全部稿子，用 `BS.feat` 算 `O3c`；
  2. `O3c < LO` 的稿子：`weave` → `c3list` 两遍（各 1 call）；`O3c > HI` 的稿子：默认不动（`--fix-hi` 可开关，默认关）；
  3. 其余原样复制；
  4. 输出到目的臂 → 可用既有 `qa_model_swap.py` / `qa_rew_arm_eval.py` 与源臂逐篇配对比较。

用法：
  python -X utf8 code/qa_cond2.py --src-tag a_qwf_c3list_q4_s3 --dst-tag a_qwf_cond2_q4_s3 \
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
import qa_gen_activity as A        # noqa: E402
import qa_rewrite_gen as R         # noqa: E402

BASE = ROOT / "results" / "pool_n19"
LO = 39.13      # `band_twoside.py` 的 `0.7H`（两边界）
HI = 78.26      # `1.4H`


def opt(name: str, default: str) -> str:
    if name in sys.argv:
        return sys.argv[sys.argv.index(name) + 1]
    for a in sys.argv:
        if a.startswith(name + "="):
            return a.split("=", 1)[1]
    return default


def flag(name: str) -> bool:
    return name in sys.argv


def o3c(t: str) -> float:
    return BS.feat(t)["O3c"]


def main() -> int:
    src_tag = opt("--src-tag", "a_qwf_c3list_q4_s3")
    dst_tag = opt("--dst-tag", "a_qwf_cond2_q4_s3")
    window = opt("--window", "650,800")
    lo_soft, hi_soft = [int(x) for x in window.split(",")]
    model = opt("--model", "qwen-flash")
    fix_hi = flag("--fix-hi")
    dry = flag("--dry")

    src_dir = BASE / src_tag
    dst_dir = BASE / dst_tag
    todo = sorted(src_dir.glob("s*c*.md"))
    if not todo:
        raise SystemExit("源臂没有稿子：%s" % src_dir)

    rows, need_lo, need_hi = [], [], []
    for f in todo:
        t = f.read_text(encoding="utf-8-sig").strip()
        v = o3c(t)
        rows.append((f, t, v))
        if v < LO:
            need_lo.append(f.name)
        elif v > HI:
            need_hi.append(f.name)
    print("源臂 %s：%d 篇；带下 %d 篇、带上 %d 篇、带内 %d 篇"
          % (src_tag, len(rows), len(need_lo), len(need_hi), len(rows) - len(need_lo) - len(need_hi)))
    print("预计 calls：%d（带下各 2 次；带上%s）"
          % (2 * len(need_lo) + (2 * len(need_hi) if fix_hi else 0),
             "各 2 次" if fix_hi else "不动"))
    if dry:
        print("带下名单：", " ".join(need_lo))
        return 0

    A._lock_activity()                       # noqa: SLF001
    R.MODEL_NAME = model
    print("路由检查：%s；模型：%s" % (R.P.route(), model))
    dst_dir.mkdir(parents=True, exist_ok=True)

    fixed, calls, bad = 0, 0, 0
    for f, t, v in rows:
        name = f.name
        dst = dst_dir / name
        want = (name in need_lo) or (fix_hi and name in need_hi)
        if not want or dst.exists():
            if not dst.exists():
                shutil.copyfile(f, dst)
            continue
        out = t
        tag = "lo" if name in need_lo else "hi"
        try:
            if tag == "lo":
                p1 = R.TPL_WEAVE.format(lo_soft=lo_soft, hi_soft=hi_soft, src=out,
                                        seams=R.weave_block(out))
                out, _ = R.call(p1)
                calls += 1
            p2 = R.TPL_C3LIST.format(lo_soft=lo_soft, hi_soft=hi_soft, src=out,
                                     seams=R.seam_block(out), n_seam=R.CD.cue_c3(out)[0])
            out, _ = R.call(p2)
            calls += 1
        except SystemExit as e:
            print("  失败 %s：%s" % (name, e))
            bad += 1
            if dst.exists():              # 失败不留残件，便于下次重试
                dst.unlink()
            continue
        dst.write_text(out, encoding="utf-8")
        v2 = o3c(out)
        print("  %-10s %s O3c %5.1f → %5.1f  字 %4d → %4d"
              % (name, tag, v, v2, R.CJK(t), R.CJK(out)))
        fixed += 1
        (dst_dir / (name + ".meta.json")).write_text(json.dumps(
            {"cond_two_pass": True, "tag": tag, "model": model, "window": [lo_soft, hi_soft],
             "o3c_before": round(v, 2), "o3c_after": round(v2, 2)}, ensure_ascii=False, indent=1),
            encoding="utf-8")
    print("完成：条件重做 %d 篇，失败 %d 篇，共 %d calls；其余原样复制" % (fixed, bad, calls))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
