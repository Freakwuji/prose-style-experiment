# -*- coding: utf-8 -*-
"""R18：滴定量表 —— 把判者的"真/伪"二值能力压成连续量表。

做法：把真人句子按比例 p 掺进伪作句子，p ∈ {0, .25, .5, .75, 1}，
单段呈现，问「这段文字是否出自刘慈欣已发表的作品？只回答『是』或『否』」。
若"是"率随 p 单调上升 → 判者有一个**可读的动态范围**，就能给任意文本一个"真人含量等价"分数。
12 题 × 5 档 = 60 次调用。
"""
from __future__ import annotations

import argparse
import json
import re
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
import gate_axes as G  # noqa: E402
from pair_r27b import API, EFFORT, SYS  # noqa: E402

EX = ROOT / "results" / "excerpts_r27b"
MIX = ROOT / "results" / "excerpts_r42"
OUT = ROOT / "results" / "judge_r42.json"
Q = "这段文字是否出自刘慈欣已发表的作品？只回答一个字：是 或 否。"
LEVELS = (0.0, .25, .5, .75, 1.0)


def sents(t: str) -> list[str]:
    out = [s.strip() for s in G.SENT.split(re.sub(r"\s+", "", t)) if s and G.CJK.search(s)]
    return out


def mix(real: str, fake: str, p: float, target: int = 480) -> str:
    rs, fs = sents(real), sents(fake)
    want_r = int(round(p * target))
    got_r = got_f = 0
    out: list[str] = []
    ri = fi = 0
    guard = 0
    while got_r + got_f < target and guard < 400:
        guard += 1
        take_real = (got_r < want_r and ri < len(rs)) or fi >= len(fs)
        if take_real:
            if ri >= len(rs):
                break
            s = rs[ri]; ri += 1
            got_r += len(G.CJK.findall(s)); out.append(s)
        else:
            s = fs[fi]; fi += 1
            got_f += len(G.CJK.findall(s)); out.append(s)
    return "".join(out)


def run(tier: str, key: str, pace: float) -> int:
    MIX.mkdir(parents=True, exist_ok=True)
    doc = {"tag": "r42", "tier": tier, "question": Q, "answers": {}}
    if OUT.exists():
        old = json.loads(OUT.read_text(encoding="utf-8"))
        if old.get("tag") != "r42":
            raise SystemExit("!! judge_r42.json 不是本任务产物")
        doc = old
    for qn in range(1, 13):
        qid = f"q{qn:02d}"
        real = (EX / f"r27b_{qid}_0.md").read_text(encoding="utf-8")
        fake = (EX / f"r27b_{qid}_3.md").read_text(encoding="utf-8")
        for p in LEVELS:
            k = f"{qid}|{p:.2f}"
            if (doc["answers"].get(k) or {}).get("ans") in ("是", "否"):
                continue
            txt = mix(real, fake, p)
            (MIX / f"r42_{qid}_p{int(p*100):03d}.md").write_text(txt, encoding="utf-8")
            body = json.dumps({"model": tier, "temperature": 0, "reasoning_effort": EFFORT,
                               "max_tokens": 8,
                               "messages": [{"role": "system", "content": SYS},
                                            {"role": "user", "content": f"{txt}\n\n{Q}"}]},
                              ensure_ascii=False).encode("utf-8")
            raw = ""
            import urllib.request
            for att in range(5):
                try:
                    req = urllib.request.Request(
                        API, data=body, headers={"Authorization": f"Bearer {key}",
                                                 "Content-Type": "application/json; charset=utf-8"})
                    with urllib.request.urlopen(req, timeout=240) as r:
                        raw = (json.loads(r.read().decode("utf-8"))["choices"][0]["message"]["content"] or "").strip()
                    break
                except Exception as e:                        # noqa: BLE001
                    wait = max(2.0 * (att + 1), 65.0 if "429" in str(e) else 0)
                    print(f"      … 重试（{wait:.0f}s）{type(e).__name__}")
                    time.sleep(wait)
            ans = "是" if raw.startswith("是") else ("否" if raw.startswith("否") else "?")
            doc["answers"][k] = {"ans": ans, "raw": raw[:20]}
            print(f"  {k} → {ans}")
            OUT.write_text(json.dumps(doc, ensure_ascii=False, indent=1), encoding="utf-8")
            time.sleep(pace)
    print(f"\n→ {OUT.relative_to(ROOT)}")
    return score()


ARMS = {
    "c": [EX / f"r27b_q{i:02d}_2.md" for i in range(1, 13)],
    "t": [EX / f"r27b_q{i:02d}_3.md" for i in range(1, 13)],
    "d": [ROOT / "results" / "excerpts_r28" / f"r28_d{i:02d}_0.md" for i in range(1, 7)],
    "q": [ROOT / "results" / "excerpts_r28" / f"r28_q{i:02d}_0.md" for i in range(1, 7)],
}


def judge_one(txt: str, tier: str, key: str) -> str:
    import urllib.request
    body = json.dumps({"model": tier, "temperature": 0, "reasoning_effort": EFFORT,
                       "max_tokens": 8,
                       "messages": [{"role": "system", "content": SYS},
                                    {"role": "user", "content": f"{txt}\n\n{Q}"}]},
                      ensure_ascii=False).encode("utf-8")
    for att in range(5):
        try:
            req = urllib.request.Request(
                API, data=body, headers={"Authorization": f"Bearer {key}",
                                         "Content-Type": "application/json; charset=utf-8"})
            with urllib.request.urlopen(req, timeout=240) as r:
                raw = (json.loads(r.read().decode("utf-8"))["choices"][0]["message"]["content"] or "").strip()
            return "是" if raw.startswith("是") else ("否" if raw.startswith("否") else "?")
        except Exception as e:                                # noqa: BLE001
            wait = max(2.0 * (att + 1), 65.0 if "429" in str(e) else 0)
            print(f"      … 重试（{wait:.0f}s）{type(e).__name__}")
            time.sleep(wait)
    return "?"


def run_arms(tier: str, key: str, pace: float) -> int:
    """R19：把同一探针用于四臂的**纯文本**（p=0），看得分（「是」率）能否分开臂。"""
    doc = {"tag": "r42arms", "tier": tier, "question": Q, "answers": {}}
    if OUT.exists():
        old = json.loads(OUT.read_text(encoding="utf-8"))
        if old.get("tag") == "r42arms":
            doc = old
    for arm, files in ARMS.items():
        for i, p in enumerate(files):
            if not p.exists():
                continue
            k = f"{arm}|{i+1:02d}"
            if (doc["answers"].get(k) or {}).get("ans") in ("是", "否"):
                continue
            ans = judge_one(p.read_text(encoding="utf-8"), tier, key)
            doc["answers"][k] = {"ans": ans}
            print(f"  {k} → {ans}")
            OUT.write_text(json.dumps(doc, ensure_ascii=False, indent=1), encoding="utf-8")
            time.sleep(pace)
    print(f"\n→ {OUT.relative_to(ROOT)}")
    print(f"\n=== R19 四臂在同一探针上的「是」率（校准表：纯伪作 0%，纯真人 75%）===")
    for arm in ARMS:
        vals = [v["ans"] for k, v in doc["answers"].items()
                if k.startswith(arm + "|") and v["ans"] in ("是", "否")]
        if vals:
            k = sum(1 for v in vals if v == "是")
            print(f"  {arm}: {k}/{len(vals)} = {k/len(vals):.1%}")
    return 0


def score() -> int:
    doc = json.loads(OUT.read_text(encoding="utf-8"))
    print(f"\n=== R18 滴定量表（判者 {doc['tier']}）===")
    print(f"{'真人含量 p':<12}{'答「是」':<12}{'比例':>7}")
    rates = {}
    for p in LEVELS:
        vals = [v["ans"] for k, v in doc["answers"].items()
                if k.endswith(f"|{p:.2f}") and v["ans"] in ("是", "否")]
        if not vals:
            continue
        k = sum(1 for v in vals if v == "是")
        rates[p] = k / len(vals)
        print(f"{p:<12.2f}{f'{k}/{len(vals)}':<12}{rates[p]:>7.1%}")
    ps = sorted(rates)
    mono = all(rates[a] <= rates[b] + 1e-9 for a, b in zip(ps, ps[1:]))
    rng = (rates[ps[-1]] - rates[ps[0]]) if ps else 0
    print(f"\n单调性：{'是' if mono else '否'}   动态范围：{rng:.1%}")
    print("可用条件（预注册）：单调 且 动态范围 ≥40% ⇒ 量表可读；否则判者的二值能力也无法压成连续量。")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--run", action="store_true")
    ap.add_argument("--tier", default="deepseek-flash")
    ap.add_argument("--key-file", default="")
    ap.add_argument("--pace", type=float, default=2.0)
    ap.add_argument("--score", action="store_true")
    ap.add_argument("--arms", action="store_true")
    a = ap.parse_args()
    if a.arms:
        k = next(l.strip() for l in Path(a.key_file).read_text(encoding="utf-8-sig").splitlines()
                 if l.strip() and not l.startswith("#"))
        return run_arms(a.tier, k, a.pace)
    if a.run:
        k = next(l.strip() for l in Path(a.key_file).read_text(encoding="utf-8-sig").splitlines()
                 if l.strip() and not l.startswith("#"))
        return run(a.tier, k, a.pace)
    if a.score:
        return score()
    ap.print_help()
    return 0


if __name__ == "__main__":
    sys.exit(main())
