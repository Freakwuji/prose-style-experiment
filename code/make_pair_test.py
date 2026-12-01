# -*- coding: utf-8 -*-
"""机对机配对测试：K（去数字+配平）vs 旧臂，附人类参照段。

为什么不用三选一了（`plans/18` 的教训，本轮实测）：
  R12 三选一里判者连续自述两条**非文风**线索——
  （a）「错字连片/扫描残迹/OCR 丢数字」：原件来自扫描件，干净文本一比就可疑；
  （b）「乙丙与 q01 同源仿写」：同一样本在多题复用，可用排除法。
  两条都关不掉（OCR 是语料固有），所以三选一改不了口就**不能回答文风问题**。

本协议的两处修正：
  1. **两侧都是机器文本** → 没有干净/残缺之分，OCR 线索失效；
  2. 每人样本只用一次 → 排除法失效；
  3. 标点字形统一（`「」` → `“”`，逐字改，正文不动；含半角 `"` 的样本剔除），
     并把这件事写进键文件——否则「谁的引号像真人」又会变成一个假线索。

判据：判者选 K 的比例。随机基线 50%。控制对 = K vs K（两份不同重复），
用来估计位置偏好与「随便挑」的基线。

用法：python code/make_pair_test.py p12
产出：evals/blind/<tag>/q01..q06.txt；键 → results/blind_keys/<tag>.json
"""
from __future__ import annotations

import json
import random
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))

from make_r6_batch import SRC_DIR, clean                              # noqa: E402
from metrics import n_chars, paragraphs, sentences                   # noqa: E402

RES = ROOT / "results"
SEED = 20261214
LAB = ["甲", "乙"]

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass


def norm(t: str) -> str:
    """字形统一（只动标点字形，正文一字不改）：
    `「」` → `“”`；半角直引号按出现顺序成对替换为 `“`/`”`（奇数个时末位留 `“`）。
    为什么允许动这一处：`11` §一.2 的实测里，半角引号会把一整个轴静默算成 0；
    在配对里它又会变成「谁的字形像真人」的假线索。两臂同等处理，键里标 glyph_normalized。
    """
    t = t.replace("「", "“").replace("」", "”")
    if '"' in t:
        out, open_ = [], True
        for ch in t:
            if ch == '"':
                out.append("“" if open_ else "”")
                open_ = not open_
            else:
                out.append(ch)
        t = "".join(out)
    return t


def prof(t: str) -> dict:
    ps = paragraphs(t)
    lens = [n_chars(p) for p in ps] or [0]
    ss = [s for s in sentences(t) if n_chars(s) > 0] or [""]
    return {"段数": len(ps), "段均长": sum(lens) / len(lens),
            "逗号/句": sum(s.count("，") for s in ss) / len(ss), "字数": n_chars(t)}


def dist(a: dict, b: dict) -> float:
    return abs(a["段均长"] - b["段均长"]) / 100.0 + abs(a["逗号/句"] - b["逗号/句"])


def load(batch: str, arm: str) -> list[tuple[str, str]]:
    d = RES / f"samples_{batch}"
    fs = sorted(d.glob(f"*{arm.lower()}_r*.md")) or sorted(d.glob(f"*{arm.lower()}.md"))
    out = []
    for f in fs:
        raw = f.read_text(encoding="utf-8", errors="replace")
        n = norm(raw)
        out.append((f"{f.stem}@{batch}", n))
    return out


INSTR = """下面先给一段**参照**：它是已出版小说里的原文（扫描件，可能有个别错字，请忽略）。
再给两段仿写（【甲】【乙】），都是照这段参照的写法写的。

请判断：**哪一段更接近参照的写法**？

只比文体：分句长短与逗号密度、句子长短的变化、每段多长、虚词与动作词的用法、
修辞的克制程度、引号/破折号/省略号的习惯。
不要因为错字、断行就判断；不要因为某一段内容更有意思、更完整就选它。

只回答一个标签：甲 或 乙。
"""


def main() -> int:
    tag = sys.argv[1] if len(sys.argv) > 1 else "p12"
    new_batch = sys.argv[2] if len(sys.argv) > 2 else "r12"
    new_arm = sys.argv[3] if len(sys.argv) > 3 else "K"
    rng = random.Random(SEED)

    new: dict[str, list] = {}
    for x, t in load(new_batch, new_arm):
        new.setdefault(x[:2], []).append((x, t))
    olds: list[tuple[str, str]] = []
    for b in ("r7", "r8", "r9", "r10"):
        for a in ("E", "F", "G", "H"):
            olds += load(b, a)
    if "E" in sys.argv[4:]:
        olds = [p for p in olds if "@r7" in p[0]]        # 只跟 E 臂比

    BL = ROOT / "evals" / "blind" / tag
    BL.mkdir(parents=True, exist_ok=True)
    for p in BL.glob("q0*.txt"):
        p.unlink()
    key = {}

    def write(qid: str, ref: str, a: tuple, b: tuple, control: bool, sid: str,
              a_is_new: bool = True) -> None:
        cands = [a, b]
        newpos = 0 if a_is_new else 1
        rng.shuffle(cands)
        newname = a[0] if a_is_new else b[0]
        lab = {LAB[i]: c[0] for i, c in enumerate(cands)}
        body = (f"【参照】\n{ref}\n\n" + INSTR.split("\n", 1)[1]
                + "\n" + "\n\n".join(f"【{LAB[i]}】\n{c[1]}" for i, c in enumerate(cands)))
        (BL / f"{qid}.txt").write_text(INSTR.split("\n", 1)[0] + "\n" + body, encoding="utf-8")
        key[qid] = {"scene": sid, "labels": lab, "control": control,
                    "new_label": [k for k, v in lab.items() if v == newname],
                    "new_sample": newname,
                    "profiles": {LAB[i]: {kk: (round(vv, 2) if isinstance(vv, float) else vv)
                                          for kk, vv in prof(c[1]).items()} for i, c in enumerate(cands)}}
        print(f"  {qid} {sid}{' [控制 同臂 vs 同臂]' if control else ''}｜{lab}｜新臂在 {key[qid]['new_label']}")

    used: set[str] = set()
    for i, sid in enumerate(("s1", "s2", "s3", "s4"), 1):
        ref = clean((SRC_DIR / f"{sid}.txt").read_text(encoding="utf-8", errors="replace"))
        pr = prof(ref)
        kpool = [p for p in new.get(sid, []) if p[0] not in used and n_chars(p[1]) > 400]
        if not kpool:
            print(f"!! {sid} 无可用 K"); return 1
        ksel = min(kpool, key=lambda z: dist(pr, prof(z[1])))
        used.add(ksel[0])
        opool = [(x, t) for x, t in olds if sid in x and x not in used
                 and n_chars(t) > 400 and prof(t)["段数"] <= 25]
        if not opool:
            print(f"!! {sid} 无可用旧臂"); return 1
        osel = min(opool, key=lambda z: dist(pr, prof(z[1])))
        used.add(osel[0])
        write(f"q{i:02d}", ref, ksel, osel, False, sid)

    # 控制对：K vs K（同场景两份不同重复），无旧臂
    ctl_scenes = tuple((sys.argv[5] if len(sys.argv) > 5 else "s1,s3").split(","))
    for j, sid in enumerate(ctl_scenes, 5):
        ref = clean((SRC_DIR / f"{sid}.txt").read_text(encoding="utf-8", errors="replace"))
        remain = [p for p in new.get(sid, []) if p[0] not in used and n_chars(p[1]) > 400]
        if len(remain) < 2:
            print(f"!! 控制 {sid} 剩余同臂样本不足（{len(remain)}）"); return 1
        a, b = remain[0], remain[1]
        used.add(a[0]); used.add(b[0])
        write(f"q{j:02d}", ref, a, b, True, sid)

    kp = RES / "blind_keys"
    kp.mkdir(parents=True, exist_ok=True)
    (kp / f"{tag}.json").write_text(json.dumps(key, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"\n{len(key)} 题 → {BL}\n键 → {kp / (tag + '.json')}")
    print("判据：真题里选 K 的比例（基线 50%）；控制题看位置偏好。")
    return 0


if __name__ == "__main__":
    sys.exit(main())
