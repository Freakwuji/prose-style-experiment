# -*- coding: utf-8 -*-
"""两遍法（修正版）：Bc 命中 → 重写**含它的整句**（不是只改小句）。

`plans/117` 的教训：只改小句 → 给名词主语贴代词 → 语法坏。
这一版要求整句重写，并把上一句给它做语境，改完人工读样本验语法。

  python -X utf8 code/repair_bc2.py --src r43 --out bc_sent --limit 20
"""
from __future__ import annotations

import argparse
import json
import re
import statistics as st
import sys
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import defect_axes as D          # noqa: E402
import cohesion as K             # noqa: E402
import cue_detect as C           # noqa: E402
import gen_pool_n19 as N19       # noqa: E402

P = N19.P
SENT = re.compile(r"[^。！？]*[。！？]")

# 语法护栏（plans/117 的失败形态）：代词后面直接拖一个长名词再跟副词/系词，读作「它荒原地球表面已经平了」。
BAD_REWRITE = re.compile(r"(他|她|它)(?!的|们)[\u4e00-\u9fff]{3,}(已经|都|也|还|正|就|又|才|便|很|太)")
PRON = re.compile(r"(他|她|它|我|你|咱)")


def guard(old: str, new: str) -> tuple[bool, str]:
    """挡掉「贴代词」式改坏：命中坏形态、长度暴涨、代词净增 >2 的一律退回原文。"""
    if BAD_REWRITE.search(new):
        return False, "坏形态"
    if len(new) > 1.6 * len(old) or len(new) < 0.5 * len(old):
        return False, "长度"
    if len(PRON.findall(new)) - len(PRON.findall(old)) > 2:
        return False, "代词暴涨"
    return True, ""

TMPL = """这是一段中文小说。下面给你一句原文，以及它前面的一句（语境）。
这一句里有一处小句没有主语，读起来像谁在做什么不明确。

前一句：%s
要改的这句：%s

请把**这一整句**重写一遍：给它一个明确的主语（他／她／人名），让整句语法通顺、符合小说语气，
不要写成「它+名词」这种生硬结构。只输出改后的这一句，不要解释。"""


def call(prompt: str, retries: int = 3) -> str:
    body = {"model": N19.MODEL, "temperature": 0.4, "max_tokens": 400,
            "reasoning_effort": "none",
            "messages": [{"role": "user", "content": prompt}]}
    data = json.dumps(body, ensure_ascii=False).encode("utf-8")
    for k in range(retries):
        try:
            req = urllib.request.Request(
                P.API, data=data,
                headers={"Authorization": "Bearer " + P.KEY,
                         "Content-Type": "application/json; charset=utf-8"})
            with urllib.request.urlopen(req, timeout=240) as r:
                d = json.loads(r.read().decode("utf-8"))
            return (d["choices"][0]["message"]["content"] or "").strip()
        except Exception:                 # noqa: BLE001
            time.sleep(1.2 * (k + 1))
    return ""


def sentences(text: str) -> list[str]:
    return [s for s in SENT.findall(text) if s.strip()]


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--src", default="r43")
    ap.add_argument("--out", default="bc_sent")
    ap.add_argument("--limit", type=int, default=20)
    a = ap.parse_args()

    files = sorted((ROOT / "results" / "pool_n19" / a.src).glob("s*c*.md"))[: a.limit]
    od = ROOT / "results" / "pool_n19" / a.out
    od.mkdir(parents=True, exist_ok=True)

    before, after, fixn = [], [], 0
    rejected: dict[str, int] = {}
    for f in files:
        text = f.read_text(encoding="utf-8-sig")
        before.append(D.rates(text)["Bc"])
        hits = D.detect(text)["hit"]["Bc"]
        sents = sentences(text)
        todo = [s for s in sents if any(h in D.hz(s) or h in s for h in hits)][:3]
        for i, s in enumerate(todo):
            idx = sents.index(s)
            prev = sents[idx - 1].strip() if idx else ""
            new = call(TMPL % (prev, s.strip()))
            new = re.sub(r"^[「“\"']|[」”\"']$", "", new.strip()).strip()
            if not new or len(new) <= 8 or new == s.strip():
                continue
            ok, why = guard(s.strip(), new)
            if not ok:
                rejected[why] = rejected.get(why, 0) + 1
                continue
            text = text.replace(s.strip(), new, 1)
            fixn += 1
        (od / f.name).write_text(text, encoding="utf-8")
        after.append(D.rates(text)["Bc"])

    def m(tag_dir, names):
        ts = [(tag_dir / n).read_text(encoding="utf-8-sig") for n in names]
        g = lambda t, k: float(((C.score(t) or {}).get(k) or {}).get("rate", 0) or 0)
        return {"Bc": st.median([D.rates(t)["Bc"] for t in ts]),
                "O3c": st.median([K.char_overlap(t)["O3c"] for t in ts]),
                "C3": st.median([g(t, "C3") for t in ts]),
                "O3": st.median([K.rates(t)["O3"] for t in ts])}

    names = [f.name for f in files]
    b = m(ROOT / "results" / "pool_n19" / a.src, names)
    c = m(od, names)
    print("\n%d 份：Bc %.2f → %.2f ｜ O3c %.1f → %.1f ｜ O3 %.0f → %.0f ｜ C3 %.1f → %.1f ｜ 改了 %d 句 ｜ 护栏退回 %s"
          % (len(files), b["Bc"], c["Bc"], b["O3c"], c["O3c"], b["O3"], c["O3"], b["C3"], c["C3"],
             fixn, rejected or "无"))
    json.dump({"src": a.src, "n": len(files), "fixed_sentences": fixn,
               "rejected": rejected, "before": b, "after": c},
              open(ROOT / "results" / "bc_repair2.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
