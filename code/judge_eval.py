# -*- coding: utf-8 -*-
"""判者运行器 + 2A/2B 打分（`plans/00-goal.md` §V3.2 判据 2A/2B）。

## 它解决什么
`results/eval_specs/h5a.json` / `h5b.json` 是**题包**（谁写的、哪段是刘慈欣），
`results/eval_keys/*.json` 是**答案**。本脚本做三件事，且**只做这三件**：

1. **验包**（`--verify`）：题包自带的四道自检——
   · 四段汉字数极差 ≤15%（长度不能成为线索）；
   · 摘录里**不得出现作者名**（出现了就是「认名字」不是「认文风」）；
   · 同一题四段 10-gram 包含率 ≤10%（不许把同一篇的近邻段落当四个选项）；
   · 答案键的位置分布不得与题号同余（只诊断+报告，不改包）。
2. **跑判者**（`--judge N`）：每轮把四段**重新洗牌**后呈现（seed=轮次，
   打散位置偏置），判者只许回一个字母。
3. **打分**：2A 用精确二项检验（p0=0.25）+ Wilson 95% CI；
   2B 用 **McNemar 配对精确检验**（旧臂伪作被选 vs 新臂伪作被选）。

## 判者是 LLM，不是人（必须随结论一起报）
`plans/00-goal.md` 禁止花人评预算，因此本轮的「判者」是**大模型**。由此带两个已知限制：
- **2A 干净**：四段全是真人文本，与被测模型族无关，只回答「judge 有没有作者识别力」。
- **2B 有混淆**：伪作出自其他模型，而 judge 是本轮同一供应商的模型，
  「judge 认不出自家兄弟」和「伪作真的像」在 2B 里不可分离。结论必须带这条。
- 判者之间**不独立**（同一模型、同一提示，只有洗牌顺序不同），等价于「测一个模型多次」，
  不能当成多个独立人类判者汇总。

## 用法
    python code/judge_eval.py --task a --verify
    python code/judge_eval.py --task a --judge 2 --key-file <path> --out results/judge_h5a.json
    python code/judge_eval.py --task b --judge 2 --key-file <path> --out results/judge_h5b.json
    python code/judge_eval.py --task a --score results/judge_h5a.json   # 只重算，不联网
"""
from __future__ import annotations

import argparse
import json
import random
import re
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SPECS = ROOT / "results" / "eval_specs"
KEYS = ROOT / "results" / "eval_keys"
CJK = re.compile(r"[\u4e00-\u9fff]")
BANNED = ("刘慈欣", "何夕", "王晋康", "韩松")
API = "https://maas.whu.edu.cn/v1/chat/completions"
MODEL = "deepseek-flash"
EFFORT = "none"      # 关掉思维链：默认开着时本模型会先写 2–8k token 的 reasoning，答案反而被截断

SYS = ("你是中文科幻小说的资深读者。用户给你四段（都已被裁到相近长度）中文科幻正文，"
       "其中只有一段出自刘慈欣。请只凭**文风**判断——不要依据题材、设定、人名、"
       "或任何你觉得「像他的作品」的印象。只输出一个字母（A/B/C/D），不要解释。")


# ------------------------------------------------------------------ 工具
def read_key(p: Path) -> str:
    for line in p.read_text(encoding="utf-8-sig").splitlines():
        s = line.strip()
        if s and not s.startswith("#"):
            return s
    raise SystemExit(f"!! {p} 里没有可用的 key 行")


def n_cjk(t: str) -> int:
    return len(CJK.findall(t))


def shingles(t: str, k: int = 10) -> set[str]:
    s = "".join(CJK.findall(t))
    return {s[i:i + k] for i in range(max(len(s) - k, 0))}


def load_item(tag: str, qid: str, spec: dict) -> list[str]:
    it = next(i for i in spec["items"] if i["id"] == qid)
    return [(ROOT / o["file"]).read_text(encoding="utf-8-sig") for o in it["options"]]


# ------------------------------------------------------------------ 验包
def verify(tag: str) -> int:
    spec = json.loads((SPECS / f"h5{tag}.json").read_text(encoding="utf-8"))
    keys = json.loads((KEYS / f"h5{tag}.json").read_text(encoding="utf-8"))["keys"]
    bad = 0
    print(f"=== 验包 {tag}：{len(spec['items'])} 题 × {spec['n_options']} 段 ===")
    print(f"{'题':<6}{'汉字数':<28}{'极差/最长':>10}{'作者名?':>8}{'10gram 最大包含':>16}")
    pos = {a: [] for a in ("刘慈欣",)}
    for it in spec["items"]:
        q = it["id"]
        texts = [t for t in load_item(tag, q, spec)]
        counts = [n_cjk(t) for t in texts]
        gap = (max(counts) - min(counts)) / max(counts)
        names = [a for a in BANNED if any(a in t for t in texts)]
        sh = [shingles(t) for t in texts]
        worst = 0.0
        for i in range(len(sh)):
            for j in range(i + 1, len(sh)):
                if not sh[i] or not sh[j]:
                    continue
                worst = max(worst, len(sh[i] & sh[j]) / min(len(sh[i]), len(sh[j])))
        pos["刘慈欣"].append(keys[q].index("刘慈欣"))
        flags = []
        if gap > 0.15:
            flags.append("长度超差")
            bad += 1
        if names:
            flags.append("作者名泄漏")
            bad += 1
        if worst > 0.10:
            flags.append("段间重复")
            bad += 1
        print(f"{q:<6}{str(counts):<28}{gap:>9.1%}{','.join(names) or '无':>8}"
              f"{worst:>15.1%}  {' '.join(flags)}")
    dist = {p: pos["刘慈欣"].count(p) for p in sorted(set(pos["刘慈欣"]))}
    print(f"\n答案键位置分布（0 起）：{dist}")
    cyc = [p == (i % 4) for i, p in enumerate(pos["刘慈欣"])]
    print(f"位置 = 题号 mod 4 的比例：{sum(cyc)}/{len(cyc)}"
          f"（{sum(cyc)/len(cyc):.0%}；100% 说明洗牌是周期性的，只能靠「每题独立呈现」兜住）")
    print(f"\n验包结论：{'全部通过' if bad == 0 else f'{bad} 处问题'}")
    return 0 if bad == 0 else 1


# ------------------------------------------------------------------ 跑判者
def call(key: str, prompt: str, retries: int = 6, pace: float = 3.0) -> str:
    body = json.dumps({"model": MODEL, "temperature": 0,
                       "reasoning_effort": EFFORT,
                       "max_tokens": 32,   # 关掉推理后只需一个字母；不关时该模型会先写完 reasoning_content 再给 content
                       "messages": [{"role": "system", "content": SYS},
                                    {"role": "user", "content": prompt}]},
                      ensure_ascii=False).encode("utf-8")
    last = ""
    for k in range(retries):
        try:
            req = urllib.request.Request(
                API, data=body,
                headers={"Authorization": f"Bearer {key}",
                         "Content-Type": "application/json; charset=utf-8"})
            with urllib.request.urlopen(req, timeout=180) as r:
                d = json.loads(r.read().decode("utf-8"))
            return (d["choices"][0]["message"]["content"] or "").strip()
        except Exception as e:                       # noqa: BLE001
            last = f"{type(e).__name__}: {e}"
            wait = pace * (k + 1)
            if isinstance(e, urllib.error.HTTPError):
                try:
                    txt = e.read().decode("utf-8", "replace")
                    last += " " + txt[:200]
                    m = re.search(r"resets at:\s*(\S+)", txt)
                    if m:
                        last += f" (resets at {m.group(1)})"
                    if e.code == 429:
                        wait = max(wait, 65.0)     # 请求数配额的窗口按分钟量级
                except Exception:                    # noqa: BLE001
                    pass
            if k == retries - 1:
                break
            print(f"    … 重试 {k+1}/{retries-1}（{wait:.0f}s）：{last[:110]}")
            time.sleep(wait)
    raise RuntimeError(last)


def build_prompt(texts: list[str], question: str) -> str:
    parts = [f"【第 {chr(65+i)} 段】\n{t.strip()}" for i, t in enumerate(texts)]
    return ("\n\n".join(parts) +
            f"\n\n问题：{question}\n只输出一个字母（A/B/C/D）：")


def judge(tag: str, rounds: int, key: str, out: Path, pace: float = 3.0) -> int:
    spec = json.loads((SPECS / f"h5{tag}.json").read_text(encoding="utf-8"))
    keys = json.loads((KEYS / f"h5{tag}.json").read_text(encoding="utf-8"))["keys"]
    q = spec["question"]
    # 断点续跑：已答过的题不再花钱（配额是硬约束，别把已付的钱再付一次）
    prev: dict[int, dict] = {}
    if out.exists():
        try:
            old = json.loads(out.read_text(encoding="utf-8"))
            prev = {r["round"]: r for r in old.get("runs", [])}
            print(f"（续跑：{out.name} 已有轮次 {sorted(prev)}）")
        except Exception:                            # noqa: BLE001
            pass
    runs = []
    for r in range(rounds):
        rng = random.Random(1000 + r)              # 每轮换洗牌，打散位置偏置
        rec = prev.get(r, {"round": r, "answers": {}})
        rec.setdefault("answers", {})
        ok = sum(1 for a in rec["answers"].values() if a.get("letter") in "ABCD")
        print(f"\n-- 轮 {r}：已有 {ok}/{len(spec['items'])} 有效答案")
        for it in spec["items"]:
            qid = it["id"]
            old = rec["answers"].get(qid)
            if old and old.get("letter") in "ABCD":
                continue                            # 已答，跳过
            texts = load_item(tag, qid, spec)
            order = list(range(len(texts)))
            rng.shuffle(order)
            shown = [texts[i] for i in order]
            raw = call(key, build_prompt(shown, q), pace=pace)
            m = re.search(r"[ABCD]", raw.upper())
            letter = m.group(0) if m else "?"
            pick = order["ABCD".index(letter)] if letter != "?" else -1
            rec["answers"][qid] = {"raw": raw[:40], "letter": letter,
                                   "picked_idx": pick,
                                   "picked_arm": keys[qid][pick] if pick >= 0 else "?"}
            print(f"  r{r} {qid}: {letter} → {rec['answers'][qid]['picked_arm']}")
            doc_tmp = {"tag": tag, "model": MODEL, "temperature": 0, "effort": EFFORT,
                       "rounds": rounds,
                       "note": "判者为 LLM，非人类判者；同一模型多次运行，互不独立。"
                               "reasoning_effort=none（关思维链），单趟分类。",
                       "runs": runs + [rec]}
            out.parent.mkdir(parents=True, exist_ok=True)
            out.write_text(json.dumps(doc_tmp, ensure_ascii=False, indent=1),
                           encoding="utf-8")
            time.sleep(pace)
        runs.append(rec)
    doc = {"tag": tag, "model": MODEL, "temperature": 0, "effort": EFFORT,
           "rounds": rounds,
           "note": "判者为 LLM，非人类判者；同一模型多次运行，互不独立。"
                   "reasoning_effort=none（关思维链），单趟分类。",
           "runs": runs}
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(doc, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"\n→ {out}")
    return score(tag, out)


# ------------------------------------------------------------------ 打分
def wilson(k: int, n: int, z: float = 1.96) -> tuple[float, float]:
    if n == 0:
        return (0.0, 1.0)
    p = k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * ((p * (1 - p) / n + z * z / (4 * n * n)) ** 0.5) / d
    return (max(0.0, c - h), min(1.0, c + h))


def binom_ge(k: int, n: int, p: float) -> float:
    """P(X ≥ k)，X~Bin(n,p)，精确求和。"""
    from math import comb
    return sum(comb(n, i) * p ** i * (1 - p) ** (n - i) for i in range(k, n + 1))


def binom_two_sided(k: int, n: int, p: float) -> float:
    from math import comb
    obs = comb(n, k) * p ** k * (1 - p) ** (n - k)
    return min(1.0, sum(comb(n, i) * p ** i * (1 - p) ** (n - i)
                        for i in range(n + 1)
                        if comb(n, i) * p ** i * (1 - p) ** (n - i) <= obs * 1.000001))


def score(tag: str, path: Path) -> int:
    doc = json.loads(path.read_text(encoding="utf-8"))
    spec = json.loads((SPECS / f"h5{tag}.json").read_text(encoding="utf-8"))
    keys = json.loads((KEYS / f"h5{tag}.json").read_text(encoding="utf-8"))["keys"]
    n = len(spec["items"])
    print(f"\n=== 打分 {tag}（n={n}）===")
    if tag == "a":
        for rec in doc["runs"]:
            hit = sum(1 for q, a in rec["answers"].items()
                      if a["picked_arm"] == "刘慈欣")
            lo, hi = wilson(hit, n)
            p_ge = binom_ge(hit, n, 0.25)
            print(f"  轮 {rec['round']}：命中 {hit}/{n} = {hit/n:.1%}"
                  f"  95% CI [{lo:.1%}, {hi:.1%}]"
                  f"  P(X≥{hit}|p=0.25)={p_ge:.4f}"
                  f"  {'显著高于随机' if p_ge < 0.05 else '与随机不可区分'}")
        hits = [sum(1 for q, a in r["answers"].items()
                    if a["picked_arm"] == "刘慈欣") for r in doc["runs"]]
        print(f"  合计：{sum(hits)}/{n*len(doc['runs'])} = "
              f"{sum(hits)/(n*len(doc['runs'])):.1%}（判者不独立，仅作描述）")
    else:
        old, new = "r7·E", "r25·N4"
        tally = {"old": 0, "new": 0, "real": 0, "?": 0}
        for rec in doc["runs"]:
            for q, a in rec["answers"].items():
                arm = a["picked_arm"]
                if arm == old:
                    tally["old"] += 1
                elif arm == new:
                    tally["new"] += 1
                elif arm == "刘慈欣":
                    tally["real"] += 1
                else:
                    tally["?"] += 1
        print(f"  被选次数：旧臂伪作 {tally['old']}｜新臂伪作 {tally['new']}"
              f"｜真刘慈欣 {tally['real']}")
        b, c = tally["new"], tally["old"]
        if b + c == 0:
            print("  两臂都没被选中过 → McNemar 无信息（不是「都没骗过」，是「没测到」）")
        else:
            p = binom_two_sided(b, b + c, 0.5)
            print(f"  McNemar 精确检验（新臂 {b} vs 旧臂 {c}）：p={p:.4f}"
                  f"  {'显著' if p < 0.05 else '不显著'}")
        print("  ⚠ 混淆未解：伪作出自别的模型，判者是本供应商模型——"
              "「认不出自家兄弟」与「伪作真像」不可分离。")
    return 0


def main() -> int:
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:                                # noqa: BLE001
        pass
    ap = argparse.ArgumentParser()
    ap.add_argument("--task", choices=["a", "b"], required=True)
    ap.add_argument("--verify", action="store_true")
    ap.add_argument("--judge", type=int, default=0)
    ap.add_argument("--key-file", default="")
    ap.add_argument("--out", default="")
    ap.add_argument("--score", default="")
    a = ap.parse_args()

    if a.verify:
        return verify(a.task)
    if a.score:
        return score(a.task, Path(a.score))
    if a.judge:
        if not a.key_file:
            raise SystemExit("!! 需要 --key-file")
        out = Path(a.out or ROOT / "results" / f"judge_h5{a.task}.json")
        return judge(a.task, a.judge, read_key(Path(a.key_file)), out)
    ap.print_help()
    return 0


if __name__ == "__main__":
    sys.exit(main())
