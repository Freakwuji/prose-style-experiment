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
CI = re.compile(r"^\s*[他她它]")
CLAUSE = re.compile(r"[，、；：。！？]")


def ci_rate(text: str) -> float:
    """分句首代词率（每千分句）——不依赖人名，人锚 66.8、v2 生成 76.3、修一遍 90.9、修三遍 102.7。"""
    cl = [c for c in CLAUSE.split(text) if D.hz(c)]
    return 1000.0 * sum(1 for c in cl if CI.match(c.strip())) / max(len(cl), 1)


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

# 合并式修法（R51）：Bc 的修法天然是「补主语」，可补出来的分句首代词是机器指纹
# （人锚 58.3/千分句，生成 68.0，补一遍 81.4，补三遍 92.0）。改要求：**并进上一句**，
# 不许新增以「他／她／它」起头的分句。
TMPL_MERGE = """这是一段中文小说。下面给你前一句和要改的一句，要改的这一句里有一处小句没有主语，
读起来像谁在做什么不明确。

前一句：%s
要改的这句：%s

请把这两句**合成一或两句**，让那个没有主语的小句并入有主语的句子（用「，」连起来、或改成
「把／被」句式、或让它跟着前面的动词走），读起来是一个连贯的动作，不许新增以「他／她／它」
起头的分句，也不许写成「它+名词」的结构。只输出合并后的文字，不要解释。"""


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
    ap.add_argument("--skip-existing", action="store_true", help="输出已存在的稿子直接跳过（增量修复）")
    ap.add_argument("--passes", type=int, default=1, help="最多迭代几遍（每遍只改新命中）")
    ap.add_argument("--target", type=float, default=0.0, help="本篇 Bc 降到这个值就提前停（0=不限）")
    ap.add_argument("--mode", default="subj", choices=["subj", "merge"],
                    help="subj=补主语（会新增分句首代词）/ merge=并进上一句（不新增代词）")
    ap.add_argument("--pron-budget", type=int, default=3, help="每篇最多新增几个分句首代词（机器指纹护栏）")
    a = ap.parse_args()

    files = sorted((ROOT / "results" / "pool_n19" / a.src).glob("s*c*.md"))[: a.limit]
    if a.skip_existing:
        files = [f for f in files
                 if not (ROOT / "results" / "pool_n19" / a.out / f.name).exists()]
    od = ROOT / "results" / "pool_n19" / a.out
    od.mkdir(parents=True, exist_ok=True)

    before, after, fixn = [], [], 0
    rejected: dict[str, int] = {}
    per_pass: dict[int, int] = {}
    ci_before, ci_after = [], []
    for f in files:
        text = f.read_text(encoding="utf-8-sig")
        before.append(D.rates(text)["Bc"])
        ci_before.append(ci_rate(text))
        # 代词预算：Bc 的修法天然要补主语，但补出来的「分句首代词」是机器指纹
        # （人锚 66.8 / 生成 76.3 / 修一遍 90.9 / 修三遍 102.7）。每篇最多新增 a.pron_budget 个。
        pron_left = a.pron_budget
        # 迭代：每遍重新算命中（改过的句子不再命中，所以只处理新留下的）
        for ps in range(1, a.passes + 1):
            if a.target and D.rates(text)["Bc"] <= a.target:
                break
            hits = D.detect(text)["hit"]["Bc"]
            if not hits:
                break
            sents = sentences(text)
            todo = [s for s in sents if any(h in D.hz(s) or h in s for h in hits)][:4]
            changed = 0
            for s in todo:
                idx = sents.index(s)
                prev = sents[idx - 1].strip() if idx else ""
                if a.mode == "merge" and not prev:
                    continue
                old = (prev + s.strip()) if a.mode == "merge" else s.strip()
                tpl = TMPL_MERGE if a.mode == "merge" else TMPL
                new = call(tpl % (prev, s.strip()))
                old_s = s.strip()
                new = (new or "").strip()
                # 只剥掉模型自己多加的外壳引号；原文本来有的引号必须原样保留，
                # 否则会破坏全篇引号配对（plans/139：1200 份里 15.6% 被这一行弄坏）。
                for lo, hi in (("“", "”"), ("「", "」"), ('"', '"'), ("'", "'")):
                    if new.startswith(lo) and not old_s.startswith(lo):
                        new = new[len(lo):].lstrip()
                    if new.endswith(hi) and not old_s.endswith(hi):
                        new = new[: -len(hi)].rstrip()
                new = new.strip()
                if not new or len(new) <= 8 or new == old:
                    continue
                # 引号不变式（plans/139）：改后的引号净差必须与原文一致，
                # 否则这句会拖坏全篇配对（模型常把旁白剥掉、只回引号内容）。
                if (new.count("“") - new.count("”")) != (old_s.count("“") - old_s.count("”")):
                    rejected["引号"] = rejected.get("引号", 0) + 1
                    continue
                if a.mode == "merge":
                    # 合并式：长度只能在 0.7–1.5 倍之间（合并不许把两句写成一长串）
                    if not (0.7 * len(old) <= len(new) <= 1.5 * len(old)):
                        rejected["长度"] = rejected.get("长度", 0) + 1
                        continue
                ok, why = guard(old, new)
                if not ok:
                    rejected[why] = rejected.get(why, 0) + 1
                    continue
                # 这一步新增了几个「分句首代词」？超预算就退回
                adds = max(0, sum(1 for c in CLAUSE.split(new) if CI.match(c.strip()))
                           - sum(1 for c in CLAUSE.split(old) if CI.match(c.strip())))
                if adds > pron_left:
                    rejected["代词预算"] = rejected.get("代词预算", 0) + 1
                    continue
                pron_left -= adds
                text = text.replace(old, new, 1)
                fixn += 1
                changed += 1
            per_pass[ps] = per_pass.get(ps, 0) + changed
            if not changed:                    # 这一遍一句都没改（全被护栏挡住）→ 再修也没用
                break
        (od / f.name).write_text(text, encoding="utf-8")
        after.append(D.rates(text)["Bc"])
        ci_after.append(ci_rate(text))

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
    print("分句首代词率（每千分句）：%.1f → %.1f（人锚 66.8）｜ 每遍改句 %s"
          % (st.median(ci_before), st.median(ci_after), per_pass or "无"))
    json.dump({"src": a.src, "n": len(files), "fixed_sentences": fixn,
               "rejected": rejected, "per_pass": per_pass,
               "ci_before": round(st.median(ci_before), 1),
               "ci_after": round(st.median(ci_after), 1), "before": b, "after": c},
              open(ROOT / "results" / "bc_repair2.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
