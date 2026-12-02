# -*- coding: utf-8 -*-
"""人评看板：把库里的「判断 + 点评」抓下来，生成一张静态网页。

用法：
    python code/make_board.py                 # 默认读两张表，写到 tmp/board/index.html
    python code/make_board.py --tag h3c       # 只看一轮
    python code/make_board.py --out board.html

数据来源：CloudBase PostgreSQL（`tcb db execute`，本机 CLI 已登录）
    public.eval_answers      tag, uid, item, pick, ord, ms, note, note_a, note_b
    public.eval_annotations  tag, uid, item, side, start_off, end_off, sent_text, comment, kind

臂名映射读 `results/eval_keys/<tag>.json`（两段页 {pid:{a,b}}；四选一页 {keys:{pid:[arm…]}}）。
**看板不部署**：含评者 uid 与想法原文，默认只落本地 tmp/board/（已被 .gitignore 忽略）。
"""
from __future__ import annotations

import html
import json
import subprocess
import sys
import time
from collections import defaultdict
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
KEYS = ROOT / "results" / "eval_keys"
OUT_DEFAULT = ROOT / "tmp" / "board" / "index.html"

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass


# ---------------------------------------------------------------- 取数
def run_sql(sql: str) -> dict:
    last = ""
    for _ in range(5):
        p = subprocess.run(
            ["cmd", "/c", "tcb", "db", "execute", "--sql", sql, "--json"],
            cwd=str(ROOT / "cloudbase"),
            capture_output=True, text=True, encoding="utf-8", errors="replace",
        )
        raw = (p.stdout or "") + (p.stderr or "")
        try:
            s = raw[raw.index("{"): raw.rindex("}") + 1]
            obj = json.loads(s)
        except Exception:
            last = raw[:200]
            time.sleep(2)
            continue
        if "data" in obj:
            return obj["data"]
        last = raw[:200]
        time.sleep(2)
    raise SystemExit(f"查询失败：{last}")


def rows_of(sql: str) -> list[dict]:
    data = run_sql(sql)
    cols = data.get("Columns") or []
    out = []
    for r in data.get("Rows") or []:
        vals = json.loads(r) if isinstance(r, str) else r
        out.append({c: v for c, v in zip(cols, vals)})
    return out


def load_keys(tag: str):
    p = KEYS / f"{tag}.json"
    if not p.exists():
        return None
    try:
        k = json.loads(p.read_text(encoding="utf-8"))
    except Exception:
        return None
    if isinstance(k, dict) and "keys" in k:      # 四选一页
        return {"kind": "multi", "keys": k["keys"]}
    return {"kind": "pair", "keys": k}


def arm_of(tag: str, item: str, pick: str, ordv):
    """把「选了甲/乙」还原成臂名。"""
    km = load_keys(tag)
    if not km:
        return ""
    if km["kind"] == "multi":
        arms = km["keys"].get(item)
        try:
            i = int(pick)
        except (TypeError, ValueError):
            return ""
        return arms[i] if arms and 0 <= i < len(arms) else ""
    m = km["keys"].get(item) or {}
    a, b = m.get("a", "?"), m.get("b", "?")
    f = int(ordv or 0)
    left, right = (b, a) if f else (a, b)   # 甲=b 表示翻面
    return left if pick == "甲" else right


def side_label(side: str) -> str:
    if side in ("甲", "乙"):
        return side
    try:
        return "甲乙丙丁戊己"[int(side)]
    except (ValueError, IndexError):
        return side or "?"


# ---------------------------------------------------------------- 渲染
CSS = """
:root{--fg:#1b1b1f;--muted:#6b6b73;--line:#e5e5ea;--bg:#fafafa;--accent:#0f62fe;--hi:#fff2a8}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--fg);
 font:15px/1.65 -apple-system,BlinkMacSystemFont,"PingFang SC","Microsoft YaHei",sans-serif}
.wrap{max-width:1040px;margin:0 auto;padding:26px 18px 80px}
h1{font-size:22px;margin:0 0 4px}
.sub{color:var(--muted);font-size:13px;margin-bottom:22px}
section{background:#fff;border:1px solid var(--line);border-radius:14px;padding:16px 18px;margin:0 0 18px}
h2{font-size:17px;margin:0 0 4px;display:flex;align-items:baseline;gap:10px}
h2 .pill{font-size:12px;font-weight:400;color:var(--muted);border:1px solid var(--line);
 border-radius:999px;padding:2px 9px}
.tally{font-size:13px;color:var(--muted);margin:2px 0 12px}
details{border:1px solid var(--line);border-radius:10px;padding:8px 12px;margin:8px 0;background:#fcfcfd}
summary{cursor:pointer;font-weight:600;font-size:14px}
summary .meta{font-weight:400;color:var(--muted);font-size:12px;margin-left:8px}
table{width:100%;border-collapse:collapse;margin:10px 0;font-size:13.5px}
th,td{text-align:left;padding:6px 8px;border-bottom:1px solid #f0f0f3;vertical-align:top}
th{color:var(--muted);font-weight:500;font-size:12px}
code{font:12.5px ui-monospace,Consolas,monospace;background:#f3f4f6;border-radius:4px;padding:1px 4px}
.q{background:var(--hi);border-radius:4px;padding:1px 3px}
.ann{margin:8px 0 0;padding:0;list-style:none}
.ann li{border-left:3px solid var(--hi);padding:6px 10px;margin:7px 0;background:#fffdf3;border-radius:0 8px 8px 0}
.ann .rng{color:var(--muted);font-size:12px}
.ann .cmt{color:#0f62fe;font-size:13px;margin-top:2px}
.empty{color:var(--muted);font-size:13px}
.tagline{font-size:12px;color:var(--muted);margin-top:14px}
"""


def esc(s) -> str:
    return html.escape(str(s if s is not None else ""))


def fmt_ms(ms) -> str:
    try:
        v = int(ms)
    except (TypeError, ValueError):
        return "—"
    if v < 1000:
        return f"{v}ms"
    if v < 60000:
        return f"{v/1000:.1f}s"
    return f"{v/60000:.1f}分"


def build(answers: list[dict], annos: list[dict], only_tag: str | None) -> str:
    by_tag: dict[str, dict[str, list]] = defaultdict(lambda: defaultdict(lambda: {"ans": [], "ann": []}))
    for a in answers:
        t = a.get("tag") or "?"
        if only_tag and t != only_tag:
            continue
        by_tag[t][a.get("uid") or "?"]["ans"].append(a)
    for x in annos:
        t = x.get("tag") or "?"
        if only_tag and t != only_tag:
            continue
        by_tag[t][x.get("uid") or "?"]["ann"].append(x)

    parts = [
        "<!doctype html><html lang=\"zh-CN\"><head><meta charset=\"utf-8\">",
        "<meta name=\"viewport\" content=\"width=device-width,initial-scale=1\">",
        "<title>人评看板</title><style>", CSS, "</style></head><body><div class=\"wrap\">",
        "<h1>人评看板</h1>",
        f"<div class=\"sub\">生成于 {datetime.now():%Y-%m-%d %H:%M} · "
        f"{len(answers)} 条判断 / {len(annos)} 条点评 · 数据源 CloudBase PostgreSQL</div>",
    ]
    if not by_tag:
        parts.append('<section><p class="empty">库里还没有数据。</p></section>')
    for tag in sorted(by_tag, key=lambda t: (-len(by_tag[t]), t)):
        people = by_tag[tag]
        n_ans = sum(len(v["ans"]) for v in people.values())
        n_ann = sum(len(v["ann"]) for v in people.values())
        parts.append("<section>")
        parts.append(f"<h2>{esc(tag)}<span class=\"pill\">{len(people)} 位评者 · "
                     f"{n_ans} 判断 · {n_ann} 点评</span></h2>")
        # 逐题汇总：谁选了什么
        per_item: dict[str, list[str]] = defaultdict(list)
        for uid, v in people.items():
            for a in v["ans"]:
                arm = arm_of(tag, a.get("item") or "", a.get("pick") or "", a.get("ord"))
                per_item[a.get("item") or "?"].append(
                    f"{uid[:6]}→{esc(a.get('pick'))}{f'({esc(arm)})' if arm else ''}")
        if per_item:
            tally = "；".join(f"<code>{esc(it)}</code> " + "，".join(v) for it, v in sorted(per_item.items()))
            parts.append(f"<div class=\"tally\">逐题：{tally}</div>")
        # 每人
        for uid in sorted(people, key=lambda u: -len(people[u]["ans"])):
            v = people[uid]
            total = sum(int(a.get("ms") or 0) for a in v["ans"])
            parts.append("<details open><summary>" + esc(uid[:12]) +
                         f"<span class=\"meta\">{len(v['ans'])} 判断 · {len(v['ann'])} 点评 · "
                         f"总用时 {fmt_ms(total)}</span></summary>")
            if v["ans"]:
                parts.append("<table><tr><th>题</th><th>选了</th><th>对应臂</th><th>用时</th><th>段评（甲 / 乙）</th></tr>")
                for a in sorted(v["ans"], key=lambda x: str(x.get("item"))):
                    arm = arm_of(tag, a.get("item") or "", a.get("pick") or "", a.get("ord"))
                    na = (a.get("note_a") or "").strip()
                    nb = (a.get("note_b") or "").strip()
                    side_notes = "；".join(
                        [f"甲：{na}" if na else "", f"乙：{nb}" if nb else ""]
                    ).strip("；") or (a.get("note") or "—")
                    parts.append("<tr><td><code>" + esc(a.get("item")) + "</code></td><td>" +
                                 esc(a.get("pick")) + "</td><td>" + esc(arm) + "</td><td>" +
                                 fmt_ms(a.get("ms")) + "</td><td>" +
                                 esc(side_notes) + "</td></tr>")
                parts.append("</table>")
            if v["ann"]:
                grouped: dict[str, list] = defaultdict(list)
                for x in v["ann"]:
                    grouped[x.get("item") or "?"].append(x)
                for item, items in sorted(grouped.items()):
                    parts.append(f"<div class=\"tagline\">{esc(item)}</div><ul class=\"ann\">")
                    for x in sorted(items, key=lambda y: int(y.get("start_off") or 0)):
                        s = int(x.get("start_off") or 0) + 1
                        e = int(x.get("end_off") or 0)
                        side = side_label(x.get("side") or "")
                        cm = x.get("comment")
                        parts.append(
                            f"<li><span class=\"rng\">{esc(side)} · 第{s}–{e}字 · {esc(x.get('kind') or '')}</span>"
                            f"<div class=\"q\">{esc(x.get('sent_text') or '')}</div>"
                            + (f"<div class=\"cmt\">💬 {esc(cm)}</div>" if cm else "")
                            + "</li>")
                    parts.append("</ul>")
            parts.append("</details>")
        parts.append("</section>")
    parts.append("<p class=\"tagline\">本页含评者 uid 与想法原文，默认不部署；要看新数据重跑 <code>python code/make_board.py</code>。</p>")
    parts.append("</div></body></html>")
    return "".join(parts)


def main() -> int:
    only = None
    out = OUT_DEFAULT
    args = sys.argv[1:]
    i = 0
    while i < len(args):
        if args[i] == "--tag" and i + 1 < len(args):
            only = args[i + 1]; i += 2
        elif args[i] == "--out" and i + 1 < len(args):
            out = Path(args[i + 1]); i += 2
        else:
            print(f"未知参数：{args[i]}"); return 2
    print("查询 eval_answers / eval_annotations …")
    answers = rows_of(
        "select tag, uid, item, pick, ord, ms, note, note_a, note_b from public.eval_answers "
        "order by created_at desc limit 1000")
    annos = rows_of(
        "select tag, uid, item, side, start_off, end_off, sent_text, comment, kind "
        "from public.eval_annotations order by created_at desc limit 1000")
    print(f"拿到 {len(answers)} 条判断、{len(annos)} 条点评")
    if only:
        answers = [a for a in answers if (a.get("tag") or "") == only]
        annos = [x for x in annos if (x.get("tag") or "") == only]
        print(f"过滤 tag={only} 后：{len(answers)} 条判断、{len(annos)} 条点评")
    page = build(answers, annos, only)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(page, encoding="utf-8")
    print(f"已生成 {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
