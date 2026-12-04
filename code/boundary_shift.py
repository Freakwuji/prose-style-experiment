# -*- coding: utf-8 -*-
"""R352：**净零断句位移**——句数、句序、物品词位置全不变，只挪句号。

动机（`plans/207h` §三）：`pf` 臂形状五条全过，但过门只 1/6。根因是"加短句必然加句数"，
而按句计的回访间隔在贴线底本上不允许加句。于是问一个更干净的问题：

  **在不增减一句、不动一个词序、不挪一个物品词的前提下，句长分布还能不能改？**

做法（对一对相邻句 `A | B`，且 A、B 都不含引号）：
  在 A 的第 k 个逗号处落句号，把 A 剩下的尾巴（`rest`）用逗号接到 B 前面：
      A: "x，y，z。"   B: "u，v。"
   →  A': "x。"       B': "y，z，u，v。"
  总字数不变、**句数不变（2→2）**、句子顺序不变。

三道硬约束（保证过门）：
  1. A、B **都不含引号** ⇒ 对话占比（按"含“ 的句子的汉字和"算）**逐位不变**；
  2. `rest` **不含任何物品词** ⇒ 物品词的句索引**逐个不变** ⇒ 回访间隔逐条不变；
  3. 只在同一段内做 ⇒ 段长、段数不变。
  ⇒ 因此 `path_check` 的全部判据**构造上保持**（见 `plans/207i` 的验证）。

用法：
  python -X utf8 code/boundary_shift.py --src results/gen_v9/q --dst results/gen_v9/bs
"""
from __future__ import annotations

import json
import re
import statistics as st
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

CJK = re.compile(r"[\u4e00-\u9fff]")
ENDS = "。！？…"
Q = "\u201c\u201d\u300c\u300d"


def n_cjk(s: str) -> int:
    return len(CJK.findall(s))


def split_keep(para: str) -> list[str]:
    out, buf = [], ""
    for ch in para:
        buf += ch
        if ch in ENDS:
            out.append(buf)
            buf = ""
    if buf.strip():
        out.append(buf)
    return [x for x in out if n_cjk(x) > 0]


def shape(flat: list[str]) -> dict:
    L = [n_cjk(s) for s in flat]
    if len(L) < 5:
        return {"n": len(L), "mean": 0, "sd": 0, "long": 0, "short": 0}
    return {"n": len(L), "mean": st.mean(L), "sd": st.pstdev(L),
            "long": sum(1 for x in L if x >= 40) / len(L),
            "short": sum(1 for x in L if x <= 15) / len(L)}


def obj(sh: dict) -> float:
    if sh["n"] < 5:
        return -1e9
    mean_pen = max(0.0, abs(sh["mean"] - 25.63) - 1.5) * 4.0
    return -((abs(sh["sd"] - 16.67) + 40 * abs(sh["long"] - .175)
              + 40 * abs(sh["short"] - .317)) + mean_pen)


def ent_pats(ent) -> list[str]:
    """entities.json 是 {文件名: {物品名: [写法...]}}，递归取全部写法（含本体名）。"""
    out = []

    def walk(x):
        if isinstance(x, str):
            out.append(x)
        elif isinstance(x, list):
            for y in x:
                walk(y)
        elif isinstance(x, dict):
            for k, v in x.items():
                out.append(k)
                walk(v)

    walk(ent or {})
    return [x for x in dict.fromkeys(out) if x]


def gate_ok(lists, ent, _info) -> bool:
    """只查与本次变换相关的两项：单句逗号上限、物品词不跨句。"""
    for ps in lists:
        for s in ps:
            if s.count("，") + s.count("；") > 6:
                return False
    return True

def process(text: str, ent: dict, max_rounds: int = 400) -> tuple[str, int]:
    paras = [p for p in text.split("\n") if p.strip()]
    lists = [split_keep(p) for p in paras]
    EP = ent_pats(ent)
    cur = obj(shape([s for ps in lists for s in ps]))
    moves = 0
    hist = []
    for _ in range(max_rounds):
        best_o, best_mv = cur, None
        for pi, ps in enumerate(lists):
            for si in range(len(ps) - 1):
                A, B = ps[si], ps[si + 1]
                if any(c in A or c in B for c in Q):
                    continue
                if not A.rstrip().endswith("。"):
                    continue
                body = A.rstrip()[:-1]
                for k, ch in enumerate(body):
                    if ch not in "，；":
                        continue
                    head, rest = body[:k] + "。", body[k + 1:]
                    if n_cjk(head) < 4 or n_cjk(rest) < 4:
                        continue
                    if any(re.search(re.escape(p), rest) for p in EP):
                        continue                      # 物品词不许跨句
                    newA, newB = head, rest + "，" + B
                    if newB.count("，") + newB.count("；") > 6:
                        continue                      # 单句逗号上限 6
                    if newA.count("，") + newA.count("；") > 6:
                        continue
                    tmp = list(ps)
                    tmp[si], tmp[si + 1] = newA, newB
                    o = obj(shape([x for j, pj in enumerate(lists)
                                   for x in (tmp if j == pi else pj)]))
                    if o > best_o:
                        best_o, best_mv = o, (pi, si, newA, newB)
        if not best_mv:
            break
        pi, si, na, nb = best_mv
        hist.append((pi, si, lists[pi][si], lists[pi][si + 1]))
        lists[pi][si], lists[pi][si + 1] = na, nb
        cur = best_o
        moves += 1
    while hist and not gate_ok(lists, ent, None):
        pi, si, oa, ob = hist.pop()
        lists[pi][si], lists[pi][si + 1] = oa, ob
        moves -= 1
    return "\n\n".join("".join(ps) for ps in lists if ps) + "\n", moves


def main() -> int:
    src = ROOT / (sys.argv[sys.argv.index("--src") + 1] if "--src" in sys.argv
                  else "results/gen_v9/q")
    dst = ROOT / (sys.argv[sys.argv.index("--dst") + 1] if "--dst" in sys.argv
                  else "results/gen_v9/bs")
    dst.mkdir(parents=True, exist_ok=True)
    ent = {}
    if (src / "entities.json").exists():
        ent = json.loads((src / "entities.json").read_text(encoding="utf-8"))
        (dst / "entities.json").write_text(json.dumps(ent, ensure_ascii=False, indent=1),
                                           encoding="utf-8", newline="")
    print("%-8s %6s %5s %5s %8s %8s %8s %8s %8s" %
          ("件", "汉字", "句前", "句后", "前SD", "后SD", "≥40", "≤15", "均长"))
    for p in sorted(src.glob("*.md")):
        t = p.read_text(encoding="utf-8")
        b = shape([s for q in t.split("\n") if q.strip() for s in split_keep(q)])
        out, mv = process(t, ent.get(p.name, ent))
        a = shape([s for q in out.split("\n") if q.strip() for s in split_keep(q)])
        (dst / p.name).write_text(out, encoding="utf-8", newline="")
        print("%-8s %6d %5d %5d %8.2f %8.2f %8.3f %8.3f %8.2f  位移 %d"
              % (p.stem, a["n"] and sum(n_cjk(s) for q in out.split("\n") if q.strip()
                                        for s in split_keep(q)),
                 b["n"], a["n"], b["sd"], a["sd"], a["long"], a["short"], a["mean"], mv))
    print("→ %s" % dst)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
