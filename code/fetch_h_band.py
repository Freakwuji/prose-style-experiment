# -*- coding: utf-8 -*-
"""取 H 带外部语料（王晋康）：从公开 GitHub 仓库按原文直链下载，落盘到 `作品/_H带外部/<作者>/`。

## 为什么走这个源
§V3.1(2) 要求 H 带「多作者、同语域、同体裁」。盘上只有何夕一位同行，缺口是**第二作者**。
候选源的评估（含被否决的）：

| 源 | 结论 |
|---|---|
| 盗版小说站（不拉磨 / 迪读 / 祖书屋 / 大众小说网 …） | **不用**：页面需 JS、结构易变，脚本无法复跑（违反「结论必须能由仓库内脚本复跑」），且转载版常有 OCR 噪声 |
| `VeejaLiu/ScienceFictionCollection`（GitHub，public，1217★） | **采用**：有 `010 - 王晋康` 整目录，raw 直链稳定，可用 commit sha 钉版本复跑 |

**授权情况**：这些作品版权归王晋康及各出版方所有，该仓库只是公开整理，**不构成授权**。
因此本脚本只把文本落盘到 `作品/`，而 `.gitignore` 已排除 `/作品/`：语料**不入库**，
仓库里只留「怎么取、取了什么、多大」的记录（`results/gate.json` 的 provenance 段）。

用法：
    python code/fetch_h_band.py            # 下载王晋康目录（跳过已存在）
    python code/fetch_h_band.py --list     # 只列目录，不下载
"""
from __future__ import annotations

import json
import sys
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT_ROOT = ROOT / "作品" / "_H带外部"

REPO = "VeejaLiu/ScienceFictionCollection"
REF = "HEAD"          # 想钉死版本时换成具体 sha
AUTHORS = {"王晋康": "010 - 王晋康"}
UA = {"User-Agent": "dsh-style-experiment/1.0"}


def api(path: str):
    url = f"https://api.github.com/repos/{REPO}/contents/{urllib.parse.quote(path)}?ref={REF}"
    req = urllib.request.Request(url, headers={**UA, "Accept": "application/vnd.github+json"})
    with urllib.request.urlopen(req, timeout=40) as r:
        return json.load(r)


def raw(path: str) -> bytes:
    url = f"https://raw.githubusercontent.com/{REPO}/{REF}/{urllib.parse.quote(path)}"
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=90) as r:
        return r.read()


def main() -> int:
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass
    list_only = "--list" in sys.argv

    for author, path in AUTHORS.items():
        items = api(path)
        files = [d for d in items if d["type"] == "file" and d["name"].lower().endswith((".txt", ".md"))]
        print(f"== {author} == {len(files)} 个文本")
        dst = OUT_ROOT / author
        dst.mkdir(parents=True, exist_ok=True)
        got = skipped = 0
        for f in files:
            target = dst / f["name"]
            if list_only:
                print(f"   {f['size']:>8}  {f['name']}")
                continue
            if target.exists() and target.stat().st_size == f["size"]:
                skipped += 1
                continue
            target.write_bytes(raw(f["path"]))
            got += 1
        if not list_only:
            print(f"   新增 {got}，已存在 {skipped}，目录 {dst}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
