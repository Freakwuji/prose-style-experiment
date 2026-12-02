# -*- coding: utf-8 -*-
"""v3.2 形态① + 形态②：两臂互比 2AFC × 判者灵敏度阶梯。

## 为什么
R2/R3/R4 三次 4 选 1（2 真 + 旧臂 + 新臂）都是 `b+c=0`：判者 100% 全中，McNemar 分母恒为 0。
`plans/00-goal.md` §V3.9 已登记 **v3.2**（用户 2026-12-02 批准），新增两个形态：

  ① 两臂互比 2AFC：只给两段伪作，问「哪一段更接近刘慈欣的文风」→ 天然有分母。
  ② 判者灵敏度阶梯：同一题在多个判者档位上各跑一遍 → 报「哪一档开始出现偏好」，只作检出限读。

## 两种条件
  arm ：c 臂 vs t 臂（两段都是 qwen-flash 生成，只差一行 prompt）→ 形态① 的主测量
  ctrl：真品 vs t 臂（对照片）→ 校验该档判者**还看得见真人**；若 ctrl 也塌了，
        说明该档判者无能，arm 条件的「无偏好」不能解释为「两臂一样好」

## 用法
    python code/pair_r27b.py --plan
    python code/pair_r27b.py --run --tiers deepseek-flash,qwen-27b,glm,qwen-flash --key-file <key>
    python code/pair_r27b.py --score results/pair_r27b.json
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
import zlib
from math import comb
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
import gate_axes as G  # noqa: E402

SPEC = ROOT / "results" / "eval_specs" / "r27b.json"
OUT = ROOT / "results" / "pair_r27b.json"
API = "https://maas.whu.edu.cn/v1/chat/completions"
EFFORT = "none"
TIERS = ["deepseek-flash", "qwen-27b", "glm", "qwen-flash"]

SYS = ("你是中文科幻小说的资深读者。用户给你两段中文科幻正文（长度相近），"
       "请只凭**文风**判断，不要依据题材、设定、人名。只输出一个字母（A 或 B），不要解释。")
Q_ARM = "这两段里，哪一段的文风更接近刘慈欣？只输出一个字母（A/B）："
Q_CTRL = "这两段里，哪一段更接近刘慈欣的文风？只输出一个字母（A/B）："


def read_key(p: Path) -> str:
    for line in p.read_text(encoding="utf-8-sig").splitlines():
        s = line.strip()
        if s and not s.startswith("#"):
            return s
    raise SystemExit(f"!! {p} 里没有可用的 key 行")


def items() -> list[dict]:
    """每个题号造两对：arm = (c, t)，ctrl = (真0, t)。"""
    spec = json.loads(SPEC.read_text(encoding="utf-8"))
    out = []
    for it in spec["items"]:
        o = it["options"]
        real = [x for x in o if x["arm"] == "刘慈欣"]
        c = [x for x in o if x["arm"] == "r27·c"]
        t = [x for x in o if x["arm"] == "r27·t"]
        if not (real and c and t):
            raise SystemExit(f"!! {it['id']} 缺格：真{len(real)} c{len(c)} t{len(t)}")
        out.append({"kind": "arm", "qid": it["id"], "a": c[0]["file"],
                    "b": t[0]["file"], "correct": "B"})     # 若未翻转，B = t 臂
        out.append({"kind": "ctrl", "qid": it["id"], "a": real[0]["file"],
                    "b": t[0]["file"], "correct": "A"})
    return out


def ask(tier: str, key: str, a: str, b: str, q: str,
        pace: float = 2.0, retries: int = 5) -> str:
    prompt = f"【第 A 段】\n{a.strip()}\n\n【第 B 段】\n{b.strip()}\n\n{q}"
    body = json.dumps({"model": tier, "temperature": 0, "reasoning_effort": EFFORT,
                       "max_tokens": 32,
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
            with urllib.request.urlopen(req, timeout=240) as r:
                d = json.loads(r.read().decode("utf-8"))
            return (d["choices"][0]["message"]["content"] or "").strip()
        except Exception as e:                       # noqa: BLE001
            last = f"{type(e).__name__}: {e}"
            wait = pace * (k + 1)
            if isinstance(e, urllib.error.HTTPError):
                try:
                    t = e.read().decode("utf-8", "replace")
                    last += " " + t[:140]
                    if e.code == 429:
                        wait = max(wait, 65.0)
                except Exception:                    # noqa: BLE001
                    pass
            if k == retries - 1:
                break
            print(f"      … 重试 {k+1}（{wait:.0f}s）：{last[:90]}")
            time.sleep(wait)
    raise RuntimeError(last)


def run(tiers: list[str], key: str, pace: float, kinds: set[str]) -> int:
    xs = [x for x in items() if x["kind"] in kinds]
    doc = {"tag": "r27b-pair", "note": "v3.2 形态①+②：两臂互比 2AFC × 判者灵敏度阶梯。"
                                     "arm=c vs t（主测量）；ctrl=真 vs t（判者能力校验）。",
           "effort": EFFORT, "tiers": tiers, "runs": {}}
    if OUT.exists():
        old = json.loads(OUT.read_text(encoding="utf-8"))
        if old.get("tag") != "r27b-pair":
            raise SystemExit(f"!! {OUT.name} 不是本任务产物（tag={old.get('tag')!r}），拒绝续跑")
        doc["runs"] = old.get("runs", {})
        print(f"（续跑：已完成档位 {sorted(doc['runs'])}）")
    for tier in tiers:
        rec = doc["runs"].get(tier, {"answers": {}})
        doc["runs"][tier] = rec
        print(f"\n== 档位 {tier} ==")
        for it in xs:
            k = f"{it['kind']}|{it['qid']}"
            if (rec["answers"].get(k) or {}).get("letter") in list("AB"):
                continue
            a = G.read_any(ROOT / it["a"])
            b = G.read_any(ROOT / it["b"])
            flip = random.Random(zlib.crc32((tier + k).encode())).random() < 0.5
            A, B = (b, a) if flip else (a, b)
            raw = ask(tier, key, A, B, Q_ARM if it["kind"] == "arm" else Q_CTRL, pace)
            m = re.search(r"[AB]", raw.upper())
            let = m.group(0) if m else "?"
            # 未翻转：A=第一段（arm 条件里是 c，ctrl 条件里是真人）
            picked = "?" if let == "?" else (("第二段" if flip else "第一段") if let == "A"
                                            else ("第一段" if flip else "第二段"))
            rec["answers"][k] = {"letter": let, "flipped": flip, "picked": picked}
            tgt = "t" if it["kind"] == "arm" else ("真" if picked == "第一段" else "t")
            print(f"  {k:<12} {let} → 选中 {tgt}")
            OUT.parent.mkdir(parents=True, exist_ok=True)
            OUT.write_text(json.dumps(doc, ensure_ascii=False, indent=1), encoding="utf-8")
            time.sleep(pace)
    OUT.write_text(json.dumps(doc, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"\n→ {OUT.relative_to(ROOT)}")
    return score(OUT)


def binom_two(k: int, n: int, p: float = 0.5) -> float:
    """双侧精确二项 p（按两倍小尾，截断到 1）。"""
    if n == 0:
        return 1.0
    pmf = [comb(n, i) * p ** i * (1 - p) ** (n - i) for i in range(n + 1)]
    lo = sum(pmf[:k + 1])
    hi = sum(pmf[k:])
    return min(1.0, 2 * min(lo, hi))


def wilson(k: int, n: int, z: float = 1.96) -> tuple[float, float]:
    if n == 0:
        return (0.0, 1.0)
    p, d = k / n, 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * ((p * (1 - p) / n + z * z / (4 * n * n)) ** 0.5) / d
    return (max(0.0, c - h), min(1.0, c + h))


def score(path: Path) -> int:
    doc = json.loads(path.read_text(encoding="utf-8"))
    print("\n=== v3.2 形态①（两臂互比）与形态②（灵敏度阶梯）===")
    print(f"{'判者档位':<16}{'arm: t 被选':<22}{'二项 p':>9}   {'ctrl: 真人被选':<22}{'读法'}")
    ladder = []
    for tier in doc["tiers"]:
        rec = doc["runs"].get(tier)
        if not rec:
            continue
        n_arm = t_arm = 0
        n_ctrl = real_ctrl = 0
        for k, v in rec["answers"].items():
            kind = k.split("|")[0]
            if v.get("letter") not in list("AB"):
                continue
            first = v["picked"] == "第一段"
            if kind == "arm":
                n_arm += 1
                # arm: 第一段=c, 第二段=t（构造时固定），翻转只影响字母映射
                t_arm += int(not first)
            else:
                n_ctrl += 1
                real_ctrl += int(first)
        if n_arm:
            p = binom_two(t_arm, n_arm)
            lo, hi = wilson(t_arm, n_arm)
            win = "t 更接近（有偏好）" if (t_arm / n_arm > .5 and p < .05) else (
                "c 更接近（反向）" if p < .05 else "无显著偏好")
            ladder.append((tier, t_arm, n_arm, p, win, real_ctrl, n_ctrl))
            print(f"{tier:<16}{f'{t_arm}/{n_arm} = {t_arm/n_arm:.1%}':<22}{p:>9.4f}   "
                  f"{f'{real_ctrl}/{n_ctrl} = {real_ctrl/n_ctrl:.1%}' if n_ctrl else '—':<22}{win}")
    print("\n读法（§V3.9 v3.2）：")
    print("  · arm 条件 = 形态①，是**唯一**能给出「两臂谁更接近」的测量；二项 p<0.05 且 >50% 才算有偏好。")
    print("  · ctrl 条件 = 判者能力校验：某档 ctrl 也塌了（≈50%），该档的 arm「无偏好」不可读作「两臂一样好」。")
    print("  · 形态②只报**哪一档开始出现偏好**，属检出限，不得当「模仿质量」结论。")
    print("  · 独立性缺陷：每臂只有 4 份独立素材、12 对里各复用 3 次；有效独立对数 ≈4，p 值偏乐观。")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--plan", action="store_true")
    ap.add_argument("--run", action="store_true")
    ap.add_argument("--tiers", default=",".join(TIERS))
    ap.add_argument("--key-file", default="")
    ap.add_argument("--pace", type=float, default=2.0)
    ap.add_argument("--kinds", default="arm,ctrl", help="只跑哪些条件：arm / ctrl")
    ap.add_argument("--score", default="")
    a = ap.parse_args()
    if a.plan:
        xs = items()
        print(f"共 {len(xs)} 对（arm 12 + ctrl 12）；档位 {TIERS}；"
              f"总调用 {len(xs) * len(TIERS)}")
        for x in xs[:4]:
            print(f"  {x['kind']:<5}{x['qid']}  A={Path(x['a']).name}  B={Path(x['b']).name}")
        return 0
    if a.score:
        return score(Path(a.score))
    if a.run:
        return run([t.strip() for t in a.tiers.split(",") if t.strip()],
                   read_key(Path(a.key_file)), a.pace,
                   {k.strip() for k in a.kinds.split(",") if k.strip()})
    ap.print_help()
    return 0


if __name__ == "__main__":
    sys.exit(main())
