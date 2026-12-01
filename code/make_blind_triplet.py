# -*- coding: utf-8 -*-
"""R11 三选一 + 全机控制题：测「判者能否认出已出版原件」。

为什么换判据（`plans/16` §七）：配对偏好连续三轮 6/12（p≈1）无法解读——
可能是干预无效，也可能是 4 场景 × 人类参照这个设计本身到顶。三选一把问题换成
「这一份能不能被识破」，且**每题自带一个原作者锚点**，不依赖跨场景可比性。

设计：
  · 真题 q01–q04：同一场景三份 = [原件（已出版段落）, H 臂 rep1, G 臂]。
  · 控制题 q05–q06：同一场景三份**全是机器**（H rep2 / E / D），三份中**没有原作**。
    控制题用来查判者是否在制造答案：若判者仍以高一致度选中某一份，说明他用的不是"原作线索"。
  · 两种题用**同一句提问**（"哪一份最像是已出版的原作"），判者无法分辨哪题是控制题。
  · 位置随机（固定种子）；答案键写到 `results/blind_keys/<tag>.json`，不在题目目录。

用法：python code/make_blind_triplet.py [tag]
产出：evals/blind/<tag>/q01..q06.txt ＋ results/blind_keys/<tag>.json
"""
from __future__ import annotations

import json
import random
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "code"))

from metrics import n_chars                                    # noqa: E402
from make_r6_batch import SRC_DIR, clean                       # noqa: E402

RES = ROOT / "results"
LABELS = ["甲", "乙", "丙"]
SEED = 20261211
TAG = sys.argv[1] if len(sys.argv) > 1 else "r11"
OUT = ROOT / "evals" / "blind" / TAG
KEYDIR = RES / "blind_keys"

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

INSTR = [
    "以下三份是同一场景的三个版本：**其中一份是已出版小说的原文，另两份是仿照它写的**。",
    "请指出：**哪一份最像是那份已出版的原作**？只回答一个字：甲 / 乙 / 丙。",
    "",
    "判定纪律：",
    "· 只比较文体：句法长短与长短搭配、段落长度与节奏、用词（尤其虚词与语气）、叙事视角、",
    "  对话写法、标点习惯、句尾是否成串以意象或判断收束。",
    "· 不要因为错字、断行、标点异常而选边（已出版的原文来自扫描件，本身有错字；",
    "  这一步是扫描噪声，不是文体证据）。",
    "· 不得以「我认出这是某作品/某作家」为依据。",
    "",
]


def rd(p: Path) -> str:
    return clean(p.read_text(encoding="utf-8", errors="replace"))


def main() -> int:
    rng = random.Random(SEED)
    h1 = {s: rd(RES / "samples_r11" / f"{s}h_r1.md") for s in ("s1", "s2", "s3", "s4")}
    h2 = {s: rd(RES / "samples_r11" / f"{s}h_r2.md") for s in ("s1", "s2", "s3", "s4")}
    g = {s: rd(RES / "samples_r9" / f"{s}g.md") for s in ("s1", "s2", "s3", "s4")}
    e = {s: rd(RES / "samples_r7" / f"{s}e.md") for s in ("s1", "s2", "s3", "s4")}
    d = {s: rd(RES / "samples_r6" / f"{s}d.md") for s in ("s1", "s2", "s3", "s4")}
    human = {s: rd(SRC_DIR / f"{s}.txt") for s in ("s1", "s2", "s3", "s4")}

    OUT.mkdir(parents=True, exist_ok=True)
    KEYDIR.mkdir(parents=True, exist_ok=True)
    key, q = {}, 0

    def emit(sid: str, opts: list[tuple[str, str]], control: bool) -> None:
        nonlocal q
        q += 1
        order = opts[:]
        rng.shuffle(order)
        lines = INSTR[:]
        for lab, (name, text) in zip(LABELS, order):
            lines += [f"【{lab}】", text, ""]
        (OUT / f"q{q:02d}.txt").write_text("\n".join(lines), encoding="utf-8")
        key[f"q{q:02d}"] = {
            "scene": sid, "control": control,
            "original_label": None if control else LABELS[[n for n, _ in order].index("原件")],
            "labels": {lab: n for lab, (n, _) in zip(LABELS, order)},
            "chars": {n: n_chars(t) for n, t in order},
        }

    for sid in ("s1", "s2", "s3", "s4"):
        emit(sid, [("原件", human[sid]), ("H_rep1", h1[sid]), ("G", g[sid])], False)
    for sid in ("s1", "s4"):
        emit(sid, [("H_rep2", h2[sid]), ("E", e[sid]), ("D", d[sid])], True)

    (KEYDIR / f"{TAG}.json").write_text(json.dumps(key, ensure_ascii=False, indent=1),
                                       encoding="utf-8")
    print(f"6 题（4 真 + 2 全机控制）→ {OUT}；键 → {KEYDIR / (TAG + '.json')}")
    for k, v in key.items():
        tag = "控制(无原件)" if v["control"] else f"原件在 {v['original_label']}"
        print(f"  {k} 场景 {v['scene']} [{tag}] 位置 {v['labels']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
