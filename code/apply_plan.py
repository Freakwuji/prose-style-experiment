# -*- coding: utf-8 -*-
"""执行 agent 交回的"改写计划"，并报句长形状 + 过门情况。

计划格式（JSON）：
  {"rewrite": {"12": "改写后的整句（含句末标点）"},
   "merge":   [[3, 4], [17, 18]]}

执行顺序：先 merge（按原始编号相邻两两并，用逗号），再 rewrite（编号指原始句）。
只 merge 相邻且未被他组占用的对。

用法：
  python -X utf8 code/apply_plan.py --src results/gen_v9/q --plan results/plan_out --dst results/gen_v9/pf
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


def split_keep(para: str) -> list[str]:
    out, buf = [], ""
    for ch in para:
        buf += ch
        if ch in ENDS:
            out.append(buf)
            buf = ""
    if buf.strip():
        out.append(buf)
    return [x for x in out if CJK.search(x)]


def n(s: str) -> int:
    return len(CJK.findall(s))


def apply_one(text: str, plan: dict) -> tuple[str, list[str]]:
    paras = [x for x in text.split("\n") if x.strip()]
    sent_paras = [split_keep(p) for p in paras]
    flat = [(pi, si, s) for pi, ps in enumerate(sent_paras) for si, s in enumerate(ps)]
    msgs = []

    # merge：编号按 flat 顺序，仅允许同段相邻
    used: set[int] = set()
    merged_at: dict[tuple[int, int], str] = {}
    for pair in plan.get("merge", []):
        try:
            a, b = int(pair[0]), int(pair[1])
        except Exception:
            continue
        if b != a + 1 or a < 0 or b >= len(flat):
            msgs.append("merge %s 跳过（非相邻）" % pair)
            continue
        if a in used or b in used:
            msgs.append("merge %s 跳过（重复占用）" % pair)
            continue
        if flat[a][0] != flat[b][0]:
            msgs.append("merge %s 跳过（跨段）" % pair)
            continue
        sa, sb = flat[a][2], flat[b][2]
        qa = any(ch in sa for ch in Q)
        qb = any(ch in sb for ch in Q)
        if qa != qb:
            msgs.append("merge %s 跳过（叙述与对话混并会抬高对话占比）" % pair)
            continue
        if not sa.rstrip().endswith("。"):
            msgs.append("merge %s 跳过（前句非句号）" % pair)
            continue
        used |= {a, b}
        merged_at[(flat[a][0], flat[a][1])] = sa.rstrip()[:-1] + "，" + sb

    # rewrite：编号指原始句；若该句已被合并则忽略
    rew = {int(k): v for k, v in (plan.get("rewrite") or {}).items()
           if str(k).lstrip("-").isdigit()}
    # split：[[原始句号, 第几处逗号(1起)]] —— 在该逗号处断成两句（逗号→句号）
    spl: dict[int, int] = {}
    for it in (plan.get("split") or []):
        try:
            sid, k = int(it[0]), int(it[1])
        except Exception:
            continue
        if sid in used:
            msgs.append("split %s 跳过（该句已被 merge）" % sid)
            continue
        spl[sid] = k
    if "--no-agent-split" in sys.argv:
        spl = {}
    out_paras: list[list[str]] = []
    for pi, ps in enumerate(sent_paras):
        cur: list[str] = []
        for si, s in enumerate(ps):
            gid = len([1 for p2, s2, _ in flat[:0]])  # 占位，避免误用
            idx = next(k for k, (p2, s2, _) in enumerate(flat) if p2 == pi and s2 == si)
            if (pi, si) in merged_at:
                cur.append(merged_at[(pi, si)])
                continue
            if idx in used:
                continue          # 作为 merge 的第二句已被并走
            body = rew.get(idx, s)
            if idx in spl:
                pos = [i for i, c in enumerate(body) if c in "，；"]
                k = spl[idx]
                if 1 <= k <= len(pos):
                    cut = pos[k - 1]
                    body = body[:cut] + "。" + body[cut + 1:]
                else:
                    msgs.append("split #%d 第%d个逗号不存在" % (idx, k))
            cur.append(body)
        if cur:
            out_paras.append(cur)
    return "\n\n".join("".join(ps) for ps in out_paras) + "\n", msgs


def shape(t: str) -> dict:
    L = [n(s) for p in t.split("\n") if p.strip() for s in split_keep(p)]
    m = st.mean(L)
    return {"n": len(L), "mean": m, "sd": st.pstdev(L),
            "long": sum(1 for x in L if x >= 40) / len(L),
            "short": sum(1 for x in L if x <= 15) / len(L), "cjk": sum(L)}


Q = chr(0x201c) + chr(0x201d) + chr(0x300c) + chr(0x300d)
SHORT_WANT = 0.28          # R354：短句目标占比，--short-want 可覆盖
MERGE_CAP = 56             # R355：合并上限（纯测量用，--merge-cap 可覆盖）
LONG_WANT = 24.5           # R355：auto_long 的目标均长（纯测量用，--long-want 可覆盖）


def depth_at(s, i):
    """s[i] 之前是否在引号内（深度>0 就不许在此断句，否则尾段只含收引号会被算成对话）。"""
    d = 0
    for ch in s[:i]:
        if ch in chr(0x201c) + chr(0x300c):
            d += 1
        elif ch in chr(0x201d) + chr(0x300d):
            d = max(0, d - 1)
    return d


def ent_pats(ent):
    """entities.json 是 {文件名: {物品名: [写法...]}}；递归取**全部写法含别名**。"""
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


def ent_hits(flat, ent):
    if not ent:
        return []
    out = []
    groups = ent if all(isinstance(v, (list, dict)) and not isinstance(v, str)
                        for v in ent.values()) else {}
    for _n, pats in (groups.items() if groups else {}):
        pl = ent_pats(pats) + ([_n] if isinstance(_n, str) else [])
        hits = [i for i, x in enumerate(flat) if any(re.search(re.escape(pp), x) for pp in pl)]
        if hits:
            out.append(hits)
    if not out:                      # 传进来的是单件字典
        pl = ent_pats(ent)
        hits = [i for i, x in enumerate(flat) if any(re.search(re.escape(pp), x) for pp in pl)]
        if hits:
            out.append(hits)
    return out


def gap_ok(hits, n):
    for hs in hits:
        if hs and n - 1 - hs[-1] > 9:
            return False
        for a, b in zip(hs, hs[1:]):
            if b - a > 9:
                return False
    return True


def split_safe(flat, i, hits):
    """在第 i 句上切一刀会不会把某组的回访间隔顶过 9 句。"""
    for hs in hits:
        before = max([h for h in hs if h <= i], default=None)
        after = min([h for h in hs if h > i], default=None)
        if before is not None and after is not None and after - before >= 9:
            return False
        if before is None and after is not None and after <= 0:
            return False
    return True

def auto_long(text: str, want_mean: float = None, limit: int = 80) -> tuple[str, int]:
    """确定性提均长：把相邻两句用逗号并起来（算术活，与 auto_short 对称）。"""
    want_mean = LONG_WANT if want_mean is None else want_mean
    paras = [x for x in text.split(chr(10)) if x.strip()]
    lists = [split_keep(p) for p in paras]
    added = 0
    for _ in range(limit):
        L = [x for ps in lists for x in ps]
        if not L or st.mean([n(x) for x in L]) >= want_mean:
            break
        best = None
        for pi, ps in enumerate(lists):
            for si in range(len(ps) - 1):
                a, b = ps[si], ps[si + 1]
                if any(c in a + b for c in Q) or not a.rstrip().endswith('。'):
                    continue
                c = n(a) + n(b)
                if c <= MERGE_CAP and (best is None or c > best[4]):
                    best = (pi, si, a, b, c)
        if not best:
            break
        pi, si, a, b, _ = best
        lists[pi][si:si + 2] = [a.rstrip()[:-1] + '，' + b]
        added += 1
    return "\n\n".join("".join(ps) for ps in lists if ps) + "\n", added


def auto_short(text: str, want: float = 0.28, limit: int = 60,
               ent: dict | None = None) -> tuple[str, int]:
    """确定性补短句：在逗号处断开，使前半句 ≤15 字。

    分工理由：**长句放哪儿是语义问题**（交给 agent 的计划），
    **短句够不够是算术问题**（交给脚本）。R344 的 20 次派单失败正是因为
    让 agent 自己数这些数；这里把它彻底拿掉。
    """
    paras = [x for x in text.split("\n") if x.strip()]
    lists = [split_keep(p) for p in paras]
    added = 0
    for _ in range(limit):
        L = [s for ps in lists for s in ps]
        if not L:
            break
        if sum(1 for x in L if n(x) <= 15) / len(L) >= want:
            break
        hits = ent_hits(L, ent)
        best = None
        for pi, ps in enumerate(lists):
            for si, s in enumerate(ps):
                if n(s) < 12:
                    continue
                gi = next(k for k in range(len(L)) if L[k] is s)
                if not split_safe(L, gi, hits):
                    continue
                for ci, ch in enumerate(s):
                    if ch not in "，；":
                        continue
                    if depth_at(s, ci) != 0:
                        continue
                    a, b = s[:ci] + "。", s[ci + 1:]
                    if n(a) <= 15 and n(b) >= 4:
                        if best is None:
                            best = (pi, si, a, b, n(a))
                        elif n(a) < best[4]:
                            best = (pi, si, a, b, n(a))
                        break
        if not best:
            break
        pi, si, a, b, _ = best
        lists[pi][si:si + 1] = [a, b]
        added += 1
    return "\n\n".join("".join(ps) for ps in lists if ps) + "\n", added


def dial_ratio(flat):
    tot = sum(n(x) for x in flat) or 1
    d = sum(n(x) for x in flat if chr(0x201c) in x or chr(0x300c) in x)
    return d / tot


def repair_dial(text, cap=0.30, limit=60):
    """dial = 含“的句子汉字/总汉字。把**收引号之后**的部分断开就移出对话池。"""
    done = 0
    for _ in range(limit):
        paras = [x for x in text.split(chr(10)) if x.strip()]
        lists = [split_keep(x) for x in paras]
        flat = [x for ps in lists for x in ps]
        if dial_ratio(flat) <= cap:
            return text, done
        best = None
        for pi, ps in enumerate(lists):
            for si, cur in enumerate(ps):
                if not (chr(0x201c) in cur or chr(0x300c) in cur):
                    continue
                for ci, ch in enumerate(cur):
                    if ch not in "，；":
                        continue
                    a, b = cur[:ci] + "。", cur[ci + 1:]
                    if not (chr(0x201c) in a or chr(0x300c) in a):
                        continue
                    if chr(0x201c) in b or chr(0x300c) in b:
                        continue
                    if n(b) < 6 or n(a) < 6:
                        continue
                    if best is None or n(b) > n(best[3]):
                        best = (pi, si, a, b)
        if not best:
            return text, done
        pi, si, a, b = best
        lists[pi][si:si + 1] = [a, b]
        text = "\n\n".join("".join(ps) for ps in lists if ps) + "\n"
        done += 1
    return text, done

def repair_ent(text, ent, limit=40):
    """用门本身当判据就地修复回访间隔（合并间隔内的相邻句）。"""
    import path_check as P
    P.g.ENT = {"x.md": ent or {}}
    fixed = 0
    for _ in range(limit):
        r = P.check_one("x.md", text, "A")
        bad = [f for f in r["fails"] if ("最大间隔" in f or "末次到结尾" in f)]
        if not bad:
            return text, fixed
        flat = [x for p2 in text.split(chr(10)) if p2.strip() for x in split_keep(p2)]
        hits = ent_hits(flat, ent)
        # 找最长的组内间隔，并在其中合并两句
        worst, wg = None, -1
        for hs in hits:
            for a, b in zip(hs, hs[1:]):
                if b - a > wg:
                    wg, worst = b - a, (a, b)
        paras = [x for x in text.split(chr(10)) if x.strip()]
        lists = [split_keep(x) for x in paras]
        idx = 0
        done = False
        if worst:
            a, b = worst
            for pi, ps in enumerate(lists):
                for si in range(len(ps) - 1):
                    if a < idx <= b - 1 and idx == si + sum(len(lists[k]) for k in range(pi)):
                        pass
                    idx2 = si + sum(len(lists[k]) for k in range(pi))
                    if a <= idx2 and idx2 + 1 <= b - 1:
                        sa, sb = ps[si], ps[si + 1]
                        if (any(c in sa for c in Q) == any(c in sb for c in Q)
                                and sa.rstrip().endswith("。") and n(sa) + n(sb) <= 60):
                            lists[pi][si:si + 2] = [sa.rstrip()[:-1] + "，" + sb]
                            done = True
                            break
                if done:
                    break
        if not done:
            # 末次到结尾：在尾部合并
            for pi in range(len(lists) - 1, -1, -1):
                ps = lists[pi]
                for si in range(len(ps) - 2, -1, -1):
                    sa, sb = ps[si], ps[si + 1]
                    if (any(c in sa for c in Q) == any(c in sb for c in Q)
                            and sa.rstrip().endswith("。") and n(sa) + n(sb) <= 60):
                        lists[pi][si:si + 2] = [sa.rstrip()[:-1] + "，" + sb]
                        done = True
                        break
                if done:
                    break
        if not done:
            return text, fixed
        text = chr(10).join(chr(10).join("".join(ps) for ps in lists).split(chr(10))) if False else None
        text = "\n\n".join("".join(ps) for ps in lists if ps) + "\n"
        fixed += 1
    return text, fixed

def main() -> int:
    global SHORT_WANT, MERGE_CAP
    global LONG_WANT
    if "--long-want" in sys.argv:
        LONG_WANT = float(sys.argv[sys.argv.index("--long-want") + 1])
    if "--merge-cap" in sys.argv:
        MERGE_CAP = int(sys.argv[sys.argv.index("--merge-cap") + 1])
    if "--short-want" in sys.argv:
        SHORT_WANT = float(sys.argv[sys.argv.index("--short-want") + 1])
    src = ROOT / (sys.argv[sys.argv.index("--src") + 1] if "--src" in sys.argv
                  else "results/gen_v9/q")
    pdir = ROOT / (sys.argv[sys.argv.index("--plan") + 1] if "--plan" in sys.argv
                   else "results/plan_out")
    dst = ROOT / (sys.argv[sys.argv.index("--dst") + 1] if "--dst" in sys.argv
                  else "results/gen_v9/pf")
    dst.mkdir(parents=True, exist_ok=True)
    ENT = None
    if (src / "entities.json").exists():
        ENT = json.loads((src / "entities.json").read_text(encoding="utf-8"))
    print("%-8s %6s %5s %6s %8s %7s %8s %8s" %
          ("件", "汉字", "句数", "前SD", "后SD", "≥40", "≤15", "均长"))
    for p in sorted(src.glob("*.md")):
        pf = pdir / (p.stem + ".json")
        if not pf.exists():
            print("%-8s 缺计划" % p.stem)
            continue
        try:
            plan = json.loads(pf.read_text(encoding="utf-8"))
        except Exception as e:
            print("%-8s 计划解析失败：%s" % (p.stem, e))
            continue
        t = p.read_text(encoding="utf-8")
        ent_one = ENT.get(p.name, ENT) if isinstance(ENT, dict) else None
        before = shape(t)
        if "--use-rewrite" not in sys.argv:
            plan = dict(plan)
            plan["rewrite"] = {}
        out, msgs = apply_one(t, plan)
        if "--auto-long" in sys.argv:
            out, added2 = auto_long(out)
            if added2:
                msgs.append("脚本补长句 %d" % added2)
        if "--auto-short" in sys.argv:
            out, added = auto_short(out, want=SHORT_WANT, ent=ent_one)
            if added:
                msgs.append("脚本补短句 %d" % added)
        if "--repair-dial" in sys.argv:
            out, dd = repair_dial(out)
            if dd:
                msgs.append("降对话占比 %d" % dd)
        if "--repair-ent" in sys.argv:
            out, fx = repair_ent(out, ent_one)
            if fx:
                msgs.append("修复回访 %d" % fx)
        after = shape(out)
        (dst / p.name).write_text(out, encoding="utf-8", newline="")
        print("%-8s %6d %5d %6.2f %8.2f %7.3f %8.3f %8.2f  %s"
              % (p.stem, after["cjk"], after["n"], before["sd"], after["sd"],
                 after["long"], after["short"], after["mean"],
                 ("；".join(msgs[:2]) if msgs else "")))
    if (src / "entities.json").exists():
        (dst / "entities.json").write_text(
            (src / "entities.json").read_text(encoding="utf-8"), encoding="utf-8", newline="")
    print("→ %s" % dst)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
