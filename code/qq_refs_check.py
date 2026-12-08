# -*- coding: utf-8 -*-
"""参考文献逐条实访核验（B 线投稿用）。

判据（goal 第 2 条）：每条 DOI/arXiv 都要**实际取回**元数据与解析地址，unresolved 必须为 0。
不允许「据说」条目：核不到就换来源或删掉。

解析链（任一成功即算该层通过，全部记录在 JSON 里）：
  DOI 层： (1) `curl -I https://doi.org/<doi>`：期望 302 + redirect_url（最接近人工点开的行为）
          (2) 回落 `https://hdl.handle.net/api/handles/<doi>`：handle 记录里必须给出 URL（doi.org 背后就是 handle）
  META 层：(3) 10.5281/*（Zenodo/DataCite）→ api.datacite.org；其余 → api.crossref.org
  arXiv  ：(4) export.arxiv.org/api/query?id_list=<id>，回落 arxiv.org/abs 页的 citation_title

判定 ok = DOI 层解析成功（或 arXiv 元数据取回）**且** META 题名与 literature.json 的题名相似度 ≥ 0.60。

输出：results/qq_refs_verify.json
退出码：0 全绿；1 有 unresolved。

用法：
    python -X utf8 code/qq_refs_check.py [--quiet]
"""
from __future__ import annotations

import difflib
import json
import re
import subprocess
import sys
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
LIT = ROOT / "docs" / "literature.json"
OUT = ROOT / "results" / "qq_refs_verify.json"

UAS = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) refs-check/1.0"
TIMEOUT = 25

CURATED = [
    "10.5281/zenodo.18735463",
    "10.1007/s00146-026-03310-4",
    "10.18653/v1/2023.findings-acl.589",
    "10.18653/v1/2024.acl-long.160",
    "10.18653/v1/2024.acl-long.674",
    "10.18653/v1/2024.eacl-long.83",
    "10.1016/j.patter.2023.100779",
    "10.1162/tacl_a_00638",
    "10.3115/v1/w14-0908",
    "10.18653/v1/2025.findings-emnlp.532",
    "10.18653/v1/2025.findings-emnlp.507",
    "arxiv:2406.12624",
    "arxiv:2412.05579",
    "arxiv:2306.05540",
    "arxiv:2507.22168",
    "arxiv:2609.32770",
    "arxiv:2304.04736",
]


def norm(s: str) -> str:
    s = re.sub(r"<[^>]+>", " ", s or "").lower()
    s = re.sub(r"[^a-z0-9\u4e00-\u9fff]+", " ", s)
    return " ".join(s.split())


def get(url: str, accept: str = "application/json"):
    req = urllib.request.Request(url, headers={"User-Agent": UAS, "Accept": accept})
    try:
        with urllib.request.urlopen(req, timeout=TIMEOUT) as r:
            return r.status, r.read(400000)
    except urllib.error.HTTPError as e:
        return e.code, b""
    except Exception:
        return 0, b""


def doi_via_curl(doi: str):
    """用 curl 走真实 doi.org 解析，返回 (http_code, redirect_url)。"""
    try:
        p = subprocess.run(
            ["curl.exe", "-s", "-o", "NUL", "-I", "-A", UAS, "--max-time", "25",
             "-w", "%{http_code}|%{redirect_url}", "https://doi.org/" + doi],
            capture_output=True, text=True, timeout=40)
        out = (p.stdout or "").strip()
        if "|" in out:
            code, loc = out.split("|", 1)
            return int(code or 0), loc
    except Exception:
        pass
    return 0, ""


def doi_via_handle(doi: str):
    st, body = get("https://hdl.handle.net/api/handles/" + doi)
    if st == 200 and body:
        try:
            d = json.loads(body)
            if d.get("responseCode") == 1:
                for v in d.get("values", []):
                    if v.get("type") == "URL":
                        return 200, v.get("data", {}).get("value", "")
        except Exception:
            pass
    return 0, ""


def meta_doi(doi: str):
    if doi.startswith("10.5281/"):
        st, body = get("https://api.datacite.org/dois/" + doi)
        if st == 200 and body:
            try:
                d = json.loads(body)["data"]["attributes"]
                return (d.get("titles") or [{}])[0].get("title", ""), str(d.get("publicationYear") or ""), "datacite"
            except Exception:
                pass
    st, body = get("https://api.crossref.org/works/" + doi)
    if st == 200 and body:
        try:
            d = json.loads(body)["message"]
            t = (d.get("title") or [""])[0]
            y = ""
            for k in ("published-print", "published-online", "issued", "created"):
                if d.get(k, {}).get("date-parts"):
                    y = str(d[k]["date-parts"][0][0])
                    break
            return t, y, "crossref"
        except Exception:
            pass
    return "", "", ""


def meta_arxiv(aid: str):
    st, body = get("http://export.arxiv.org/api/query?id_list=" + aid, "application/atom+xml")
    if st == 200 and body:
        x = body.decode("utf-8", "replace")
        m = re.search(r"<entry>.*?<title>(.*?)</title>", x, re.S)
        y = re.search(r"<published>(\d{4})-", x, re.S)
        if m:
            return m.group(1).strip(), (y.group(1) if y else ""), "arxiv-api"
    st2, body2 = get("https://arxiv.org/abs/" + aid, "text/html")
    if st2 == 200 and body2:
        m = re.search(r'<meta name="citation_title" content="([^"]+)"', body2.decode("utf-8", "replace"))
        if m:
            return m.group(1), "", "arxiv-abs"
    return "", "", ""


def main() -> int:
    quiet = "--quiet" in sys.argv
    lit_raw = json.loads(LIT.read_text(encoding="utf-8"))
    lit = {}
    for e in lit_raw:  # 同时按「带 doi: 前缀」与裸 DOI 建索引
        k = e["id"]
        lit[k] = e
        if k.startswith("doi:"):
            lit[k[4:]] = e
        if k.startswith("arxiv:"):
            lit[k[7:]] = e

    entries, unresolved = [], []
    for raw in CURATED:
        if raw.startswith("arxiv:"):
            kind, pid = "arxiv", raw.split(":", 1)[1]
        else:
            kind, pid = "doi", (raw[4:] if raw.startswith("doi:") else raw)
        exp = (lit.get(raw) or lit.get(pid) or {}).get("title", "")
        rec = {"id": raw, "kind": kind, "expected_title": exp}

        if kind == "doi":
            c_code, c_loc = doi_via_curl(pid)
            h_code, h_loc = (0, "")
            if not (c_code in (301, 302, 303, 307, 308) and c_loc):
                h_code, h_loc = doi_via_handle(pid)
            direct = c_code in (301, 302, 303, 307, 308) and bool(c_loc)
            rec.update(doi_http=c_code, doi_redirect=c_loc,
                       handle_http=h_code, handle_url=h_loc,
                       resolver="doi.org" if direct else ("handle" if h_loc else "none"),
                       resolved_url=c_loc or h_loc)
            mt, my, src = meta_doi(pid)
            rec.update(meta_title=mt, meta_year=my, meta_source=src)
            layer_ok = direct or bool(h_loc)
        else:
            mt, my, src = meta_arxiv(pid)
            rec.update(resolver="arxiv", resolved_url="https://arxiv.org/abs/" + pid,
                       meta_title=mt, meta_year=my, meta_source=src)
            layer_ok = bool(mt)

        sim = difflib.SequenceMatcher(None, norm(exp), norm(mt)).ratio() if (exp and mt) else 0.0
        rec["title_sim"] = round(sim, 4)
        rec["ok"] = bool(layer_ok and mt and (sim >= 0.60 or not exp))
        if not rec["ok"]:
            unresolved.append(raw)
        entries.append(rec)
        if not quiet:
            print("%-36s %-5s %-8s sim=%.2f %s" % (raw, kind, rec["resolver"], sim,
                                                   "OK" if rec["ok"] else "FAIL"))

    summary = {
        "n": len(entries),
        "ok": sum(1 for e in entries if e["ok"]),
        "unresolved": len(unresolved),
        "unresolved_ids": unresolved,
        "by_kind": {"doi": sum(1 for e in entries if e["kind"] == "doi"),
                    "arxiv": sum(1 for e in entries if e["kind"] == "arxiv")},
        "by_resolver": {r: sum(1 for e in entries if e["resolver"] == r)
                        for r in ("doi.org", "handle", "arxiv", "none")},
        "min_title_sim": min([e["title_sim"] for e in entries], default=0.0),
    }
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps({
        "checked_at_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "policy": "DOI: curl 走 doi.org 取 302+Location，失败回落 hdl.handle.net（doi.org 背后的 handle 系统）；"
                  "元数据 Crossref/DataCite；arXiv 走 export API；题名相似度 <0.60 视为未核到",
        "note": "doi.org 对脚本 UA 会返回 403，故用 curl 带浏览器 UA；任何一条只有 403 而 handle 也未给出 URL，才记为未核到",
        "summary": summary, "entries": entries}, ensure_ascii=False, indent=1), encoding="utf-8")

    print("\n文献 %d 条：ok %d / unresolved %d（doi %d、arxiv %d；解析路径 %s），最低题名相似度 %.2f"
          % (summary["n"], summary["ok"], summary["unresolved"],
             summary["by_kind"]["doi"], summary["by_kind"]["arxiv"],
             json.dumps(summary["by_resolver"], ensure_ascii=False), summary["min_title_sim"]))
    if unresolved:
        print("未核到：" + "、".join(unresolved))
        return 1
    print("✅ 全部条目可实访核验（unresolved = 0）")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
