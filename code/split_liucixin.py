# -*- coding: utf-8 -*-
"""按篇切分刘慈欣全合集，逐篇出指标，并做异质性/漂移检查。

只读源文件；输出 results/corpus_liucixin.json。
口径一律走 code/metrics.py，保证与既有各轮数字可比。
"""
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from metrics import metrics  # noqa: E402

# 2026-11-30：源文件已迁入项目内 作品\ 目录，保留旧路径作回退
_CAND = [Path(r"D:\My World\Study\项目\文风\作品\刘慈欣小说全合集-50篇短中长.txt"),
         Path(r"D:\My World\Fictions\刘慈欣小说全合集-50篇短中长.txt")]
SRC = next((p for p in _CAND if p.exists()), _CAND[0])
OUT = Path(r"D:\My World\Study\项目\文风\results\corpus_liucixin.json")

MARK = re.compile(r"^▲\s*第\s*(\d{1,2})\s*篇\s*《([^》]+)》\s*(.*)$")


def split_works(text: str):
    lines = text.splitlines()
    marks = []
    for i, ln in enumerate(lines):
        m = MARK.match(ln.strip())
        if m:
            marks.append({"line": i, "num": int(m.group(1)), "title": m.group(2).strip(),
                          "suffix": m.group(3).strip()})
    works = []
    for k, mk in enumerate(marks):
        start = mk["line"] + 1
        end = marks[k + 1]["line"] if k + 1 < len(marks) else len(lines)
        body = "\n".join(lines[start:end]).strip()
        works.append({"num": mk["num"], "title": mk["title"], "suffix": mk["suffix"], "body": body})
    return marks, works, "\n".join(lines[: marks[0]["line"]]) if marks else text


def spearman(xs, ys):
    def rank(v):
        order = sorted(range(len(v)), key=lambda i: v[i])
        r = [0.0] * len(v)
        for pos, i in enumerate(order):
            r[i] = pos + 1.0
        return r
    rx, ry = rank(xs), rank(ys)
    n = len(xs)
    if n < 3:
        return 0.0
    mx, my = sum(rx) / n, sum(ry) / n
    num = sum((a - mx) * (b - my) for a, b in zip(rx, ry))
    den = (sum((a - mx) ** 2 for a in rx) * sum((b - my) ** 2 for b in ry)) ** 0.5
    return round(num / den, 3) if den else 0.0


def main() -> int:
    text = SRC.read_text(encoding="utf-8-sig", errors="replace")
    marks, works, front = split_works(text)

    rows = []
    for w in works:
        m = metrics(w["body"])
        m.update({"num": w["num"], "title": w["title"], "suffix": w["suffix"]})
        rows.append(m)

    nums = [r["num"] for r in rows]
    missing = [n for n in range(1, 51) if n not in nums]
    dup = sorted({n for n in nums if nums.count(n) > 1})

    total_chars = sum(r["chars"] for r in rows)
    payload = {
        "source": str(SRC),
        "front_matter_chars": len(re.sub(r"\s", "", front)),
        "n_works": len(rows),
        "missing_nums": missing,
        "dup_nums": dup,
        "total_body_chars": total_chars,
        "works": rows,
    }
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")

    print(f"works={len(rows)} missing={missing} dup={dup} body_chars={total_chars}")
    print(f"front_matter_chars={payload['front_matter_chars']}")
    hdr = f"{'#':>3} {'篇名':<16} {'字数':>8} {'句数':>6} {'均句长':>7} {'cv':>5} {'<=12':>6} {'>35':>6}"
    print(hdr)
    for r in rows:
        t = (r["title"] + (r["suffix"] or ""))[:16]
        print(f"{r['num']:>3} {t:<16} {r['chars']:>8} {r['sentences']:>6} "
              f"{r['mean_sent_len']:>7.2f} {r['sent_len_cv']:>5.3f} "
              f"{r['share_le12']:>6.1f} {r['share_gt35']:>6.1f}")

    ms = [r["mean_sent_len"] for r in rows]
    cvs = [r["sent_len_cv"] for r in rows]
    order = [r["num"] for r in rows]
    mean_all = sum(ms) / len(ms)
    sd_all = (sum((x - mean_all) ** 2 for x in ms) / len(ms)) ** 0.5
    print(f"\nper-work mean_sent_len: mu={mean_all:.2f} sd={sd_all:.2f} min={min(ms):.2f} max={max(ms):.2f}")
    print(f"per-work cv: mu={sum(cvs)/len(cvs):.3f} min={min(cvs):.3f} max={max(cvs):.3f}")
    print(f"spearman(篇序号, 均句长) = {spearman(order, ms)}  (+ 表示越晚越长 = 漂移)")
    print(f"spearman(篇序号, cv)      = {spearman(order, cvs)}")

    print("\n--- 按均句长排序（看是否分簇）---")
    for r in sorted(rows, key=lambda x: x["mean_sent_len"]):
        bar = "#" * int(r["mean_sent_len"] / 2)
        print(f"{r['mean_sent_len']:>6.2f} cv={r['sent_len_cv']:.3f} {r['chars']:>7}  "
              f"{r['num']:>2}.{r['title'][:12]:<14} {bar}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
