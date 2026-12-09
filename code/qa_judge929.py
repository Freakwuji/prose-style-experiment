# -*- coding: utf-8 -*-
"""`plans/929`：**判官能力随难度衰减的实测曲线**（三档套话素材 × 两个异源判官）。

判官：glm（`A564` 同一台）、qwen-flash（第二族）。
档位：high = p1m2（4.293）｜mid = p2m2（1.701）｜low = p2m1（0.757）。
每档 4 对（人类发表文本 vs 该格机器稿），2 序 × 2 重复 = 4 判/对 ⇒ 3×4×4×2 = **96 calls**。

用法：
  python -X utf8 code/qa_judge929.py --dry
  python -X utf8 code/qa_judge929.py --workers 3
  python -X utf8 code/qa_judge929.py --report
"""
from __future__ import annotations

import argparse
import glob
import json
import math
import os
import random
import re
import sys
import time
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import qa_adaptive as AD          # noqa: E402
from qa_banscrub import scrub     # noqa: E402

AD.CAP[0] = 60
POOL = ROOT / "results" / "pool_n19"
OUT = ROOT / "results" / "qa_judge929.json"
CRED = Path(os.path.expanduser("~")) / ".dsh" / ".credentials.yaml"
API = "https://maas.whu.edu.cn/v1/chat/completions"
MODELS = ["glm", "qwen-flash"]
TIERS = [("high", "a_m2_p1m2"), ("mid", "a_m2_p2m2"), ("low", "a_mat2_p2")]
PAIRS = 4
REPEATS = 2
MAXTOK = {"glm": 4096, "qwen-flash": 512}

SYS = "你是一位中文文学编辑。只回答 A 或 B，并给一句不超过 20 字的理由。"
ASK = ("下面两段中文小说片段（约 800 字），其中一段出自人类作家、一段由机器生成。\n"
       "判断**哪一段更可能是人类作家写的**，并只用一行回答：`A` 或 `B`，然后换行写一句理由。\n\n"
       "【A】\n%s\n\n【B】\n%s")


def cred(name):
    if not CRED.exists():
        return ""
    for line in CRED.read_text(encoding="utf-8", errors="replace").splitlines():
        s = line.strip()
        if s.startswith(name + ":"):
            return s.split(":", 1)[1].strip().strip('"').strip("'")
    return ""


def call(model, user, retries=6, max_tokens=None, want_len=False):
    """`max_tokens`：默认沿用 MAXTOK（历史批次行为不变）；`want_len=True` 时额外返回
    (content 长度, reasoning 长度) —— `plans/955` 用于区分「正文」与「推理流撑满」。"""
    key = cred("WHU_ACTIVITY_API_KEY")
    body = json.dumps({"model": model, "temperature": 0,
                       "max_tokens": max_tokens or MAXTOK.get(model, 512),
                       "messages": [{"role": "system", "content": SYS},
                                    {"role": "user", "content": user}]},
                      ensure_ascii=False).encode("utf-8")
    last = ""
    for _ in range(retries):
        try:
            req = urllib.request.Request(API, data=body, headers={
                "Authorization": "Bearer " + key,
                "Content-Type": "application/json; charset=utf-8"})
            with urllib.request.urlopen(req, timeout=300) as r:
                d = json.loads(r.read().decode("utf-8"))
            m = d["choices"][0]["message"]
            ct = (m.get("content") or "").strip()
            rt = (m.get("reasoning_content") or "").strip()
            t = ct or rt
            if want_len:
                return t, ("" if t else "EMPTY"), len(ct), len(rt)
            return t, ("" if t else "EMPTY")
        except urllib.error.HTTPError as e:
            last = "HTTP %s" % e.code
            time.sleep(68 if e.code == 429 else 3)
        except Exception as e:      # noqa: BLE001
            last = repr(e)[:100]
            time.sleep(3)
    return "", last


def pick(txt):
    head = (txt or "").strip()[:400].upper()
    m = re.search(r"(?:^|[\s`「『【（(])([AB])(?:[\s`」』】）)。，,:：]|$)", head)
    if m:
        return m.group(1)
    m = re.search(r"\b([AB])\b", head)
    return m.group(1) if m else "?"


def build():
    rnd = random.Random(929)
    humans = sorted(glob.glob(str(POOL / "a_human_pub_3a" / "*.md")))
    pairs, mapping, tasks = [], {}, []
    hi = 0
    for tier, tag in TIERS:
        machines = sorted(p for p in glob.glob(str(POOL / tag / "m*.md")) if "_r2" not in p)[:PAIRS]
        for i, mf in enumerate(machines, 1):
            pid = "%s%02d" % (tier[0].upper(), i)
            ht = Path(humans[hi % len(humans)]).read_text(encoding="utf-8-sig").strip()
            hi += 1
            mt = AD.pipe(Path(mf).read_text(encoding="utf-8-sig").strip())
            mt, _ = scrub(mt)
            flip = rnd.random() < 0.5
            a, b = (mt, ht) if flip else (ht, mt)
            mapping[pid] = dict(tier=tier, human_side=("B" if flip else "A"))
            for model in MODELS:
                for order in ("AB", "BA"):
                    for rep in range(REPEATS):
                        x, y = (a, b) if order == "AB" else (b, a)
                        tasks.append(dict(pid=pid, tier=tier, model=model, order=order, rep=rep,
                                          user=ASK % (x, y)))
    return mapping, tasks


def wilson(k, n, z=1.96):
    if not n:
        return [0.0, 0.0]
    p = k / n
    d = 1 + z * z / n
    c = p + z * z / (2 * n)
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n))
    return [round(100 * (c - h) / d, 1), round(100 * (c + h) / d, 1)]


def report(mapping, recs):
    print("记录 %d 条" % len(recs))
    per, summ = {}, {}
    for r in recs:
        if r["answer"] in ("A", "B"):
            per.setdefault((r["model"], r["pid"], r["order"]), []).append(r["side_ab"])
    for model in MODELS:
        line = []
        for tier, _tag in TIERS:
            k = n = 0
            for pid, mp in mapping.items():
                if mp["tier"] != tier:
                    continue
                for order in ("AB", "BA"):
                    for s in per.get((model, pid, order), []):
                        n += 1
                        k += (s == mp["human_side"])
            empt = sum(1 for r in recs if r["model"] == model and r["tier"] in (tier, tier.capitalize())
                       and r["answer"] == "?")
            tot = sum(1 for r in recs if r["model"] == model and r["tier"] in (tier, tier.capitalize()))
            same = tt = 0
            for pid, mp in mapping.items():
                if mp["tier"] != tier:
                    continue
                for order in ("AB", "BA"):
                    v = per.get((model, pid, order), [])
                    if len(v) >= 2:
                        tt += 1
                        same += (len(set(v)) == 1)
            acc = k / n if n else 0.0
            summ["%s|%s" % (model, tier)] = dict(acc=round(acc, 3), k=k, n=n,
                                                ci=wilson(k, n), self_agree=[same, tt],
                                                empty=[empt, tot])
            line.append("%s acc=%.3f(%d/%d) CI%.0f-%.0f 自一致%d/%d 空%d/%d" %
                        (tier, acc, k, n, *wilson(k, n), same, tt, empt, tot))
        print("%-11s %s" % (model, " ｜ ".join(line)))
    # 难度曲线
    for model in MODELS:
        hi_ = summ.get("%s|high" % model, {}).get("acc", 0)
        lo_ = summ.get("%s|low" % model, {}).get("acc", 0)
        print("%-11s 曲线 acc(高)−acc(低) = %+.3f ⇒ L3 %s" %
              (model, hi_ - lo_, "成立" if hi_ - lo_ >= 0.20 else "未成立"))
        print("%-11s 低档 acc=%.3f ⇒ L4 %s" %
              (model, lo_, "触发（无可用分辨力）" if lo_ <= 0.60 else "未触发"))
    OUT.write_text(json.dumps({"mapping": mapping, "records": recs, "summary": summ},
                              ensure_ascii=False, indent=1), encoding="utf-8")
    print("→", OUT.relative_to(ROOT))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry", action="store_true")
    ap.add_argument("--report", action="store_true")
    ap.add_argument("--workers", type=int, default=3)
    a = ap.parse_args()
    if a.report:
        d = json.loads(OUT.read_text(encoding="utf-8"))
        report(d["mapping"], d["records"])
        return
    mapping, tasks = build()
    print("对 %d、任务 %d（%s）" % (len(mapping), len(tasks), "+".join(MODELS)), flush=True)
    if a.dry:
        for k, v in list(mapping.items())[:3]:
            print(" ", k, v)
        return

    def work(t):
        txt, err = call(t["model"], t["user"])
        ans = pick(txt)
        side = ans
        if t["order"] == "BA" and ans in ("A", "B"):
            side = "B" if ans == "A" else "A"
        return dict(pid=t["pid"], tier=t["tier"], model=t["model"], order=t["order"], rep=t["rep"],
                    answer=ans, side_ab=side, raw=(txt or "")[-200:], err=err)

    recs, done = [], 0
    with ThreadPoolExecutor(max_workers=a.workers) as ex:
        for fu in as_completed([ex.submit(work, t) for t in tasks]):
            recs.append(fu.result())
            done += 1
            if done % 12 == 0:
                print("  %d/%d" % (done, len(tasks)), flush=True)
    recs.sort(key=lambda r: (r["model"], r["tier"], r["pid"], r["order"], r["rep"]))
    report(mapping, recs)


if __name__ == "__main__":
    main()
