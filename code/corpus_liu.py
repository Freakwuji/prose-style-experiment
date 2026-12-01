#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""外部语料：刘慈欣合集 → 人写参考基线 + 第二个风格目标。

为什么用它（两条不同的用途，别混）：
  A. **人写对照**：现在所有"像不像作者"的距离都缺一个人类参照。有了一份大体量人写科幻语料，
     就能问：AI 样本离"这个作者"近，还是离"一般中文科幻"近？如果离后者更近，那复合距离测的
     更像是"AI 腔 vs 人写"，而不是"这个作者"。
  B. **第二风格目标**：把"锚段无效/形容词推远"换成另一个作者复跑，检验结论是不是单书单作者现象。

用法：
  python code/corpus_liu.py            # 建基线 + 风格空间，写 results/corpus_liu.json、results/style_space.json
"""
import json
import re
from pathlib import Path

from metrics import (MAIN_METRICS, SUB_METRICS, CONTRACT_METRICS, CONTRACT_DENSITY,
                     _agg, metrics, n_chars, paragraphs)

ROOT = Path(__file__).resolve().parent.parent
SRC = Path(r"D:\My World\Fictions\刘慈欣小说全合集-50篇短中长.txt")
TITLE = re.compile(r"^▲\s*第(\d{1,2})[篇章]\s*《?([^》\n]{2,40}?)》?\s*$")
MIN_WORK_CHARS = 5000


def parse_works():
    raw = SRC.read_text(encoding="utf-8", errors="replace").replace("\r\n", "\n")
    lines = [l.strip() for l in raw.split("\n")]
    marks = []
    for i, l in enumerate(lines):
        m = TITLE.match(l)
        if m:
            marks.append((i, m.group(2).strip()))
    body_start = 0
    body = marks
    works = []
    for j, (i, name) in enumerate(body):
        end = body[j + 1][0] if j + 1 < len(body) else len(lines)
        text = "\n".join(x for x in lines[i + 1:end] if x)
        if n_chars(text) >= MIN_WORK_CHARS:
            works.append({"name": name, "text": text, "chars": n_chars(text)})
    return works, {"n_marks": len(marks), "body_start": body_start, "n_works_kept": len(works)}


def windows_of(works, lo=700, hi=1300, quote_min=0.0, action_min=0.0):
    rows = []
    for w in works:
        buf = ""
        for p in paragraphs(w["text"]):
            buf = (buf + "\n" + p) if buf else p
            if n_chars(buf) >= lo:
                if n_chars(buf) <= hi:
                    m = metrics(buf)
                    ok = (quote_min <= 0 or m["quote_per1k"] >= quote_min) and \
                         (action_min <= 0 or m["action_per1k"] >= action_min)
                    if ok:
                        m["chapter"] = w["name"]
                        rows.append(m)
                buf = ""
    return rows


def main():
    works, info = parse_works()
    print(f"解析：标题标记 {info['n_marks']}，正文起点索引 {info['body_start']}，保留作品 {info['n_works_kept']}")
    print("体量前 8：")
    for w in sorted(works, key=lambda x: -x["chars"])[:8]:
        print(f"   {w['name']:16s} {w['chars']:>8d} 字")

    per_work = []
    for w in works:
        m = metrics(w["text"])
        m["name"] = w["name"]
        m["chars"] = w["chars"]
        per_work.append(m)

    win = windows_of(works)
    dlg = windows_of(works, quote_min=8.0)
    act = windows_of(works, action_min=6.0)

    # 分体裁/时代的粗分组：三体三部曲 vs 其余
    tt = [w for w in works if "三体" in w["name"]]
    rest = [w for w in works if "三体" not in w["name"]]

    out = {
        "source": str(SRC),
        "parse": info,
        "n_works": len(works),
        "total_chars": sum(w["chars"] for w in works),
        "works_top_by_chars": [{"name": w["name"], "chars": w["chars"]}
                               for w in sorted(works, key=lambda x: -x["chars"])[:15]],
        "groups": {"santi": {"n": len(tt), "chars": sum(w["chars"] for w in tt)},
                   "others": {"n": len(rest), "chars": sum(w["chars"] for w in rest)}},
        "baselines": {
            "works": _agg(per_work, n_key="n_works_full"),
            "windows": _agg(win, n_key="n_windows"),
            "dialogue_dense": _agg(dlg, n_key="n_windows"),
            "action_dense": _agg(act, n_key="n_windows"),
        },
        "per_work": [{"name": m["name"], "chars": m["chars"],
                      **{k: round(m[k], 3) for k in MAIN_METRICS}} for m in per_work],
    }
    dest = ROOT / "results" / "corpus_liu.json"
    dest.write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")

    for k in ("works", "windows", "dialogue_dense", "action_dense"):
        b = out["baselines"][k]
        n = b.get("n_windows") or b.get("n_works_full")
        print(f"\n[{k}] n={n}  " +
              "  ".join(f"{mk}={b['mu'][mk]:.3f}" for mk in MAIN_METRICS))
    print(f"\n写入 {dest}")


if __name__ == "__main__":
    main()
