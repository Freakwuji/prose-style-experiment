#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""把用户下载的网文 txt 做成可分析语料：编码探测、章节切分、等长窗口基线。

输入：D:\\My World\\Study\\项目\\文风\\*.txt（用户下载的热门小说）
输出：results/corpus_webnovels.json（清单 + 每本窗口基线 + 与作者/刘慈欣/AI 的对照位）

只做统计，不复制原文到任何输出。
"""
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))

from metrics import _agg, metrics, n_chars, paragraphs  # noqa: E402

SRC = ROOT
CHAPTER = re.compile(r"^\s*(?:第\s*[0-9零一二三四五六七八九十百千万两]{1,9}\s*[章节回卷]|[0-9]{1,4}[、.．]\s*\S)", re.M)
CAP_WINDOWS = 1500          # 每本最多算这么多窗口（等距抽样），控制耗时
LO, HI = 700, 1300


def read_text(p: Path):
    raw = p.read_bytes()
    for enc in ("utf-8", "utf-8-sig", "gb18030", "gbk", "big5"):
        try:
            t = raw.decode(enc)
            if t.count("\ufffd") < 50:
                return t.replace("\r\n", "\n"), enc
        except UnicodeDecodeError:
            continue
    return raw.decode("utf-8", "ignore").replace("\r\n", "\n"), "utf-8(ignore)"


def windows_of(text, cap=CAP_WINDOWS):
    """等距抽样窗口：先切全部窗口，再按步长取至多 cap 个。"""
    rows = []
    buf = ""
    for p in paragraphs(text):
        buf = (buf + "\n" + p) if buf else p
        if n_chars(buf) >= LO:
            if n_chars(buf) <= HI:
                rows.append(metrics(buf))
            buf = ""
    total = len(rows)
    if total > cap:
        step = total / cap
        rows = [rows[int(i * step)] for i in range(cap)]
    return rows, total


def main():
    files = sorted([p for p in SRC.glob("*.txt") if p.is_file()], key=lambda p: -p.stat().st_size)
    if not files:
        print("没找到 txt")
        return
    out = {"note": "用户提供的热门网文语料（本地统计，不外发）；窗口等距抽样，最多 1500 窗/本",
           "cap_windows": CAP_WINDOWS, "novels": {}}
    for p in files:
        text, enc = read_text(p)
        chapters = len(CHAPTER.findall(text))
        rows, total = windows_of(text)
        if not rows:
            print(f"[{p.name}] 无窗口，跳过")
            continue
        w = _agg(rows, n_key="n_windows")
        dlg = _agg([r for r in rows if r["quote_per1k"] >= 8], n_key="n_windows")
        act = _agg([r for r in rows if r["action_per1k"] >= 6], n_key="n_windows")
        info = {
            "file": p.name,
            "bytes": p.stat().st_size,
            "encoding": enc,
            "chars": n_chars(text),
            "chapters_detected": chapters,
            "windows_total": total,
            "windows_used": len(rows),
            "windows": w,
            "dialogue_dense": dlg,
            "action_dense": act,
        }
        out["novels"][p.name] = info
        mu = w["mu"]
        print(f"[{p.name}] {enc} {info['chars']} 字 章{chapters} 窗{len(rows)}/{total}  "
              f"均句长 {mu['mean_sent_len']:.2f}  引号 {mu['quote_per1k']:.2f}  破折号 {mu['dash_per1k']:.2f}  "
              f"CV {mu['sent_len_cv']:.3f}")
    dest = ROOT / "results" / "corpus_webnovels.json"
    dest.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print("写入", dest)


if __name__ == "__main__":
    main()
