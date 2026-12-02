# -*- coding: utf-8 -*-
"""R4-b 的 2B 单变量配对判者：r27b 题包（2 段真人 + r27·c + r27·t）。

c 与 t 同生成器（qwen-flash）、同温度、同 seed 段，**只差一行 prompt**（段末约束）。
所以这是严格单变量：判者在 c / t 之间的偏好，直接对应那一行 prompt 的效果。

复用 `code/judge_eval.py` 的 `call` / `read_key` / `wilson` / `binom_two_sided`，不另造判者口径。

用法：
    python code/judge_r27b.py --verify
    python code/judge_r27b.py --judge 1 --key-file <key> [--out results/judge_r27b.json]
    python code/judge_r27b.py --score results/judge_r27b.json
"""
from __future__ import annotations

import argparse
import json
import random
import re
import sys
import time
import zlib
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
import judge_eval as J  # noqa: E402

SPEC = ROOT / "results" / "eval_specs" / "r27b.json"
KEYS = ROOT / "results" / "eval_keys" / "r27b.json"
ARMS = ("r27·c", "r27·t")


def load() -> tuple[dict, dict]:
    return (json.loads(SPEC.read_text(encoding="utf-8")),
            json.loads(KEYS.read_text(encoding="utf-8")))


def verify() -> int:
    spec, keys = load()
    bad = 0
    print(f"=== 验包 r27b：{len(spec['items'])} 题 × 4 段 ===")
    print(f"{'题':<6}{'四段汉字数':<30}{'极差/最长':>10}{'作者名?':>8}{'10gram 最大':>12}")
    for it in spec["items"]:
        cnt = [J.n_cjk((ROOT / o["file"]).read_text(encoding="utf-8-sig"))
               for o in it["options"]]
        gap = (max(cnt) - min(cnt)) / max(cnt)
        names = [a for a in ("刘慈欣", "何夕", "王晋康", "韩松")
                 if any(a in (ROOT / o["file"]).read_text(encoding="utf-8-sig")
                        for o in it["options"])]
        sh = [J.shingles((ROOT / o["file"]).read_text(encoding="utf-8-sig"))
              for o in it["options"]]
        worst = 0.0
        for i in range(4):
            for j2 in range(i + 1, 4):
                if sh[i] and sh[j2]:
                    worst = max(worst, len(sh[i] & sh[j2]) / min(len(sh[i]), len(sh[j2])))
        fl = []
        if gap > 0.15:
            fl.append("长度超差")
            bad += 1
        if names:
            fl.append("作者名泄漏")
            bad += 1
        if worst > 0.10:
            fl.append("段间重复")
            bad += 1
        print(f"{it['id']:<6}{str(cnt):<30}{gap:>9.1%}{','.join(names) or '无':>8}"
              f"{worst:>11.1%}  {' '.join(fl)}")
    print(f"\n复用：{keys.get('reuse')}（每臂 4 份独立素材 / 12 题）")
    print(f"验包结论：{'全部通过' if bad == 0 else f'{bad} 处问题'}")
    return 0 if bad == 0 else 1


def judge(rounds: int, key: str, out: Path, pace: float = 2.0) -> int:
    spec, keys = load()
    q = spec["question"]
    prev = {}
    if out.exists():
        try:
            doc0 = json.loads(out.read_text(encoding="utf-8"))
            # 防污染：results/ 下并行会话也在写同名族文件，必须核对归属再续跑
            if doc0.get("tag") != "r27b":
                raise SystemExit(
                    f"!! {out.name} 不是本任务的产物（tag={doc0.get('tag')!r}），拒绝把它当续跑读。\n"
                    "   h5c/h5b 是并行会话的题包名，本任务的命名空间是 r27b。")
            prev = {r["round"]: r for r in doc0["runs"]}
            print(f"（续跑：已有轮次 {sorted(prev)}）")
        except json.JSONDecodeError:
            pass
    runs = []
    for r in range(rounds):
        rec = prev.get(r, {"round": r, "answers": {}})
        rec.setdefault("answers", {})
        print(f"\n-- 轮 {r}")
        for it in spec["items"]:
            qid = it["id"]
            if (rec["answers"].get(qid) or {}).get("letter") in list("ABCD"):
                continue
            texts = [(ROOT / o["file"]).read_text(encoding="utf-8-sig")
                     for o in it["options"]]
            order = list(range(4))
            random.Random(zlib.crc32(qid.encode())).shuffle(order)
            shown = [texts[i] for i in order]
            raw = J.call(key, J.build_prompt(shown, q), pace=pace)
            m = re.search(r"[ABCD]", raw.upper())
            letter = m.group(0) if m else "?"
            pick = order["ABCD".index(letter)] if letter != "?" else -1
            arm = keys["keys"][qid][pick] if pick >= 0 else "?"
            rec["answers"][qid] = {"letter": letter, "picked_arm": arm}
            print(f"  {qid}: {letter} → {arm}")
            out.parent.mkdir(parents=True, exist_ok=True)
            out.write_text(json.dumps({"tag": "r27b", "model": J.MODEL, "effort": J.EFFORT,
                                       "rounds": rounds, "runs": runs + [rec]},
                                      ensure_ascii=False, indent=1), encoding="utf-8")
            time.sleep(pace)
        runs.append(rec)
    out.write_text(json.dumps({"tag": "r27b", "model": J.MODEL, "effort": J.EFFORT,
                               "rounds": rounds, "runs": runs},
                              ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"\n→ {out}")
    return score(out)


def score(path: Path) -> int:
    doc = json.loads(path.read_text(encoding="utf-8"))
    print("\n=== r27b：2B 单变量配对（McNemar 精确检验）===")
    for rec in doc["runs"]:
        tally = {"刘慈欣": 0, ARMS[0]: 0, ARMS[1]: 0, "?": 0}
        for a in rec["answers"].values():
            arm = a["picked_arm"]
            tally[arm] = tally.get(arm, 0) + 1
        n = len(rec["answers"])
        real = tally["刘慈欣"]
        lo, hi = J.wilson(real, n)
        print(f"\n轮 {rec['round']}（n={n}）：真 {real}｜c {tally[ARMS[0]]}｜t {tally[ARMS[1]]}"
              f"｜无答案 {tally['?']}")
        print(f"  真品被选率 {real/n:.1%} 95%CI [{lo:.1%},{hi:.1%}]（2A 基准：仍能认出真人）")
        b, c = tally[ARMS[1]], tally[ARMS[0]]
        if b + c == 0:
            print("  两臂都没被选中 → b+c=0，McNemar 无信息（与 R3 同型的地板效应）")
        else:
            p = J.binom_two_sided(b, b + c, 0.5)
            print(f"  McNemar：t {b} vs c {c}（不一致对 {b+c}）p={p:.4f}"
                  f"  {'t 显著更骗得过' if p < 0.05 and b > c else ('c 显著更骗得过' if p < 0.05 else '不显著')}")
            print(f"  ⚠ 有效独立素材只有 4 对（每臂 4 份、各复用 3 次），上检验的 n 是虚高的")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--verify", action="store_true")
    ap.add_argument("--judge", type=int, default=0)
    ap.add_argument("--key-file", default="")
    ap.add_argument("--out", default=str(ROOT / "results" / "judge_r27b.json"))
    ap.add_argument("--score", default="")
    a = ap.parse_args()
    if a.verify:
        return verify()
    if a.score:
        return score(Path(a.score))
    if a.judge:
        return judge(a.judge, J.read_key(Path(a.key_file)), Path(a.out))
    ap.print_help()
    return 0


if __name__ == "__main__":
    sys.exit(main())
