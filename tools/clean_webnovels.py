#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""清洗网文语料（去站点水印行 / 目录行 / 页码行）并重测指标，和作者、AI 做对照。

输出：
  data/corpora/webnovels/<书名>.txt   清洗后的正文（供后续基线/训练用）
  results/corpus_webnovels.json      清单 + 窗口基线 + 与作者基线的复合距离 + 与 AI 的对照
"""
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))

from metrics import MAIN_METRICS, _agg, metrics, n_chars, paragraphs  # noqa: E402

DEST = ROOT / "data" / "corpora" / "webnovels"
BASE = json.loads((ROOT / "results" / "baseline.json").read_text(encoding="utf-8"))
M1 = json.loads((ROOT / "results" / "results.json").read_text(encoding="utf-8"))
M2 = json.loads((ROOT / "results" / "results_m2.json").read_text(encoding="utf-8"))
M3 = json.loads((ROOT / "results" / "results_m3.json").read_text(encoding="utf-8"))

WM = ["笔趣阁", "本章未完", "请收藏", "最新章节", "www.", "http", "手机版", "无弹窗", "首发",
      "更新最快", "加入书签", "百度搜索", "投推荐票", "月票", "全文阅读", "免费阅读", "txt下载",
      "一秒记住", "顶点小说", "笔趣", "请记住本书"]
CHAPTER = re.compile(r"^\s*第\s*[0-9零一二三四五六七八九十百千万两]{1,9}\s*[章节回卷]")
CAP_WINDOWS = 1500
LO, HI = 700, 1300


def read_any(p):
    raw = p.read_bytes()
    for enc in ("utf-8", "utf-8-sig", "gb18030", "gbk"):
        try:
            t = raw.decode(enc)
            if t.count("\ufffd") < 50:
                return t.replace("\r\n", "\n"), enc
        except UnicodeDecodeError:
            continue
    return raw.decode("utf-8", "ignore").replace("\r\n", "\n"), "utf-8(ignore)"


def is_dir_line(line):
    """目录行：章节标题后带省略号或页码，或整行只有章节号+标题且很短。"""
    s = line.strip()
    if not s:
        return True
    if len(s) <= 30 and CHAPTER.match(s) and not re.search(r"[。！？…”,]", s[6:]):
        # 正文第一章的标题行也会命中，只当"连续出现"时才判目录（这里保守：留给调用方统计）
        return True
    if re.fullmatch(r"[\d\s\.\-—－…、]+", s):
        return True
    return False


def clean(text):
    lines = text.split("\n")
    kept, removed_wm, removed_dir = [], 0, 0
    for i, line in enumerate(lines):
        if any(w in line for w in WM):
            removed_wm += 1
            continue
        s = line.strip()
        if not s:
            continue
        # 只删掉开头 200 行里像目录的行（后续正文里的章节标题保留，指标里会当普通行）
        if i < 200 and is_dir_line(line):
            removed_dir += 1
            continue
        kept.append(s)
    return "\n".join(kept), removed_wm, removed_dir


def windows_of(text, cap=CAP_WINDOWS):
    rows, buf = [], ""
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


def d_common(m, mu, sigma):
    zs = {k: abs(m[k] - mu[k]) / sigma[k] for k in MAIN_METRICS}
    return sum(zs.values()) / len(zs), zs


def main():
    files = sorted([p for p in ROOT.glob("*.txt") if p.is_file()], key=lambda p: -p.stat().st_size)
    DEST.mkdir(parents=True, exist_ok=True)
    au, ai = BASE["chapters"], BASE["action_dense"]
    ai_rows = [s for src in (M1, M2, M3) for s in src["samples"] if s.get("status") == "ok"]
    ai_pool = {k: sum(s["metrics"][k] for s in ai_rows) / len(ai_rows) for k in MAIN_METRICS}
    out = {"note": "网文语料（本地统计，不外发正文）；清洗后等距抽样窗口；对照口径=作者整章基线 σ",
           "author_chapters": {k: au["mu"][k] for k in MAIN_METRICS},
           "ai_pooled": {k: round(v, 3) for k, v in ai_pool.items()},
           "novels": {}}
    print(f"作者整章基线: " + " ".join(f"{k}={au['mu'][k]:.2f}" for k in MAIN_METRICS))
    print(f"AI 池化均值:  " + " ".join(f"{k}={ai_pool[k]:.2f}" for k in MAIN_METRICS))
    for p in files:
        raw, enc = read_any(p)
        text, wm, dl = clean(raw)
        rows, total = windows_of(text)
        if not rows:
            print("跳过（无窗口）:", p.name)
            continue
        w = _agg(rows, n_key="n_windows")
        mu = w["mu"]
        (DEST / (p.stem + ".txt")).write_text(text, encoding="utf-8")
        dist, zs = d_common({k: mu[k] for k in MAIN_METRICS}, au["mu"], au["sigma"])
        info = {
            "file": p.name, "encoding": enc,
            "chars_raw": n_chars(raw), "chars_clean": n_chars(text),
            "removed_watermark_lines": wm, "removed_toc_lines": dl,
            "windows_used": len(rows), "windows_total": total,
            "windows": w,
            "distance_to_author_common_sigma": round(dist, 4),
            "z_vs_author": {k: round(v, 2) for k, v in zs.items()},
        }
        out["novels"][p.name] = info
        print(f"[{p.name}] {info['chars_clean']}字 窗{len(rows)}/{total} "
              f"均句长{mu['mean_sent_len']:.2f} 引号{mu['quote_per1k']:.2f} 破折号{mu['dash_per1k']:.2f} "
              f"距离{info['distance_to_author_common_sigma']:.4f} 去掉{wm}行水印/{dl}行目录")
    dest = ROOT / "results" / "corpus_webnovels.json"
    out["total_chars_raw"] = sum(v["chars_raw"] for v in out["novels"].values())
    out["total_chars_clean"] = sum(v["chars_clean"] for v in out["novels"].values())
    dest.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print("总字数:", out["total_chars_clean"], "（原始", out["total_chars_raw"], "）")
    print("写入", dest)


if __name__ == "__main__":
    main()
