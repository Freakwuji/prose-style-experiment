#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""把下载到的游戏文本语料整理成"可分析"的形态：清单 + 四口径基线。

输入：data/corpora/gi-ebook/*.md、data/corpora/hsr-books/*.md
输出：data/corpora/derived/{gi.txt, hsr.txt}（剥标题后的纯正文）、results/corpus_extra.json

注意：这两份是**游戏内文本**（道具描述/可读书籍），与小说不同质；基线只做参照，
不要直接当作"作者小说文风"的基线。
"""
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))  # 复用 code/metrics.py 的口径实现

from metrics import MAIN_METRICS, _agg, metrics, n_chars, paragraphs  # noqa: E402

CORPORA = ROOT / "data" / "corpora"
DERIVED = CORPORA / "derived"
HEADING = re.compile(r"^\s{0,3}#{1,6}\s")


def load_texts(subdir):
    files = sorted((CORPORA / subdir).rglob("*.md"))
    texts = []
    for f in files:
        raw = f.read_text(encoding="utf-8", errors="ignore")
        body = "\n".join(l for l in raw.split("\n") if not HEADING.match(l) and l.strip())
        if n_chars(body) >= 50:
            texts.append({"path": str(f.relative_to(CORPORA)), "text": body})
    return texts


def windows_of(texts, lo=700, hi=1300, quote_min=0.0, action_min=0.0):
    rows = []
    for t in texts:
        buf = ""
        for p in paragraphs(t["text"]):
            buf = (buf + "\n" + p) if buf else p
            if n_chars(buf) >= lo:
                if n_chars(buf) <= hi:
                    m = metrics(buf)
                    ok = (quote_min <= 0 or m["quote_per1k"] >= quote_min) and \
                         (action_min <= 0 or m["action_per1k"] >= action_min)
                    if ok:
                        m["source"] = t["path"]
                        rows.append(m)
                buf = ""
    return rows


def summarize(name, texts):
    per_file = []
    for t in texts:
        m = metrics(t["text"])
        m["path"] = t["path"]
        per_file.append(m)
    joined = "\n\n".join(t["text"] for t in texts)
    dest = DERIVED / f"{name}.txt"
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_text(joined, encoding="utf-8")

    win = windows_of(texts)
    dlg = windows_of(texts, quote_min=8.0)
    act = windows_of(texts, action_min=6.0)
    out = {
        "name": name,
        "n_files": len(texts),
        "total_chars": sum(n_chars(t["text"]) for t in texts),
        "chars_median": sorted(n_chars(t["text"]) for t in texts)[len(texts) // 2] if texts else 0,
        "metrics_pooled": {k: round(v, 3) for k, v in metrics(joined).items() if k in MAIN_METRICS},
        "baselines": {
            "files": _agg(per_file, n_key="n_files_full"),
            "windows": _agg(win, n_key="n_windows"),
            "dialogue_dense": _agg(dlg, n_key="n_windows"),
            "action_dense": _agg(act, n_key="n_windows"),
        },
        "derived_text": str(dest.relative_to(ROOT)),
    }
    return out


def main():
    out = {"note": "游戏内文本（原神/星穹铁道），仅作人写参照；非小说体裁"}
    for sub, name in (("gi-ebook", "gi"), ("hsr-books", "hsr")):
        if not (CORPORA / sub).exists():
            print("缺目录，跳过:", sub)
            continue
        texts = load_texts(sub)
        if not texts:
            print("无文本，跳过:", sub)
            continue
        info = summarize(name, texts)
        out[name] = info
        print(f"[{name}] 文件 {info['n_files']}  总字 {info['total_chars']}  "
              f"中位字数 {info['chars_median']}  窗口 {info['baselines']['windows'].get('n_windows')}")
        print("   pooled:", info["metrics_pooled"])
    dest = ROOT / "results" / "corpus_extra.json"
    dest.write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")
    print("写入", dest)


if __name__ == "__main__":
    main()
