# -*- coding: utf-8 -*-
"""R4 组合配方四臂（预注册见 plans/13 §R4）。

场景 s3 同时具备「有人说话」和「一个人干活」，否则对白块与方差块无法同时成立。
四臂各 4 份：
  A3 底座（v4.1 原样）
  B4 底座 + R2 方差块（只改句法）
  C4 底座 + R1 对白块 v2（只改话语量）
  D4 底座 + 两块都要（组合）

用法：python code/make_r4_batch.py
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
from make_r1_batch import BASE as BASE_R1, SCENE as SCENE_R1        # noqa: E402
from make_r2_batch import VAR_V2                                    # noqa: E402
from make_r1c_batch import DLG2                                     # noqa: E402

OUT = ROOT / "results" / "prompts_r4"
N = 4

SCENE3 = """一座环日轨道上的中继站，一名值守人员在上面值守了三个月。
他跟地面通了一次话，讲站上姿态数据对不上的事；通话之外的时间是他一个人过的，
他一个人穿舱外服出去看那个部件，一个人在站里把那组数据重算了一遍。
不出现地球上的场景。"""

BASE3 = BASE_R1.replace(SCENE_R1, SCENE3)

ARMS = {"A": BASE3, "B": BASE3 + VAR_V2, "C": BASE3 + DLG2, "D": BASE3 + VAR_V2 + DLG2}

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    meta = {}
    for arm, text in ARMS.items():
        for i in range(1, N + 1):
            stem = f"{arm.lower()}{i}"
            (OUT / f"{stem}.txt").write_text(text, encoding="utf-8")
            meta[stem] = {"arm": arm, "scene": "s3", "rep": i}
    (OUT / "_meta.json").write_text(json.dumps(meta, ensure_ascii=False, indent=1),
                                    encoding="utf-8")
    print(f"四臂 × {N} = {len(meta)} 份 → {OUT}")
    for a, t in ARMS.items():
        print(f"  {a} 臂 {len(t)} 字")
    return 0


if __name__ == "__main__":
    sys.exit(main())
