"""人类侧结构指标：对话占比 / 句数 / 段数（765 字窗口，与机器可比）。

机器侧（`results/qq_form.json`）：对话 6.5–8.3%、句数 35–39、段数 9.4–10.4。
人类侧是多少？——这是"提示词要求 12–18%、实际只做 7%"这个缺口的关键参照。
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "results" / "qq_human_form.json"
CJK = re.compile(r"[\u4e00-\u9fff]")
SENT_END = re.compile(r"[。！？]+")
QUOTE = re.compile(r"[「『“\"]([^」』”\"]{1,400})[」』”\"]")
SRC = ROOT / "作品"


def read(p: Path) -> str:
    for enc in ("utf-8", "utf-8-sig", "gb18030", "utf-16"):
        try:
            return p.read_text(encoding=enc)
        except Exception:  # noqa: BLE001
            continue
    return ""


def stats(t: str) -> dict:
    m = list(CJK.finditer(t))
    if len(m) < 765:
        return {}
    head = t[: m[764].end()]
    k = head.rfind("。")
    if k > int(len(head) * 0.8):
        head = head[: k + 1]
    cjk = len(CJK.findall(head))
    sents = [s for s in SENT_END.split(head) if CJK.search(s)]
    paras = [p for p in head.split("\n") if CJK.search(p)]
    dial = sum(len(CJK.findall(q)) for q in QUOTE.findall(head))
    return dict(cjk=cjk, sents=len(sents), paras=len(paras),
                dial=100.0 * dial / max(cjk, 1))


def main() -> int:
    files = [p for p in SRC.rglob("*.txt") if p.is_file()]
    pick = [p for p in files if re.search(r"何夕|王晋康|韩松", str(p))]
    print("人类作者文件：%d 个" % len(pick))
    rows, per = [], {}
    for p in pick:
        t = read(p)
        st = stats(t)
        if not st:
            continue
        rows.append(st)
        per[p.name] = st
        print("  %-40s 汉字%5d  句%3d  段%2d  对话%5.1f%%"
              % (p.name[:40], st["cjk"], st["sents"], st["paras"], st["dial"]))
    if not rows:
        print("未找到可用文本")
        return 1
    m = {k: float(np.mean([r[k] for r in rows])) for k in rows[0]}
    print("\n人类平均（首个 765 字窗口）：句数 %.1f ／ 段数 %.1f ／ **对话 %.1f%%**"
          % (m["sents"], m["paras"], m["dial"]))
    print("机器侧（lean6）：句数 38.5 ／ 段数 10.3 ／ **对话 8.1%**")
    OUT.write_text(json.dumps({"mean": m, "per_file": per}, ensure_ascii=False, indent=1),
                   encoding="utf-8")
    print("已写 %s" % OUT.name)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
