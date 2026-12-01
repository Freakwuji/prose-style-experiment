# -*- coding: utf-8 -*-
"""盲测包配平审计（C11–C14，外部信源 10 §七 / 11 §一.2 指定）。

动机（有一手实测先例）：GLM 5.2 因为全程用半角引号写对白，正则没认出来，
**对话率被静默算成 0%**——看起来像「模型不写对白」，其实是字形。本项目自己的
`results/quote_glyph_audit.json` 也记过 `「」` vs `""` 的差异。判者可能靠标点就分开两份，
所以每次发包前必须机器核一遍，不能靠记性。

检查项：
  C11 引号字形：`“”` / `「」` / 直引号 `"` / 无引号
  C12 段数 + **段均长**（外部实测：模型段长是人类 1.8–2.7 倍，比段数干净）
  C13 数字字形：半角 `0-9` vs 全角 `０-９`
  C14 省略号/破折号字形与计字口径：`……`（2 字符位）vs `...`、`——` vs `—`

判定：对每一题，若某个特征上「有一份与其余两份不同类」，计一处不对称。
退出码 = 不对称处数（0 才允许发包）。

用法：python code/check_packet_symmetry.py r11 [r10 ...]
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
from metrics import paragraphs                                    # noqa: E402

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

LAB = ["甲", "乙", "丙"]
RE_ZH = re.compile(r"[\u4e00-\u9fff]")


def split_packet(text: str) -> dict[str, str]:
    """按【甲】【乙】【丙】切出三份正文。"""
    out, cur = {}, None
    for line in text.splitlines():
        m = re.fullmatch(r"【([甲乙丙])】", line.strip())
        if m:
            cur = m.group(1)
            out[cur] = []
        elif cur:
            out[cur].append(line)
    return {k: "\n".join(v).strip() for k, v in out.items()}


def profile(t: str) -> dict:
    n = max(1, len(RE_ZH.findall(t)))
    ps = paragraphs(t)
    lens = [len(RE_ZH.findall(p)) for p in ps] or [0]
    return {
        "引号": ("“”" if "“" in t else "") + ("「」" if "「" in t else "")
                + ('直"' if '"' in t else "") or "无",
        "段数": len(ps),
        "段均长": round(sum(lens) / len(lens), 1),
        "数字": ("全角" if re.search(r"[０-９]", t) else "")
                + ("半角" if re.search(r"[0-9]", t) else "") or "无",
        "省略": ("……" if "……" in t else "") + ("..." if "..." in t else "") or "无",
        "破折": ("——" if "——" in t else "") + ("单—" if re.search(r"(?<!—)—(?!—)", t) else "") or "无",
    }


def main() -> int:
    tags = sys.argv[1:] or ["r11"]
    fails = 0
    for tag in tags:
        BL = ROOT / "evals" / "blind" / tag
        kp = ROOT / "results" / "blind_keys" / f"{tag}.json"
        key = json.loads(kp.read_text(encoding="utf-8")) if kp.exists() else {}
        print("=" * 96)
        print(f"包 {tag}｜{BL}")
        print("=" * 96)
        for q in sorted(BL.glob("q0*.txt")):
            parts = split_packet(q.read_text(encoding="utf-8", errors="replace"))
            if len(parts) < 2:
                continue
            prof = {k: profile(v) for k, v in parts.items()}
            names = key.get(q.stem, {}).get("labels", {})
            hdr = "  ".join(f"{k}({names.get(k, '?')})" for k in prof)
            print(f"\n{q.stem}  {hdr}")
            for f in ("引号", "段数", "段均长", "数字", "省略", "破折"):
                vals = {k: prof[k][f] for k in prof}
                uniq = set(vals.values())
                flag = ""
                if f in ("段数", "段均长"):
                    nums = sorted(vals.values())
                    if nums and (nums[-1] > 0 and nums[0] / nums[-1] < 0.5 or nums[-1] / max(nums[0], 1) > 3):
                        flag = " ⚠ 差 2 倍以上"
                        fails += 1
                elif len(uniq) > 1:
                    # 只有一份与其余不同 → 可用来分开它
                    common = max(uniq, key=lambda u: list(vals.values()).count(u))
                    odd = [k for k, v in vals.items() if v != common]
                    if len(odd) == 1:
                        flag = f" ⚠ {odd[0]} 单独不同（{vals[odd[0]]} vs 其余 {common}）"
                        fails += 1
                print(f"  {f:<5}" + "  ".join(f"{str(vals[k]):>12}" for k in prof) + flag)
    print(f"\n不对称处合计 {fails}（0 才允许发包）")
    return min(fails, 99)


if __name__ == "__main__":
    sys.exit(main())
