"""换基座模型的批量生成包装器（**不改** `gen_pool_n19.py`，只导入后覆盖其模块级 `MODEL`）。

用法：
  python -u -X utf8 code/qq_gen_model.py <tag> <skel> <fill> <n> <seed0> <model> [scenes]

说明：
- `gen_pool_n19.one()` 内部用模块级 `MODEL` 组装请求，并从同一全局写 sidecar ⇒ 覆盖后两处一致；
- 路由仍由凭据/`qq_keyguard` 决定（活动 key），本脚本不读任何官方 key。
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))

import gen_pool_n19 as gp  # noqa: E402


def main(argv: list[str]) -> int:
    if len(argv) < 6:
        print(__doc__)
        return 2
    tag, skel, fill, n, seed0, model = argv[0], argv[1], argv[2], int(argv[3]), int(argv[4]), argv[5]
    scenes = [int(s) for s in (argv[6] if len(argv) > 6 else "1").split(",") if s.strip()]
    if skel not in gp.SKEL:
        print("未知骨架 %s（可选 %s）" % (skel, ",".join(gp.SKEL)))
        return 2
    old = gp.MODEL
    gp.MODEL = model
    print("模型覆盖：%s → %s（skel=%s fill=%s scenes=%s）" % (old, model, skel, fill, scenes))
    try:
        return gp.gen(tag, skel, fill, scenes, n, workers=2, seed0=seed0)
    finally:
        gp.MODEL = old


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
