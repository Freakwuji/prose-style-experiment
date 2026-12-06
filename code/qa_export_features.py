# -*- coding: utf-8 -*-
"""导出每篇的规范特征，使全部 A 线数字可**脱离语料**复核（只读源语料，写一个 JSON）。

为什么需要：`results/pool_n19/a_*` 的生成正文**不在 git 里**（全仓 138 项未跟踪，属既有惯例）。
后果是克隆仓库后无法重算任何中位数/率/自助 CI/MDE —— 结论变成不可复核的数字。
本脚本把"最小充分统计量"落成一个 JSON：每臂每篇的九个规范轴 + 每臂的 fill/skel/scene。

九个轴（与 `qa_metrics` 完全一致）：len, Bc, C, C2, C3, O3, O3c, S1, ci

用法：
  python -X utf8 code/qa_export_features.py            # 写 results/qa_arm_features.json
  python -X utf8 code/qa_export_features.py --dry      # 只报规模，不写盘

复核方拿到 JSON 后即可重算：中位数、门%/干净%/严格%、Wilson 区间、
自助 CI（`qa_rate_diff.py` 的 4000 次重抽，SEED=20261205）与 MDE。
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import qa_metrics as Q  # noqa: E402

FIELDS = ["len", "Bc", "C", "C2", "C3", "O3", "O3c", "S1", "ci"]


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry", action="store_true")
    ap.add_argument("--out", default="qa_arm_features.json")
    a = ap.parse_args()

    out: dict = {
        "schema": "qa_arm_features/1",
        "note": "每臂每篇的九个规范轴；配合 code/qa_metrics.py 的字段定义与代码即可脱离语料复核",
        "fields": FIELDS,
        "arms": {},
    }
    # 规范口径常量，一并落盘，避免复核方猜
    out["canon"] = {
        "gate_len": [600, 900],
        "H_O3c": 55.9,
        "band_o3c": [round(0.7 * 55.9, 2), round(1.4 * 55.9, 2)],
        "human_clean_pct": 76.7,
        "human_strict_pct": 42.6,
        "boot_seed": 20261205,
        "mde_k": 2.8,
    }

    total_docs = 0
    for d in sorted(Q.BASE.glob("a_*")):
        if not d.is_dir():
            continue
        try:
            feats = Q.load(d.name)
        except Exception as e:  # 坏臂不影响其它臂
            print("  跳过 %s：%s" % (d.name, e))
            continue
        if not feats:
            continue
        # meta 逐字保留（tag 会骗人，这是本项目的老教训）
        meta = {}
        p = next(d.glob("*.meta.json"), None)
        if p:
            try:
                j = json.loads(p.read_text(encoding="utf-8-sig"))
                meta = {k: j.get(k) for k in ("fill", "skel", "scene", "n", "head") if k in j}
            except Exception:
                pass
        # scene **只能从文件名取**（meta 里没有 scene 字段）。
        # 这条是我自己踩过的坑：按 (fill, skel) 分组会把不同场景混在一起，
        # 算出来的"批间极差 22.4pp"其实是场景差异，不是窗口漂移。
        scenes = sorted({
            int(m.group(1))
            for f in d.glob("s*c*.md")
            if (m := re.match(r"s(\d+)c", f.name))
        })
        meta["scene_file"] = scenes[0] if len(scenes) == 1 else (scenes or None)
        out["arms"][d.name] = {
            "meta": meta,
            "rows": [[f[k] for k in FIELDS] for f in feats],
        }
        total_docs += len(feats)

    print("臂数 %d ／ 篇数 %d" % (len(out["arms"]), total_docs))
    if a.dry:
        print("（--dry：不写盘）")
        return 0

    path = ROOT / "results" / a.out
    path.write_text(json.dumps(out, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    print("落盘：%s（%.2f MB）" % (path.relative_to(ROOT), path.stat().st_size / 1048576))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
