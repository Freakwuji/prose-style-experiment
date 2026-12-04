# -*- coding: utf-8 -*-
"""机械注入句长离散度：把 `q` 的正文按句长重排，试图达到人类的分布形状。

**这不是生成臂，是指标的伪造检验（negative control）。**
R344/R346 实测：让 agent "数句子" 的任务一律耗尽上下文（20 次派单 0 合格）。
所以换一条零成本的路——用纯文本变换（句号↔逗号）直接操控句长分布。

如果这样就能把 `sent_sd` / `long40_share` / `short15_share` 刷到人类水平，
那这三个指标**不能**作为"更像人"的证据（它们可被机械伪造），
必须另外补一道可读性/判官检验。

做法：
  1. 句数对齐：目标句数 = round(汉字总数 / 26)
  2. 保句数换分布：把一句长句在逗号处拆开，同时把两个短句用逗号并起来（净变化 0）
  3. 只在**不含引号**的句子上动手（避免破坏对话归属）

用法：
  python -X utf8 code/mech_disp.py --src results/gen_v9/q --dst results/gen_v9/md [--dry]
"""
from __future__ import annotations

import re
import statistics as st
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

CJK = re.compile(r"[\u4e00-\u9fff]")
ENDS = "。！？…"
TARGET_MEAN = 26.0
WANT_SD = 16.0
WANT_LONG = 0.18
WANT_SHORT = 0.30


def n_cjk(s: str) -> int:
    return len(CJK.findall(s))


def split_keep(para: str) -> list[str]:
    """按句末标点切，保留标点。"""
    out, buf = [], ""
    for ch in para:
        buf += ch
        if ch in ENDS:
            out.append(buf)
            buf = ""
    if buf.strip():
        out.append(buf)
    return [x for x in out if n_cjk(x) > 0]


def has_quote(s: str) -> bool:
    return ("\u201c" in s) or ("\u201d" in s) or ('"' in s)


def try_split(s: str) -> tuple[str, str] | None:
    """在逗号处二分，返回两段；不行返回 None。"""
    if has_quote(s):
        return None
    pos = [i for i, c in enumerate(s) if c in "，；"]
    if not pos:
        return None
    mid = n_cjk(s) / 2.0
    best, bi = None, -1
    for i in pos:
        d = abs(n_cjk(s[:i]) - mid)
        if best is None or d < best:
            best, bi = d, i
    a, b = s[:bi] + "。", s[bi + 1:]
    if not b.strip():
        return None
    if n_cjk(a) < 3 or n_cjk(b) < 3:
        return None
    return a, b


def can_merge(a: str, b: str) -> bool:
    return (not has_quote(a)) and (not has_quote(b)) and a.endswith("。")


def do_merge(a: str, b: str) -> str:
    return a[:-1] + "，" + b


def shape(flat: list[str]) -> dict:
    L = [n_cjk(s) for s in flat]
    if len(L) < 5:
        return {"n": len(L), "mean": 0, "sd": 0, "long": 0, "short": 0}
    m = st.mean(L)
    return {"n": len(L), "mean": m, "sd": st.pstdev(L),
            "long": sum(1 for x in L if x >= 40) / len(L),
            "short": sum(1 for x in L if x <= 15) / len(L)}


def _objective(sh: dict) -> float:
    """越接近人类分布越好（人类：sd 16.67 / ≥40 .175 / ≤15 .317 / 均长 25.63）。"""
    if sh["n"] < 5:
        return -1e9
    mean_pen = max(0.0, abs(sh["mean"] - 25.63) - 1.5) * 4.0
    return -((abs(sh["sd"] - 16.67)
              + 40.0 * abs(sh["long"] - 0.175)
              + 40.0 * abs(sh["short"] - 0.317)) + mean_pen)


def process(text: str, max_rounds: int = 200) -> str:
    """爬山：每一步在全文档所有可行的"拆一处 / 并一处"里挑目标函数最好的那步。"""
    paras = [p for p in text.split("\n") if p.strip()]
    lists = [split_keep(p) for p in paras]
    flat = [s for ps in lists for s in ps]
    total = sum(n_cjk(s) for s in flat)
    want_n = max(6, round(total / 25.63))

    # 先做一次句数粗对齐（只动长句，尽量少拆）
    for _ in range(max_rounds):
        cur = [s for ps in lists for s in ps]
        if len(cur) >= want_n:
            break
        best, where = -1, None
        for pi, ps in enumerate(lists):
            for si, s in enumerate(ps):
                if n_cjk(s) > best and try_split(s):
                    best, where = n_cjk(s), (pi, si)
        if not where:
            break
        pi, si = where
        got = try_split(lists[pi][si])
        if got:
            lists[pi][si:si + 1] = list(got)

    best_obj = _objective(shape([s for ps in lists for s in ps]))
    for _ in range(max_rounds):
        cand_obj, cand_move = best_obj, None
        # 所有拆分
        for pi, ps in enumerate(lists):
            for si, s in enumerate(ps):
                if n_cjk(s) < 20:
                    continue
                got = try_split(s)
                if not got:
                    continue
                tmp = ps[:si] + list(got) + ps[si + 1:]
                o = _objective(shape([x for j, pj in enumerate(lists)
                                      for x in (tmp if j == pi else pj)]))
                if o > cand_obj:
                    cand_obj, cand_move = o, ("split", pi, si)
        # 所有合并
        for pi, ps in enumerate(lists):
            for si in range(len(ps) - 1):
                if not can_merge(ps[si], ps[si + 1]):
                    continue
                if n_cjk(ps[si]) + n_cjk(ps[si + 1]) > 56:
                    continue
                tmp = ps[:si] + [do_merge(ps[si], ps[si + 1])] + ps[si + 2:]
                o = _objective(shape([x for j, pj in enumerate(lists)
                                      for x in (tmp if j == pi else pj)]))
                if o > cand_obj:
                    cand_obj, cand_move = o, ("merge", pi, si)
        if not cand_move:
            break
        kind, pi, si = cand_move
        if kind == "split":
            got = try_split(lists[pi][si])
            lists[pi][si:si + 1] = list(got)
        else:
            lists[pi][si:si + 2] = [do_merge(lists[pi][si], lists[pi][si + 1])]
        best_obj = cand_obj

    return "\n\n".join("".join(ps) for ps in lists if ps) + "\n"


def main() -> int:
    src = ROOT / (sys.argv[sys.argv.index("--src") + 1] if "--src" in sys.argv
                  else "results/gen_v9/q")
    dst = ROOT / (sys.argv[sys.argv.index("--dst") + 1] if "--dst" in sys.argv
                  else "results/gen_v9/md")
    dry = "--dry" in sys.argv
    if not dry:
        dst.mkdir(parents=True, exist_ok=True)
    print("%-8s %6s %8s %8s %8s %8s %8s" % ("件", "汉字", "前SD", "后SD", "前≥40", "后≥40", "后≤15"))
    for p in sorted(src.glob("*.md")):
        t = p.read_text(encoding="utf-8")
        before = shape([s for q in t.split("\n") if q.strip() for s in split_keep(q)])
        out = process(t)
        after = shape([s for q in out.split("\n") if q.strip() for s in split_keep(q)])
        print("%-8s %6d %8.2f %8.2f %8.3f %8.3f %8.3f"
              % (p.stem, sum(n_cjk(s) for s in
                             [x for q in out.split("\n") if q.strip() for x in split_keep(q)]),
                 before["sd"], after["sd"], before["long"], after["long"], after["short"]))
        if not dry:
            (dst / p.name).write_text(out, encoding="utf-8", newline="")
    if not dry:
        print("\n→ %s" % dst)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
