"""温度杠杆生成器（**不改** `gen_pool_n19.py`，只导入后覆盖其模块级 `TEMP`）。

用法：
  python -u -X utf8 code/qq_gen_temp.py <tag> <skel> <fill> <n> <seed0> <model> <temp> [scenes]

依据：`TEMP=0.85`（`gen_r102.py` L35），且 `seed` **从未进入请求体**（`gen_pool_n19.py` L56–60），
⇒ 同 tag 的每篇都是"同一提示 + 温度 0.85"的纯采样 ⇒ 色散（5.1–5.6）就是采样噪声。

若色散真由温度驱动，降 TEMP 应当把它压向人类带 [0.927, 4.038]（`plans/392`）。
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))

import gen_pool_n19 as gp  # noqa: E402


def main(argv: list[str]) -> int:
    if len(argv) < 7:
        print(__doc__)
        return 2
    tag, skel, fill = argv[0], argv[1], argv[2]
    n, seed0, model = int(argv[3]), int(argv[4]), argv[5]
    temp = float(argv[6])
    scenes = [int(s) for s in (argv[7] if len(argv) > 7 else "1").split(",") if s.strip()]
    if skel not in gp.SKEL:
        print("未知骨架 %s（可选 %s）" % (skel, ",".join(gp.SKEL)))
        return 2
    old_m, old_t = gp.MODEL, gp.TEMP
    gp.MODEL = model
    gp.TEMP = temp
    print("覆盖：MODEL %s → %s ｜ TEMP %s → %s（skel=%s fill=%s scenes=%s n=%d）"
          % (old_m, model, old_t, temp, skel, fill, scenes, n))
    try:
        return gp.gen(tag, skel, fill, scenes, n, workers=2, seed0=seed0)
    finally:
        gp.MODEL, gp.TEMP = old_m, old_t


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
