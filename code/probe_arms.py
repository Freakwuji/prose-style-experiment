# -*- coding: utf-8 -*-
"""给所有臂算"修饰密度"相关指标，用来把判者的偏好映射到可计算的量上。

只算四根便宜且解释性强的轴（严格按 per-1000 字归一）：
  sim  明喻词（像/仿佛/宛如/如同/似的/犹如/宛如/恍如）每千字
  adj  形容词/修饰语代理：叠字修饰（AA式）+「的」前 2-4 字修饰语 每千字
  de   「的」每千字
  para 段均长（非空白字数 / 段数）

用法：python code/probe_arms.py
"""
from __future__ import annotations

import re
import statistics as st
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RES = ROOT / "results"
sys.path.insert(0, str(ROOT / "code"))

from make_r6_batch import SRC_DIR, clean  # noqa: E402

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

SIM = re.compile(r"像|仿佛|宛如|如同|似的|犹如|恍如|好似")
AA = re.compile(r"([\u4e00-\u9fa5])\1")


def feats(text: str) -> dict[str, float]:
    t = re.sub(r"\s", "", text)
    n = len(t) or 1
    paras = [p for p in re.split(r"\n\s*\n|\n", text) if len(re.sub(r"\s", "", p)) >= 15]
    return {
        "sim": len(SIM.findall(t)) * 1000 / n,
        "aa": len(AA.findall(t)) * 1000 / n,
        "de": t.count("的") * 1000 / n,
        "para": (n / len(paras)) if paras else 0.0,
        "chars": n,
        "paras": len(paras),
    }


def arm_files(batch: str, arm: str) -> list[Path]:
    return sorted((RES / f"samples_{batch}").glob(f"s*{arm}*.md"))


def main() -> int:
    print(f"{'臂':<16}{'sim':>7}{'aa':>7}{'de':>7}{'段均长':>8}{'字数':>7}{'段数':>6}")
    rows = []
    for sid in ("s1", "s2", "s3", "s4"):
        f = feats(clean((SRC_DIR / f"{sid}.txt").read_text(encoding="utf-8", errors="replace")))
        rows.append(("人类 " + sid, f, False))
    for batch, arm in (("r7", "e"), ("r14", "m1"), ("r14", "m2"), ("r16", "m3"),
                       ("r17", "m4"), ("r18", "m5"), ("r15", "p0")):
        fs = [feats(p.read_text(encoding="utf-8", errors="replace")) for p in arm_files(batch, arm)]
        if fs:
            rows.append((f"{arm.upper()} @{batch}", {k: st.mean(x[k] for x in fs) for k in fs[0]}, True))
    for name, f, _ in rows:
        print(f"{name:<16}{f['sim']:>7.2f}{f['aa']:>7.2f}{f['de']:>7.2f}"
              f"{f['para']:>8.1f}{f['chars']:>7.0f}{f['paras']:>6.0f}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
