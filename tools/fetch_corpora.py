#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""语料抓取（并发、断点续跑、只抓文本）。

用法：
    python tools/fetch_corpora.py gi [线程数]    # 原神文本（GitHub，逐文件走 raw）
    python tools/fetch_corpora.py hsr [本数]     # 星穹铁道书籍（逐页解析内嵌 JSON）

背景：本机到大文件（tarball/clone）会挂起，但小文件稳定，故改为逐文件并发下载。
版权：正文版权属米哈游，仅本地研究用，不随项目外发。
"""
import json
import re
import sys
import threading
import time
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CORPORA = ROOT / "data" / "corpora"
UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"}
LOCK = threading.Lock()


def http(url, limit=None, retries=4, timeout=60):
    last = None
    for k in range(retries):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=timeout) as r:
                return r.read(limit) if limit else r.read()
        except Exception as e:  # noqa: BLE001
            last = e
            time.sleep(1.0 * (k + 1))
    raise last


def strip_tags(s):
    s = re.sub(r"<nobr>|</nobr>", "", s or "")
    s = re.sub(r"<br\s*/?>", "\n", s)
    s = re.sub(r"<[^>]+>", "", s)
    for a, b in (("&nbsp;", " "), ("&amp;", "&"), ("&lt;", "<"), ("&gt;", ">"), ("&quot;", '"')):
        s = s.replace(a, b)
    return s.strip()


# ---------------- 原神（GitHub） ----------------
def gi_files():
    tree = json.loads(http("https://api.github.com/repos/MIN-121/GI-Ebook/git/trees/main?recursive=1"))
    return [x["path"] for x in tree["tree"] if x["type"] == "blob" and x["path"].endswith(".md")]


def gi_one(path, dest):
    out = dest / path
    if out.exists() and out.stat().st_size > 0:
        return path, "cached", out.stat().st_size
    raw = "https://cdn.jsdelivr.net/gh/MIN-121/GI-Ebook@main/" + urllib.parse.quote(path)
    data = http(raw, retries=2)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_bytes(data)
    return path, "ok", len(data)


def fetch_gi(workers=6):
    import urllib.parse  # noqa: F401  (供 gi_one 使用)
    dest = CORPORA / "gi-ebook"
    dest.mkdir(parents=True, exist_ok=True)
    files = gi_files()
    print(f"原神文本 {len(files)} 个 md → {dest}")
    ok = fail = cached = 0
    bytes_total = 0
    t0 = time.time()
    with ThreadPoolExecutor(max_workers=workers) as ex:
        futs = {ex.submit(gi_one, p, dest): p for p in files}
        for n, f in enumerate(as_completed(futs), 1):
            try:
                path, status, size = f.result()
                bytes_total += size
                if status == "ok":
                    ok += 1
                else:
                    cached += 1
            except Exception as e:  # noqa: BLE001
                fail += 1
                print("  FAIL", futs[f], str(e)[:80])
            if n % 50 == 0:
                print(f"  {n}/{len(files)} ok={ok} cached={cached} fail={fail} "
                      f"{bytes_total/1e6:.1f}MB {time.time()-t0:.0f}s")
    print(f"完成：ok={ok} cached={cached} fail={fail} 共 {bytes_total/1e6:.1f}MB，{time.time()-t0:.0f}s")


# ---------------- 星穹铁道书籍 ----------------
def book_index():
    html = http("https://starrailstation.com/cn/books").decode("utf-8", "ignore")
    rows = re.findall(
        r'\{"name":"((?:[^"\\]|\\.){1,160}?)","iconPath":"[0-9a-f]{10,}","worldId":\d+,"volumeCount":(\d+),"pageId":"(\d+)"\}',
        html)
    if not rows:
        raise RuntimeError("书架页没解析到条目（页面结构可能变了）")
    out, seen = [], set()
    for name, vol, pid in rows:
        if pid in seen:
            continue
        seen.add(pid)
        try:
            nm = json.loads('"' + name + '"')
        except Exception:  # noqa: BLE001
            nm = name
        out.append({"name": strip_tags(nm), "volumeCount": int(vol), "pageId": pid})
    return out


def parse_page_config(html):
    i = html.find("window.PAGE_CONFIG")
    if i < 0:
        return None
    j = html.find("{", i)
    depth = 0
    for k in range(j, len(html)):
        if html[k] == "{":
            depth += 1
        elif html[k] == "}":
            depth -= 1
            if depth == 0:
                return json.loads(html[j:k + 1])
    return None


def hsr_one(item, dest):
    pid = item["pageId"]
    out = dest / f"{pid}.md"
    if out.exists() and out.stat().st_size > 0:
        return pid, "cached", out.stat().st_size
    html = http(f"https://starrailstation.com/cn/book/{pid}").decode("utf-8", "ignore")
    cfg = parse_page_config(html)
    if not cfg:
        raise RuntimeError("无 PAGE_CONFIG")
    parts = [f"# {strip_tags(cfg.get('name') or item['name'])}", ""]
    desc = strip_tags(cfg.get("desc") or "")
    if desc:
        parts += [desc, ""]
    for vol in cfg.get("volumes", []):
        vt = strip_tags(vol.get("localTitle") or vol.get("title") or "")
        body = strip_tags(vol.get("localDesc") or "")
        if vt:
            parts += [f"## {vt}", ""]
        if body:
            parts += [body, ""]
    text = "\n".join(parts).strip() + "\n"
    out.write_text(text, encoding="utf-8")
    return pid, "ok", len(text)


def fetch_hsr(limit=None, workers=6, delay=0.15):
    dest = CORPORA / "hsr-books"
    dest.mkdir(parents=True, exist_ok=True)
    idx = book_index()
    if limit:
        idx = idx[:limit]
    print(f"书籍 {len(idx)} 本 → {dest}")
    ok = fail = cached = chars = 0
    failed = []
    t0 = time.time()

    def run(item):
        res = hsr_one(item, dest)
        time.sleep(delay)
        return res

    with ThreadPoolExecutor(max_workers=workers) as ex:
        futs = {ex.submit(run, it): it for it in idx}
        for n, f in enumerate(as_completed(futs), 1):
            it = futs[f]
            try:
                pid, status, size = f.result()
                if status == "ok":
                    ok += 1
                else:
                    cached += 1
                chars += size
            except Exception as e:  # noqa: BLE001
                fail += 1
                failed.append({"pageId": it["pageId"], "name": it["name"], "error": str(e)[:100]})
            if n % 50 == 0:
                print(f"  {n}/{len(idx)} ok={ok} cached={cached} fail={fail} "
                      f"chars={chars} {time.time()-t0:.0f}s")

    manifest = {
        "source": "https://starrailstation.com/cn/books",
        "fetched_at": time.strftime("%Y-%m-%d %H:%M"),
        "requested": len(idx), "ok": ok, "cached": cached, "failed": len(failed),
        "total_chars": chars, "failed_items": failed,
    }
    (dest / "_manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=1), encoding="utf-8")
    print("完成:", {k: manifest[k] for k in ("requested", "ok", "cached", "failed", "total_chars")},
          f"{time.time()-t0:.0f}s")


def main():
    what = sys.argv[1] if len(sys.argv) > 1 else ""
    arg = int(sys.argv[2]) if len(sys.argv) > 2 else None
    if what == "gi":
        fetch_gi(workers=arg or 6)
    elif what == "hsr":
        fetch_hsr(limit=arg, workers=6)
    else:
        print(__doc__)


if __name__ == "__main__":
    main()
