# -*- coding: utf-8 -*-
"""从 docs/literature.json + Crossref/DataCite 生成论文「参考文献」节，写进 main.md 的标记区。

单一口径：条目清单 = code/qq_refs_check.py 的 CURATED（核验脚本与生成脚本共用同一份 id 列表），
所以「表里引的、正文列的、脚本核的」三者必然同源。

用法：
    python -X utf8 code/qq_refs_build.py          # 生成并写入 main.md（幂等）
    python -X utf8 code/qq_refs_build.py --check  # 只检查标记区是否存在且条目数一致，不写盘
"""
from __future__ import annotations

import json
import re
import sys
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
from qq_refs_check import CURATED  # noqa: E402

LIT = ROOT / "docs" / "literature.json"
MAIN = ROOT / "paper" / "B线" / "main.md"
CACHE = ROOT / "results" / "qq_refs_meta.json"
BEGIN = "<!-- REFS:BEGIN 由 code/qq_refs_build.py 生成，禁手改 -->"
END = "<!-- REFS:END -->"
UA = "Mozilla/5.0 refs-build/1.0"


def get(url: str):
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=25) as r:
            return r.status, r.read(400000)
    except urllib.error.HTTPError as e:
        return e.code, b""
    except Exception:
        return 0, b""


def fetch_meta(doi: str) -> dict:
    """取 {authors:[...], venue, year, title}。"""
    out = {"authors": [], "venue": "", "year": "", "title": ""}
    if doi.startswith("10.5281/"):
        st, body = get("https://api.datacite.org/dois/" + doi)
        if st == 200 and body:
            a = json.loads(body)["data"]["attributes"]
            out["title"] = (a.get("titles") or [{}])[0].get("title", "")
            out["year"] = str(a.get("publicationYear") or "")
            out["venue"] = ((a.get("publisher") or "") if isinstance(a.get("publisher"), str) else "")
            for c in a.get("creators") or []:
                nm = c.get("name") or ""
                if not nm:
                    nm = ", ".join(x for x in [c.get("familyName"), c.get("givenName")] if x)
                if nm:
                    out["authors"].append(nm)
            return out
    st, body = get("https://api.crossref.org/works/" + doi)
    if st == 200 and body:
        m = json.loads(body)["message"]
        out["title"] = (m.get("title") or [""])[0]
        out["venue"] = (m.get("container-title") or [""])[0] or (m.get("publisher") or "")
        for k in ("published-print", "published-online", "issued"):
            if m.get(k, {}).get("date-parts"):
                out["year"] = str(m[k]["date-parts"][0][0])
                break
        for c in m.get("author") or []:
            nm = ", ".join(x for x in [c.get("family"), c.get("given")] if x)
            if nm:
                out["authors"].append(nm)
    return out


def short_authors(a: list[str]) -> str:
    if not a:
        return "（集体作者，见 DOI 记录）"
    a = [x.replace("  ", " ").strip() for x in a if x.strip()]
    if len(a) == 1:
        return a[0]
    if len(a) <= 3:
        return ", ".join(a)
    return ", ".join(a[:3]) + ", et al."


def main() -> int:
    check_only = "--check" in sys.argv
    lit_raw = json.loads(LIT.read_text(encoding="utf-8"))
    lit = {}
    for e in lit_raw:
        lit[e["id"]] = e
        if e["id"].startswith("doi:"):
            lit[e["id"][4:]] = e
        if e["id"].startswith("arxiv:"):
            lit[e["id"][7:]] = e

    cache = json.loads(CACHE.read_text(encoding="utf-8")) if CACHE.exists() else {}
    rows, dirty = [], False
    for raw in CURATED:
        key = raw[4:] if raw.startswith("doi:") else raw
        e = lit.get(raw) or lit.get(key) or {}
        title = e.get("title", "")
        year = str(e.get("year", ""))
        venue = e.get("venue", "")
        authors = e.get("authors") or []
        url = e.get("url") or ("https://doi.org/" + key if not raw.startswith("arxiv:") else "https://arxiv.org/abs/" + key)

        if not authors:
            c = cache.get(key)
            if not c:
                c = fetch_meta(key) if not raw.startswith("arxiv:") else {"authors": []}
                cache[key] = c
                dirty = True
            authors = c.get("authors") or []
            venue = venue or c.get("venue", "")
            year = year or c.get("year", "")
        rows.append({
            "id": raw,
            "authors": short_authors(authors),
            "year": year,
            "title": title,
            "venue": venue,
            "url": url,
        })

    if dirty and not check_only:
        CACHE.parent.mkdir(parents=True, exist_ok=True)
        CACHE.write_text(json.dumps(cache, ensure_ascii=False, indent=1), encoding="utf-8")

    body = [BEGIN, "", "## 参考文献", ""]
    for i, r in enumerate(rows, 1):
        v = (" " + r["venue"] + ".") if r["venue"] else ""
        body.append("[%d] %s (%s). %s.%s %s" % (i, r["authors"], r["year"] or "n.d.", r["title"], v, r["url"]))
    body += ["", END]

    text = MAIN.read_text(encoding="utf-8")
    pat = re.compile(re.escape(BEGIN) + r".*?" + re.escape(END), re.S)
    if check_only:
        m = pat.search(text)
        if not m:
            print("❌ main.md 里没有参考文献标记区")
            return 1
        n = len(re.findall(r"^\[\d+\] ", m.group(0), re.M))
        print("标记区条目数 %d / CURATED %d %s" % (n, len(CURATED), "✅" if n == len(CURATED) else "❌"))
        return 0 if n == len(CURATED) else 1

    block = "\n".join(body)
    if pat.search(text):
        text = pat.sub(block, text, count=1)
    else:
        text = text.rstrip("\n") + "\n\n" + block + "\n"
    MAIN.write_text(text, encoding="utf-8")
    print("已写入参考文献 %d 条（用户缺作者者已用 Crossref/DataCite 补齐，缓存 results/qq_refs_meta.json）" % len(rows))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
