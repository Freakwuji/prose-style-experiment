# -*- coding: utf-8 -*-
"""比喻修复：把多出来的比喻句改成直白描述。

背景（plans/126 §0）：v3 带内稿的 C（比喻率）中位 2.9，人锚 1.39；
   骨架只许一处比喻，多出来的是填句时自己加的；
   而「加一条限比喻的填句规则」（figquota2）会打坏 C3 顶针（r59 C3 11.2、r64 12.6、r65 6.7）——
   所以比喻只能后处理，不能进提示词。

做法：找含「像／好像／仿佛／似的／宛如／如同／犹如」的句子，保留第一处，
   其余逐句请模型改写成直白描述；护栏要求改写结果**不含任何比喻标记**、
   长度在 0.6–1.4 倍之间、仍是一句完整的话。

  python -X utf8 code/repair_sim.py --src bc_sent51 --out sim_sent51 --limit 60 --max 1
"""
from __future__ import annotations

import argparse
import json
import re
import sys
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import defect_axes as D          # noqa: E402
import gen_pool_n19 as N19       # noqa: E402

MARK = re.compile(r"像|好像|仿佛|似的|宛如|如同|犹如|好比")
SENT = re.compile(r"[^。！？]*[。！？]")

TMPL = """下面这句中文把某个东西比喻成了别的东西。请把它改写成**直白描述**：
不要用「像／好像／仿佛／似的／宛如／如同／犹如」里的任何一个字，不要打比方，
但**要保住原句说的事实**（谁、做了什么、东西变成什么样），长度和原句接近。

原句：%s

只输出改写后的那一句，不要解释、不要加引号。"""

BAD = re.compile(r"^(改写|原句|答案|这句)|像|好像|仿佛|似的|宛如|如同|犹如|好比")


def sentences(text: str) -> list[str]:
    return [s for s in SENT.findall(text) if D.hz(s)]


def sim_sents(text: str) -> list[str]:
    return [s for s in sentences(text) if MARK.search(s)]


def guard(old: str, new: str) -> tuple[bool, str]:
    if MARK.search(new):
        return False, "仍含比喻标记"
    if BAD.match(new.strip()):
        return False, "坏形态"
    if not (0.55 * len(old) <= len(new) <= 1.5 * len(old)):
        return False, "长度"
    if len(D.hz(new)) < 6:
        return False, "太短"
    return True, ""


def call(prompt: str) -> str:
    """比 repair_bc2 的 call 只多一个温度：改比喻要一点自由度，仍低于成稿温度。"""
    body = {"model": N19.MODEL, "temperature": 0.55, "max_tokens": 260,
            "reasoning_effort": "none",
            "messages": [{"role": "user", "content": prompt}]}
    data = json.dumps(body, ensure_ascii=False).encode("utf-8")
    for k in range(3):
        try:
            req = urllib.request.Request(
                N19.P.API, data=data,
                headers={"Authorization": "Bearer " + N19.P.KEY,
                         "Content-Type": "application/json; charset=utf-8"})
            with urllib.request.urlopen(req, timeout=180) as r:
                d = json.loads(r.read().decode("utf-8"))
            return (d["choices"][0]["message"]["content"] or "").strip()
        except Exception:                 # noqa: BLE001
            time.sleep(1.2 * (k + 1))
    return ""


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--src", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--limit", type=int, default=20)
    ap.add_argument("--max", type=int, default=1, help="全篇保留几处比喻（其余改写）")
    ap.add_argument("--skip-existing", action="store_true")
    ap.add_argument("--workers", type=int, default=6)
    a = ap.parse_args()

    src = ROOT / "results" / "pool_n19" / a.src
    out = ROOT / "results" / "pool_n19" / a.out
    out.mkdir(parents=True, exist_ok=True)
    files = sorted(src.glob("s*c*.md"))[: a.limit]
    if a.skip_existing:
        files = [f for f in files if not (out / f.name).exists()]

    def one(f: Path):
        text = f.read_text(encoding="utf-8-sig")
        c_before = D.rates(text)["C"]
        ss = sim_sents(text)
        keep = a.max
        drop = ss[keep:]
        fixed, rejected = 0, {}
        for s in drop:
            new = re.sub(r"^[「“\"']|[」”\"']$", "", call(TMPL % s.strip()).strip()).strip()
            if not new.endswith(("。", "！", "？")):
                new = new + "。"
            ok, why = guard(s.strip(), new)
            if not ok:
                rejected[why] = rejected.get(why, 0) + 1
                continue
            text = text.replace(s.strip(), new, 1)
            fixed += 1
        (out / f.name).write_text(text, encoding="utf-8")
        return c_before, D.rates(text)["C"], D.rates(text)["Bc"], fixed, rejected, len(ss)

    t0 = time.time()
    rows = list(ThreadPoolExecutor(a.workers).map(one, files))
    cb = [r[0] for r in rows]
    ca = [r[1] for r in rows]
    bb = [r[2] for r in rows]
    agg: dict[str, int] = {}
    for r in rows:
        for k, v in r[4].items():
            agg[k] = agg.get(k, 0) + v
    import statistics as st
    print("\n%d 份：C %.2f → %.2f ｜ 含比喻句 %d 个 ｜ 改写 %d 句 ｜ 护栏退回 %s"
          % (len(rows), st.median(cb), st.median(ca), sum(r[5] for r in rows), sum(r[3] for r in rows), agg))
    print("Bc 中位 %.2f（应基本不动）｜ 用时 %.1f 分钟" % (st.median(bb), (time.time() - t0) / 60))
    json.dump([{"file": f.name, "C_before": r[0], "C_after": r[1], "Bc": r[2], "fixed": r[3]}
               for f, r in zip(files, rows)],
              open(ROOT / "results" / "sim_repair.json", "w", encoding="utf-8"),
              ensure_ascii=False, indent=1)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
