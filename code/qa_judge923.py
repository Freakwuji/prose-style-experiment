# -*- coding: utf-8 -*-
"""`plans/923`：**异源盲判官（glm 族）多轮重复 + 已知答案对照**。

两组：
  · **V** = v7 vs v8（`a_mat2_p3` 里双门都过的 8 对，与 `plans/911` 同源）
  · **H** = 人类发表文本 vs 机器稿（`a_m2_p1m2`，9 格里套话最高的一格）

协议：2AFC，判 "哪一段作者更可能是人类作家"；每对 2 个顺序 × 3 次重复 = 6 calls/对。
判官：glm（活动端点，与生成模型 deepseek-flash 异族），temperature=0，max_tokens=4096。

key 纪律：只从凭据文件读 `WHU_ACTIVITY_API_KEY`，端点硬编码 `https://maas.whu.edu.cn/v1`，
不读任何环境变量里的 key。

用法：
  python -X utf8 code/qa_judge923.py --dry           # 只建对、不调 API
  python -X utf8 code/qa_judge923.py --workers 4     # 真跑（84 calls）
  python -X utf8 code/qa_judge923.py --report        # 只出报告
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
import band_twoside as BS         # noqa: E402
from qa_banscrub import scrub     # noqa: E402

AD.CAP[0] = 60
POOL = ROOT / "results" / "pool_n19"
OUT = ROOT / "results" / "qa_judge923.json"
CRED = Path(os.path.expanduser("~")) / ".dsh" / ".credentials.yaml"
API = "https://maas.whu.edu.cn/v1/chat/completions"   # 硬编码活动端点
MODEL = "glm"
MAX_TOKENS = 4096
REPEATS = 3
H_N = 6
V_N = 8

SYS = "你是一位中文文学编辑。只回答 A 或 B，并给一句不超过 20 字的理由。"
ASK = ("下面两段中文小说片段（约 800 字），其中一段出自人类作家、一段由机器生成。\n"
       "判断**哪一段更可能是人类作家写的**，并只用一行回答：`A` 或 `B`，然后换行写一句理由。\n\n"
       "【A】\n%s\n\n【B】\n%s")


def cred(name: str) -> str:
    if not CRED.exists():
        return ""
    for line in CRED.read_text(encoding="utf-8", errors="replace").splitlines():
        s = line.strip()
        if s.startswith(name + ":"):
            return s.split(":", 1)[1].strip().strip('"').strip("'")
    return ""


def call(user: str, retries: int = 6):
    key = cred("WHU_ACTIVITY_API_KEY")
    body = json.dumps({"model": MODEL, "temperature": 0, "max_tokens": MAX_TOKENS,
                       "messages": [{"role": "system", "content": SYS},
                                    {"role": "user", "content": user}]},
                      ensure_ascii=False).encode("utf-8")
    last = ""
    for k in range(retries):
        try:
            req = urllib.request.Request(API, data=body, headers={
                "Authorization": "Bearer " + key,
                "Content-Type": "application/json; charset=utf-8"})
            with urllib.request.urlopen(req, timeout=300) as r:
                d = json.loads(r.read().decode("utf-8"))
            return d["choices"][0]["message"]["content"], ""
        except urllib.error.HTTPError as e:
            last = "HTTP %s" % e.code
            if e.code == 429:
                time.sleep(68)
            else:
                time.sleep(3)
        except Exception as e:            # noqa: BLE001
            last = repr(e)[:120]
            time.sleep(3)
    return "", last


def gates(t: str) -> bool:
    n = len(re.sub(r"[^\u4e00-\u9fff]", "", t))
    f = BS.feat(t)
    return 764 <= n <= 809 and f["C3"] == 0 and 39.13 <= f["O3c"] <= 78.26


def pick_answer(txt: str) -> str:
    head = txt.strip()[:400]
    m = re.search(r"(?:^|[\s`「『【（(])([AB])(?:[\s`」』】）)。，,:：]|$)", head.upper())
    if m:
        return m.group(1)
    m = re.search(r"\b([AB])\b", head.upper())
    return m.group(1) if m else "?"


def build_pairs():
    rnd = random.Random(923)
    pairs = []
    # ---- V 组：v7 vs v8（a_mat2_p3 双门） ----
    D = POOL / "a_mat2_p3"
    for k in range(1, V_N + 1):
        f2 = D / ("m%02d_r2.md" % k)
        f = D / ("m%02d.md" % k)
        src = f2 if (f2.exists() and f2.stat().st_size > 100) else f
        if not src.exists():
            continue
        t = AD.pipe(src.read_text(encoding="utf-8-sig").strip())
        t8, kd = scrub(t)
        if not (gates(t) and gates(t8)) or kd == 0:
            continue
        pairs.append(dict(pid="V%02d" % k, group="V", left=t, right=t8, truth=None))
    # ---- H 组：人类 vs 机器（已知答案：人类） ----
    HM = sorted(glob.glob(str(POOL / "a_human_pub_3a" / "*.md")))[:H_N]
    MM = sorted(glob.glob(str(POOL / "a_m2_p1m2" / "m*.md")))
    MM = [m for m in MM if "_r2" not in m][:H_N]
    for i, (h, m) in enumerate(zip(HM, MM), 1):
        ht = re.sub(r"\n{2,}", "\n\n", (Path(h).read_text(encoding="utf-8-sig")).strip())
        mt = AD.pipe(Path(m).read_text(encoding="utf-8-sig").strip())
        mt, _ = scrub(mt)
        pairs.append(dict(pid="H%02d" % i, group="H", left=ht, right=mt, truth="left"))
    # ---- 随机左右 ----
    tasks, mapping = [], {}
    for p in pairs:
        flip = rnd.random() < 0.5
        a, b = (p["right"], p["left"]) if flip else (p["left"], p["right"])
        mapping[p["pid"]] = dict(flip=flip, group=p["group"],
                                 human_side=("B" if flip else "A"),
                                 v8_side=("A" if flip else "B"))
        for order in ("AB", "BA"):
            for rep in range(REPEATS):
                x, y = (a, b) if order == "AB" else (b, a)
                tasks.append(dict(pid=p["pid"], order=order, rep=rep,
                                  user=ASK % (x, y)))
    return pairs, mapping, tasks


def run(tasks, mapping, workers):
    recs = []

    def work(t):
        txt, err = call(t["user"])
        ans = pick_answer(txt) if txt else "?"
        side = ans
        if t["order"] == "BA" and ans in ("A", "B"):
            side = "B" if ans == "A" else "A"      # 折回 AB 视角的原始左右
        return dict(pid=t["pid"], order=t["order"], rep=t["rep"], answer=ans,
                    side_ab=side, raw=(txt or "")[:200], err=err)

    with ThreadPoolExecutor(max_workers=workers) as ex:
        futs = [ex.submit(work, t) for t in tasks]
        done = 0
        for fu in as_completed(futs):
            recs.append(fu.result())
            done += 1
            if done % 10 == 0:
                print("  %d/%d" % (done, len(tasks)), flush=True)
    recs.sort(key=lambda r: (r["pid"], r["order"], r["rep"]))
    return recs


def wilson(k, n, z=1.96):
    if not n:
        return [0.0, 0.0]
    p = k / n
    d = 1 + z * z / n
    c = p + z * z / (2 * n)
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n))
    return [round(100 * (c - h) / d, 1), round(100 * (c + h) / d, 1)]


def report(mapping, recs):
    ok = [r for r in recs if r["answer"] in ("A", "B")]
    print("记录 %d 条，可解析 %d 条（失败 %d）" % (len(recs), len(ok), len(recs) - len(ok)))
    per = {}
    for r in ok:
        per.setdefault((r["pid"], r["order"]), []).append(r["side_ab"])
    out = {"records": recs, "mapping": mapping, "summary": {}}
    # H 组：正确 = 人类那一侧
    for order in ("AB", "BA"):
        k = n = 0
        for pid, mp in mapping.items():
            if mp["group"] != "H":
                continue
            for s in per.get((pid, order), []):
                n += 1
                k += (s == mp["human_side"])   # side_ab 已折回 AB 视角
        if n:
            print("H 组 %s：acc = %.3f（%d/%d）" % (order, k / n, k, n))
            out["summary"]["H_acc_" + order] = [k, n]
    ha = out["summary"].get("H_acc_AB", [0, 1])
    hb = out["summary"].get("H_acc_BA", [0, 1])
    acc_mean = 0.5 * (ha[0] / max(ha[1], 1) + hb[0] / max(hb[1], 1))
    acc_gap = ha[0] / max(ha[1], 1) - hb[0] / max(hb[1], 1)
    out["summary"]["H_acc_mean"] = round(acc_mean, 3)
    out["summary"]["H_acc_gap"] = round(acc_gap, 3)
    print("H 组 acc_mean = %.3f、acc_gap = %+.3f ⇒ 判定 %s" %
          (acc_mean, acc_gap,
           "positional（按位置作答）" if abs(acc_gap) >= 0.15 and abs(acc_mean - 0.5) <= 0.10
           else ("能力可用（≥0.75）" if acc_mean >= 0.75 else "能力可疑（0.60–0.75）"
                 if acc_mean > 0.60 else "能力上限低（≤0.60）")))
    # V 组：v8 偏好率
    k = n = 0
    for pid, mp in mapping.items():
        if mp["group"] != "V":
            continue
        for s in per.get((pid, "AB"), []) + per.get((pid, "BA"), []):
            n += 1
            k += (s == mp["v8_side"])
    if n:
        print("V 组 v8 被判更像人：%.3f（%d/%d），Wilson %.1f–%.1f%%" %
              (k / n, k, n, *wilson(k, n)))
        out["summary"]["V_v8_pref"] = [k, n]
        out["summary"]["V_v8_pref_ci"] = wilson(k, n)
    # 自一致率：同一 (pid, order) 的 3 次是否同答案
    same = tot = 0
    for key, vals in per.items():
        if len(vals) >= 2:
            tot += 1
            same += (len(set(vals)) == 1)
    print("自一致率（同对同序 %d 次全同）：%.3f（%d/%d）" % (REPEATS, same / max(tot, 1), same, tot))
    out["summary"]["self_agree"] = [same, tot]
    # 顺序一致性
    flipcnt = tot2 = 0
    for pid in mapping:
        a = set(per.get((pid, "AB"), []))
        b = set(per.get((pid, "BA"), []))
        if a and b:
            tot2 += 1
            # 顺序翻转后同一"人写"侧若一致，则答案应相反（AB 的 A ↔ BA 的 B）
            flipcnt += (len(a) == 1 and len(b) == 1 and a == b)   # side_ab 已折回 AB 视角
    print("顺序一致（AB/BA 折回后指向同一段）：%.3f（%d/%d）" % (flipcnt / max(tot2, 1), flipcnt, tot2))
    out["summary"]["order_consistent"] = [flipcnt, tot2]
    OUT.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print("→", OUT.relative_to(ROOT))



def fill_empty(workers=3):
    """--fill：对空返回的记录重打一次（用 reasoning_content 兜底）。"""
    d = json.loads(OUT.read_text(encoding='utf-8'))
    todo = [r for r in d['records'] if r['answer'] == '?' and r.get('user')]
    print('待补 %d 条' % len(todo), flush=True)

    def work(r):
        txt, err = call(r['user'])
        ans = pick_answer(txt) if txt else '?'
        side = ans
        if r['order'] == 'BA' and ans in ('A', 'B'):
            side = 'B' if ans == 'A' else 'A'
        return dict(r, answer=ans, side_ab=side, raw=(txt or '')[-300:], err=err, user='')

    out = []
    with ThreadPoolExecutor(max_workers=workers) as ex:
        for fu in as_completed([ex.submit(work, r) for r in todo]):
            out.append(fu.result())
    idx = {(r['pid'], r['order'], r['rep']): r for r in d['records']}
    for r in out:
        idx[(r['pid'], r['order'], r['rep'])] = r
    d['records'] = [idx[k] for k in sorted(idx)]
    OUT.write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding='utf-8')
    report(d['mapping'], d['records'])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry", action="store_true")
    ap.add_argument("--report", action="store_true")
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--fill", action="store_true")
    a = ap.parse_args()
    if a.fill:
        fill_empty(a.workers)
        return
    if a.report:
        d = json.loads(OUT.read_text(encoding="utf-8"))
        report(d["mapping"], d["records"])
        return
    pairs, mapping, tasks = build_pairs()
    print("对：V=%d、H=%d；任务 %d 条（%s）" %
          (sum(1 for m in mapping.values() if m["group"] == "V"),
           sum(1 for m in mapping.values() if m["group"] == "H"), len(tasks), MODEL), flush=True)
    if a.dry:
        for pid, mp in list(mapping.items())[:4]:
            print(" ", pid, mp)
        return
    recs = run(tasks, mapping, a.workers)
    report(mapping, recs)


if __name__ == "__main__":
    main()
