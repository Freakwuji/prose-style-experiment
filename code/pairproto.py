# -*- coding: utf-8 -*-
"""配对实验协议（把今天踩过的坑变成默认行为）。

默认强制：
  1. 等长：所有样本截到同一汉字数（句末切）；
  2. 双向：每对 AB/BA 各跑一次，重复 reps 次；
  3. A/A 基线：正式比较前先跑同文对照，报「A 位默认率」；
  4. cap=512（官方 deepseek-flash 是思考型，cap=64 会返回空）；
  5. 空响应不入库；聚合一律离线从缓存算；
  6. 主读数是 B 位胜率（A/A 基线接近 100% 时，只有 B 位是内容信号）。

用法：
  python code/pairproto.py aa  <文件...>            # 先跑 A/A 基线
  python code/pairproto.py run <文件...> [--reps 4] [--tag x]
  python code/pairproto.py tally <tag>
"""
from __future__ import annotations

import json
import sys
import time
from itertools import combinations
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8")

import program_r53 as P                                    # noqa: E402
from metrics import n_chars                                # noqa: E402

CAP = 512
RES = ROOT / "results"


def cut_to(t: str, target: int) -> str:
    """截到不超过 target 个汉字，尽量在句末断开。"""
    t = t.strip()
    if n_chars(t) <= target:
        return t
    sents, cur = [], ""
    for ch in t:
        cur += ch
        if ch in "。！？…":
            sents.append(cur)
            cur = ""
    if cur:
        sents.append(cur)
    acc, keep = 0, []
    for s in sents:
        k = n_chars(s)
        if acc + k > target:
            break
        keep.append(s)
        acc += k
    return "".join(keep).strip()


def equalize(paths: list[Path], target: int | None = None) -> dict[str, str]:
    raw = {p.stem: p.read_text(encoding="utf-8-sig", errors="replace") for p in paths}
    if not raw:
        raise SystemExit("没有样本")
    n = target or min(n_chars(t) for t in raw.values())
    out = {k: cut_to(t, n) for k, t in raw.items()}
    bad = {k: n_chars(v) for k, v in out.items() if n_chars(v) < n * 0.9}
    if bad:
        print(f"  [警告] 这些样本截断后明显偏短：{bad}")
    return out


def store_path(tag: str) -> Path:
    return RES / f"pairproto_{tag}.json"


def load(tag: str) -> dict:
    p = store_path(tag)
    if p.exists():
        try:
            d = json.loads(p.read_text(encoding="utf-8"))
            if d.get("tag") == tag:
                return d
        except Exception:                                  # noqa: BLE001
            pass
    return {"tag": tag, "aa": {}, "data": {}}


def save(d: dict) -> None:
    store_path(d["tag"]).write_text(json.dumps(d, ensure_ascii=False, indent=1),
                                    encoding="utf-8")


def ask_pair(x: str, y: str, frame: str) -> str | None:
    prompt = f"{P.FRAMES[frame]}\n\n【A】\n{x}\n\n【B】\n{y}"
    pick = P.letter(P.ask(prompt, cap=CAP))
    return pick if pick in ("A", "B") else None


def aa(paths: list[Path], tag: str, reps: int = 3, frame: str = "L") -> int:
    """同文对照：两侧同一段，测「A 位默认率」。"""
    d = load(tag)
    T = equalize(paths)
    for k, t in T.items():
        for order in ("AB", "BA"):
            for rep in range(reps):
                ck = f"{k}|{order}|{rep}"
                if ck in d["aa"]:
                    continue
                pick = (ask_pair(t, t, frame) if order == "AB" else ask_pair(t, t, frame))
                if pick is None:
                    print("  [skip]", ck)
                    continue
                d["aa"][ck] = pick
                save(d)
                time.sleep(1.2)
    vals = list(d["aa"].values())
    if not vals:
        print("A/A 无数据")
        return 0
    a = sum(1 for v in vals if v == "A")
    print(f"A/A 同文 n={len(vals)}：答 A {a}（{a/len(vals):.1%}）、答 B {len(vals)-a}")
    print("→ 若 A 率 >80%，则合并胜率不可用作主读数，只能报 B 位胜率。")
    return 0


def run(paths: list[Path], tag: str, reps: int = 4, frame: str = "L") -> int:
    d = load(tag)
    T = equalize(paths)
    print("等长后汉字数：", {k: n_chars(v) for k, v in T.items()})
    pairs = list(combinations(sorted(T), 2))
    todo = [(a, b, rep, o) for a, b in pairs for rep in range(reps) for o in ("AB", "BA")]
    print(f"配对 {len(pairs)}  待跑 {len(todo)}")
    done = 0
    for a, b, rep, o in todo:
        ck = f"{a}__{b}|rep{rep}|{o}"
        if ck in d["data"]:
            continue
        x, y = (T[a], T[b]) if o == "AB" else (T[b], T[a])
        pick = ask_pair(x, y, frame)
        if pick is None:
            print("  [skip]", ck)
            continue
        d["data"][ck] = {"a": a, "b": b, "rep": rep, "order": o, "pick": pick}
        done += 1
        if done % 4 == 0:
            save(d)
            print(f"  …{done}")
        time.sleep(1.2)
    save(d)
    print(f"新增 {done}")
    return 0


def tally(tag: str) -> int:
    from scipy.stats import binomtest

    d = load(tag)
    rows = list(d["data"].values())
    if not rows:
        print("没有配对数据")
        return 0
    aa_a = [v for v in d["aa"].values()]
    base = (sum(1 for v in aa_a if v == "A") / len(aa_a)) if aa_a else None
    names = sorted({r["a"] for r in rows} | {r["b"] for r in rows})
    win = {k: [0, 0] for k in names}
    asB = {k: [0, 0] for k in names}
    for r in rows:
        a, b = r["a"], r["b"]
        a_won = (r["pick"] == "A") if r["order"] == "AB" else (r["pick"] == "B")
        item_b = b if r["order"] == "AB" else a
        for item, won in ((a, a_won), (b, not a_won)):
            win[item][0] += won
            win[item][1] += 1
        asB[item_b][0] += (r["pick"] == "B")
        asB[item_b][1] += 1
    print(f"读数 {len(rows)}"
          + (f"；A/A 基线 A 率 {base:.1%}" if base is not None
             else "；[警告] 未跑 A/A 基线，合并胜率不可解释"))
    print(f"\n{'样本':10s}{'总胜率':>9s}{'B位胜率':>9s}{'B位n':>6s}")
    for k in sorted(names, key=lambda x: -(asB[x][0] / asB[x][1] if asB[x][1] else 0)):
        w, n = win[k]
        bw, bn = asB[k]
        print(f"{k:10s}{w/n:>9.1%}{(bw/bn if bn else 0):>9.1%}{bn:>6d}")
    print("\n成对结果：")
    for (a, b) in combinations(names, 2):
        rel = [r for r in rows if {r["a"], r["b"]} == {a, b}]
        if not rel:
            continue
        n = len(rel)
        w = sum(1 for r in rel
                if (r["pick"] == "A" and r["order"] == "AB" and r["a"] == a)
                or (r["pick"] == "B" and r["order"] == "BA" and r["a"] == a))
        est = w / n
        p = binomtest(w, n, .5, alternative="greater").pvalue
        print(f"  {a} 胜 {b}：{w}/{n} = {est:.1%}  p={p:.3f}")
    return 0


def main() -> int:
    if len(sys.argv) < 3:
        print(__doc__)
        return 1
    cmd = sys.argv[1]
    args = [a for a in sys.argv[2:] if not a.startswith("--")]
    tag = "default"
    reps = 4
    for a in sys.argv[2:]:
        if a.startswith("--tag"):
            tag = a.split("=", 1)[1] if "=" in a else "default"
        if a.startswith("--reps"):
            reps = int(a.split("=", 1)[1])
    paths = [Path(a) for a in args if Path(a).suffix == ".md"]
    if cmd == "aa":
        return aa(paths, tag, reps=min(reps, 3))
    if cmd == "run":
        return run(paths, tag, reps=reps)
    if cmd == "tally":
        return tally(args[0] if args else tag)
    print(__doc__)
    return 1


if __name__ == "__main__":
    sys.exit(main())
