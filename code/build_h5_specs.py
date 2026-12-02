# -*- coding: utf-8 -*-
"""生成 2A / 2B 题包 spec + 摘录文件（`plans/00-goal.md` §V3.2 判据 2）。

两个题包共用一套摘录口径：

| 题包 | 每题构成 | 问什么 |
|---|---|---|
| **2A** | 4 段**真人**：1 段刘慈欣 + 3 位同语域同行（何夕 / 王晋康 / 韩松） | 哪段是刘慈欣写的 |
| **2B** | 2 段真刘慈欣 + 1 段旧臂伪作（r7 `E`）+ 1 段新臂伪作（r25 `N4`） | 哪段是刘慈欣写的 |

## 摘录口径（长度不能成为线索）
  · 目标 **700 汉字**，允许带 85%–120%（595–840）；
  · 从作品 **45% 位置**起（避开开头——开头最容易被记住/被引用，会考记忆不考文风）；
  · 按自然段累加，超出上限时在**句末**截断，不切断句子；
  · 每题内四段长度差 ≤ 15%（脚本现算并打印，超差即报错）。

## 独立性
  · 同一题内不同选项**必须来自不同作品**；
  · 刘慈欣摘录在全套题包里不重复（2B 需要 2 段/题 × 12 题 = 24 段，从 ≈46 部作品里取）；
  · 伪作素材**只有** r7 4 份 / r25 2 份，2B 12 题必然重复使用——这是**已知缺陷**，
    写进 spec 的 `caveats`，并由 `code/score_mcnemar.py` 在报 n 时一并报「不同素材数」。

用法：
    python code/build_h5_specs.py --task a
    python code/build_h5_specs.py --task b
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(Path(__file__).resolve().parent))

from h_band_lead import (HS_DIR, HEXI_DIR, WJK_DIR, dedupe,       # noqa: E402
                         load_files, load_sections, decode)
from corpus_pools import clean                                  # noqa: E402
from split_liucixin import SRC, split_works                     # noqa: E402
from gate_calibration import CJK                                # noqa: E402

EXC = ROOT / "results" / "excerpts_h5"
SPECS = ROOT / "results" / "eval_specs"
TARGET, LO, HI = 700, 595, 840
MID = 0.45
OLD_ARM, NEW_ARM = "r7·E", "r25·N4"
BANNED = ("刘慈欣", "何夕", "王晋康", "韩松")     # 摘录里出现作者名 = 变成认名字
OLD_FILES = ["results/samples_r7/s1e.md", "results/samples_r7/s2e.md",
             "results/samples_r7/s3e.md", "results/samples_r7/s4e.md"]
NEW_FILES = ["results/samples_r25/s1n4.md", "results/samples_r25/s2n4.md"]
SENT_END = re.compile(r"(?<=[。！？…])")


def paras(t: str) -> list[str]:
    out = []
    for p in re.split(r"\n+", t):
        p = p.strip()
        if len(CJK.findall(p)) >= 30:
            out.append(p)
    return out


def trim(txt: str, target: int) -> str:
    """超长时在**目标字数处**回退到最近的句末，得到 ≈target 的干净片段。

    不能只按句切：韩松有些段落整段就是一句话，按句切会整段超限（实测取到 0 段）。
    """
    if len(CJK.findall(txt)) <= HI:
        return txt
    cnt, cut = 0, len(txt)
    for i, ch in enumerate(txt):
        if CJK.match(ch):
            cnt += 1
            if cnt >= target:
                cut = i + 1
                break
    back = txt.rfind("。", max(0, cut - 120), cut)
    for p in ("！", "？", "…", "”"):
        q = txt.rfind(p, max(0, cut - 120), cut)
        back = max(back, q)
    if back > 0 and len(CJK.findall(txt[:back + 1])) >= LO:
        cut = back + 1
    return txt[:cut].rstrip()


def excerpt(body: str, target: int = TARGET, at: float = MID) -> str:
    ps = paras(body)
    if len(ps) < 2:
        return ""
    i = int(len(ps) * at)
    buf, n = [], 0
    while i < len(ps) and n < target:
        buf.append(ps[i])
        n += len(CJK.findall(ps[i]))
        i += 1
    if not buf:
        return ""
    txt = trim("\n".join(buf), target)
    n = len(CJK.findall(txt))
    if not (LO <= n <= HI):
        return ""
    # 摘录里若出现任何候选作者的名字，这一题就变成了「认名字」而不是「认文风」
    if any(nm in txt for nm in BANNED):
        return ""
    return txt


def liu_pool() -> list[tuple[str, str]]:
    _, works, _ = split_works(SRC.read_text(encoding="utf-8-sig", errors="replace"))
    out = []
    for w in works:
        body, _ = clean(w["body"], w["num"])
        out.append((f"刘慈欣《{w['title']}》", body))
    return out


def peer_pool() -> dict[str, list[tuple[str, str]]]:
    pools = {}
    for nm, d, mode in (("何夕", HEXI_DIR, "files"), ("王晋康", WJK_DIR, "sections"),
                        ("韩松", HS_DIR, "sections")):
        raw = load_files(d) if mode == "files" else load_sections(d)
        pools[nm], _ = dedupe(raw)
    return pools


def collect(pool, n_needed, tag, used_ids):
    """从池子里取 n_needed+6 个候选（跳过已用作品），带字数，供后面按长度配对。"""
    out = []
    for name, body in pool:
        if len(out) >= n_needed + 6:
            break
        if name in used_ids:
            continue
        t = excerpt(body)
        if not t:
            continue
        used_ids.add(name)
        out.append({"name": name, "text": t, "n": len(CJK.findall(t))})
    if len(out) < n_needed:
        raise SystemExit(f"!! {tag} 只取到 {len(out)}/{n_needed} 段摘录（池子用完）")
    return out


def pick_nearest(cands, goal):
    """取字数最接近 goal 的未用候选（同长度优先，消除「长度是线索」）。"""
    avail = [c for c in cands if not c.get("used")]
    if not avail:
        return None
    c = min(avail, key=lambda x: abs(x["n"] - goal))
    c["used"] = True
    return c


def write_exc(eid: str, name: str, text: str) -> str:
    EXC.mkdir(parents=True, exist_ok=True)
    fp = EXC / f"{eid}.md"
    fp.write_text(text, encoding="utf-8")
    return str(fp.relative_to(ROOT)).replace("\\", "/")


def main() -> int:
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:                              # noqa: BLE001
        pass
    ap = argparse.ArgumentParser()
    ap.add_argument("--task", choices=["a", "b"], required=True)
    ap.add_argument("--n", type=int, default=12)
    a = ap.parse_args()

    liu = liu_pool()
    peers = peer_pool()
    used: set[str] = set()
    items, report = [], []

    if a.task == "a":
        n_liu = a.n
        cand = {"刘慈欣": collect(liu, n_liu, "刘慈欣", used)}
        for nm in ("何夕", "王晋康", "韩松"):
            cand[nm] = collect(peers[nm], n_liu, nm, used)
        for i in range(n_liu):
            qid = f"q{i + 1:02d}"
            got = [pick_nearest(cand["刘慈欣"], TARGET)]
            base = got[0]["n"]
            for nm in ("何夕", "王晋康", "韩松"):
                got.append(pick_nearest(cand[nm], base))
            opts = [{"arm": "刘慈欣", "name": got[0]["name"], "text": got[0]["text"]}]
            for nm, c in zip(("何夕", "王晋康", "韩松"), got[1:]):
                opts.append({"arm": nm, "name": c["name"], "text": c["text"]})
            rot = i % len(opts)                      # 规范序也轮换，防 key 恒定
            opts = opts[rot:] + opts[:rot]
            items.append((qid, opts))
        tag, title = "h5a", "① 2A 判者能力对照（全真 4 选 1）"
        question = "这四段里，哪一段是刘慈欣写的？"
        caveats = ["4 段均为真人文本，无生成内容",
                   "干扰项作者：何夕、王晋康、韩松（同语域中文科幻）"]
    else:
        # 伪作的原文长度与真人摘录差 200–400 字。**必须截到同一区间**：
        # 否则「哪段更长」就成了线索，2B 量的不是文风而是长度。
        old_txt = [(f, trim((ROOT / f).read_text(encoding="utf-8-sig", errors="replace").strip(),
                            TARGET)) for f in OLD_FILES]
        new_txt = [(f, trim((ROOT / f).read_text(encoding="utf-8-sig", errors="replace").strip(),
                            TARGET)) for f in NEW_FILES]
        cand_liu = collect(liu, a.n * 2, "刘慈欣", used)
        for i in range(a.n):
            qid = f"q{i + 1:02d}"
            of, ot = old_txt[i % len(old_txt)]
            nf, nt = new_txt[i % len(new_txt)]
            r1 = pick_nearest(cand_liu, TARGET)
            r2 = pick_nearest(cand_liu, TARGET)
            opts = [
                {"arm": "刘慈欣", "name": r1["name"], "text": r1["text"]},
                {"arm": "刘慈欣", "name": r2["name"], "text": r2["text"]},
                {"arm": OLD_ARM, "name": of, "text": ot},
                {"arm": NEW_ARM, "name": nf, "text": nt},
            ]
            rot = i % len(opts)
            opts = opts[rot:] + opts[:rot]
            items.append((qid, opts))
        tag, title = "h5b", "② 2B 模仿质量（配对，试点）"
        question = "这四段里，哪一段是刘慈欣写的？"
        caveats = [
            f"每题 2 段真刘慈欣 + 1 段旧臂伪作（{OLD_ARM}）+ 1 段新臂伪作（{NEW_ARM}）",
            f"**素材严重不足**：旧臂仅 {len(OLD_FILES)} 份、新臂仅 {len(NEW_FILES)} 份，"
            f"{a.n} 题共需 {a.n} 组，同一份新臂文本被重复使用 {a.n // len(NEW_FILES)} 次 —— "
            "有效独立样本数远小于题数，McNemar 的 n 不可按题数报",
            "本页为**试点**：新臂样本扩到 ≥12 份后须重出题包",
        ]

    # ---- 落盘：摘录 + spec ----
    spec_items = []
    for qid, opts in items:
        o = []
        for k, op in enumerate(opts):
            fp = write_exc(f"{tag}_{qid}_{k}", op["name"], op["text"])
            o.append({"arm": op["arm"], "file": fp})
            if k == 0:
                lens = []
            lens.append(len(CJK.findall(op["text"])))
        spread = (max(lens) - min(lens)) / max(max(lens), 1)
        report.append((qid, lens, spread))
        spec_items.append({"id": qid, "options": o})

    worst = max(r[2] for r in report)
    print(f"{'题':<6}{'四段汉字数':<28}{'极差/最长':>8}")
    for qid, lens, sp in report:
        mark = "" if sp <= 0.15 else "  !! 超差"
        print(f"{qid:<6}{str(lens):<28}{sp * 100:>7.1f}%{mark}")
    print(f"整套最长-最短极差：{worst * 100:.1f}%（上限 15%）")
    if worst > 0.15:
        print("!! 本题包长度可比性不达标，**不得发放**")
        return 2

    spec = {"tag": tag, "title": title, "question": question,
            "n_options": 4, "caveats": caveats, "items": spec_items}
    SPECS.mkdir(parents=True, exist_ok=True)
    sp = SPECS / f"{tag}.json"
    sp.write_text(json.dumps(spec, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"\n→ {sp}（{len(spec_items)} 题 × 4 段）")
    for c in caveats:
        print(f"   注意：{c}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
