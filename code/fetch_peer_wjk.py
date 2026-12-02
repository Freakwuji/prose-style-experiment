# -*- coding: utf-8 -*-
"""抓第二位同语域作者（王晋康）的正文，供 H 带使用。

为什么需要它：`plans/00-goal.md` §V3.1(2) 的 **H 带（人类普遍带）** 要求
「多作者、同语域、同体裁」。盘上现有的同语域作者只有何夕一人，H 带等于
单一作者带（=另一个 L 带），仍是效度缺陷（`docs/批判性复核` §5.1）。
本脚本补第二位：王晋康（1990s–2000s 中文科幻短篇，语域与刘慈欣/何夕同源）。

## 版权立场（与 README §七 一致，不粉饰）
来源是公开网站的**未授权转载**，**没有授权**。因此：
  · 只存本地 `作品/王晋康/`，已被 `.gitignore` 排除，**不入库、不外发**；
  · 仓库只提交 `results/h_band_windows.json` 的**统计量**与窗口出处（书名+偏移），
    不提交任何正文片段；
  · 与 `作品/` 下既有的 8 部未授权小说同等对待。

## 清洗
1. 正文在 `<div class="chapter_content pd12">` 内；
2. 站方在每节尾部插入水印（如 `WWW.xIAOsgyitxt.Com下…… 书 ……网`）——必须剔除，
   否则会污染「段末句」一族轴（水印是短句、位于段末）；
3. `<p>` → 换行，其余标签删掉，全角空格保留（中文段落缩进，`clean_len` 会忽略）。

用法：
    python code/fetch_peer_wjk.py --catalog          # 只列书目，不抓正文
    python code/fetch_peer_wjk.py                    # 抓默认书单（王晋康）
    python code/fetch_peer_wjk.py --books 9451 9452  # 指定书目
    python code/fetch_peer_wjk.py --author 韩松 --writer "" --books 22687
"""
from __future__ import annotations

import argparse
import re
import sys
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT_DIR = ROOT / "作品" / "王晋康"
BASE = "https://m.xiaoshuotxt.com"
WRITER = "/writer/2914/"
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"
# 默认书单：偏向**短篇集**，让「作品」这一独立单位足够多（独立性按作品计，不按窗口计）
DEFAULT_BOOKS = ["9451", "9452", "22714", "22710", "22711", "22712", "22717", "9449", "9450"]

WM = re.compile(r"(?i)(www[.\-]|\.com|\.net|xiaoshuo|xiabook|xIAOsg|下\s*…+\s*书)")
TAG = re.compile(r"<[^>]+>")


def get(path: str, tries: int = 3) -> str:
    last = None
    for k in range(tries):
        try:
            req = urllib.request.Request(BASE + path, headers={"User-Agent": UA})
            with urllib.request.urlopen(req, timeout=20) as r:
                b = r.read()
            for enc in ("utf-8", "gb18030"):
                try:
                    return b.decode(enc)
                except UnicodeDecodeError:
                    continue
            return b.decode("utf-8", "replace")
        except Exception as e:                      # noqa: BLE001
            last = e
            time.sleep(1.5 * (k + 1))
    raise RuntimeError(f"GET {path} 失败：{last}")


def catalog(writer: str = WRITER) -> list[tuple[str, str]]:
    """作者页 → [(书 id, 书名)]。链接是绝对地址，正则必须同时容两种写法。"""
    if not writer or writer.lower() in ("none", "-"):
        return []
    h = get(writer)
    seen, out = set(), []
    pat = (r'<a[^>]+href="(?:https?://m\.xiaoshuotxt\.com)?/(?:kh|sh)/(\d+)/?"'
           r'[^>]*>(.*?)</a>')
    for m in re.finditer(pat, h, re.S):
        bid, name = m.group(1), TAG.sub("", m.group(2)).strip()
        if bid in seen or not name:
            continue
        seen.add(bid)
        out.append((bid, name))
    return out


def toc(bid: str) -> list[tuple[str, str]]:
    """书目录页 → [(章 path, 章标题)]，按页面出现顺序。"""
    h = get(f"/kh/{bid}/")
    out, seen = [], set()
    pat = (rf'<a[^>]+href="(?:https?://m\.xiaoshuotxt\.com)?/kh/{bid}/(\d+)\.html"'
           rf'[^>]*>(.*?)</a>')
    for m in re.finditer(pat, h, re.S):
        p = m.group(1)
        if p in seen:
            continue
        seen.add(p)
        out.append((f"/kh/{bid}/{p}.html", TAG.sub("", m.group(2)).strip()))
    return out


def chapter_body(html: str) -> str:
    i = html.find('<div class="chapter_content')
    if i < 0:
        return ""
    i = html.find(">", i) + 1
    j = html.find("</div>", i)
    seg = html[i:j] if j > i else html[i:]
    seg = re.sub(r"(?i)<br\s*/?>|</p>", "\n", seg)
    seg = TAG.sub("", seg)
    lines = []
    for ln in seg.split("\n"):
        ln = ln.replace("\u00a0", " ").rstrip()
        if not ln.strip():
            continue
        if WM.search(ln) and len(ln) < 120:      # 水印行/尾注，整行丢
            continue
        lines.append(ln)
    return "\n".join(lines)


def main() -> int:
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:                               # noqa: BLE001
        pass
    ap = argparse.ArgumentParser()
    ap.add_argument("--catalog", action="store_true")
    ap.add_argument("--books", nargs="*", default=DEFAULT_BOOKS)
    ap.add_argument("--author", default="王晋康", help="输出目录名：作品/<author>/")
    ap.add_argument("--writer", default=WRITER, help="作者页路径；空串表示不查书目")
    ap.add_argument("--sleep", type=float, default=0.6)
    a = ap.parse_args()
    out_dir = ROOT / "作品" / a.author

    cat = dict(catalog(a.writer))
    print(f"作者页书目 {len(cat)} 本（author={a.author}）")
    if a.catalog:
        for bid, nm in cat.items():
            print(f"  {bid:>6}  {nm}")
        return 0

    out_dir.mkdir(parents=True, exist_ok=True)
    total = 0
    for bid in a.books:
        name = cat.get(bid, bid)
        try:
            chapters = toc(bid)
        except RuntimeError as e:
            print(f"!! {name}({bid}) 目录失败：{e}")
            continue
        print(f"\n《{name}》({bid})：{len(chapters)} 节")
        parts = []
        for path, title in chapters:
            try:
                body = chapter_body(get(path))
            except RuntimeError as e:
                print(f"   !! {title} 失败：{e}")
                continue
            if len(re.sub(r"[^\u4e00-\u9fa5]", "", body)) < 200:
                print(f"   - 跳过（过短）{title}")
                continue
            parts.append(f"=== {title} ===\n{body}")
            time.sleep(a.sleep)
        if not parts:
            continue
        txt = "\n\n".join(parts)
        n = len(re.sub(r"[^\u4e00-\u9fa5]", "", txt))
        fp = out_dir / f"{name}.txt"
        fp.write_text(txt, encoding="utf-8")
        total += n
        print(f"   → {fp.name}：{len(parts)} 节 / {n} 汉字")
    print(f"\n合计 {total} 汉字，存于 {out_dir}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
