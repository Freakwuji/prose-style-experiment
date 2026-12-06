"""阶段 B 盲评包 **v2：对比设计**（`plans/330`）。

与 v1 的区别：机器段分成**近人类组**（lean6，AUC≈0.82）与**远人类组**（空 fill，AUC≈0.92），
各 6 条 ⇒ 人评结果可以**检验 AUC 的预测方向**，而不只是给一个准确率。

用法：
  python -X utf8 code/qq_blind_pack2.py build
  python -X utf8 code/qq_blind_pack2.py score <答案文件>
"""
from __future__ import annotations

import json
import random
import re
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
WORKS = ROOT / "作品"
POOL = ROOT / "results" / "pool_n19"
PACK = ROOT / "results" / "qq_blind_pack2.json"
FORM = ROOT / "plans" / "330-阶段B盲评表v2-2026-12-06.md"
SCORE = ROOT / "results" / "qq_blind_score2.json"

AUTHOR_DIRS = {
    "何夕": ["何夕科幻小说合集（TXT）", "何夕"],
    "王晋康": ["王晋康", "_H带外部/王晋康"],
    "韩松": ["韩松"],
}
# 近人类组（AUC 0.79–0.82）与远人类组（AUC 0.90–0.93）
CLOSE = ["p72L_200", "p64L_200", "s1_lean6_200"]
FAR = ["p70_state_200", "p68_state_200", "s1_base_n140"]
N_HUMAN = 12
N_CLOSE = 6
N_FAR = 6
LEN = 200
SEED = 330


def window(text: str, n: int = LEN, skip: int = 120) -> str:
    t = re.sub(r"\s+", "", text)
    if len(t) < skip + n:
        cut = t.rfind("。")
        return t[: cut + 1] if cut > 100 else t
    start = t.find("。", skip)
    start = 0 if start < 0 else start + 1
    seg = t[start:start + n]
    cut = seg.rfind("。")
    return seg[: cut + 1] if cut > n * 0.6 else seg


def normalize(text: str, lo: int = 130, hi: int = 150) -> str:
    """统一长度：切到 `hi` 以内最后一个句号，且尽量 ≥`lo`。避免长度成为线索。"""
    t = text
    if len(t) > hi:
        seg = t[:hi]
        cut = seg.rfind("。")
        t = seg[: cut + 1] if cut >= lo else seg
    if len(t) < lo:
        cut = t.rfind("。")
        if cut >= 100:
            t = t[: cut + 1]
    return t


def pick_batch(tags: list[str], k: int, rng: random.Random, group: str) -> list[dict]:
    out = []
    per = max(1, k // len(tags))
    for tag in tags:
        fs = sorted((POOL / tag).glob("*.md"))
        if not fs:
            print("⚠ 缺批次 %s" % tag)
            continue
        for f in rng.sample(fs, min(per, len(fs))):
            out.append({"cls": "machine", "group": group,
                        "src": "%s/%s" % (tag, f.name),
                        "text": window(f.read_text(encoding="utf-8-sig"))})
    while len(out) < k:  # 不足则从第一个批次补
        fs = sorted((POOL / tags[0]).glob("*.md"))
        used = {o["src"] for o in out}
        left = [f for f in fs if "%s/%s" % (tags[0], f.name) not in used]
        if not left:
            break
        f = rng.choice(left)
        out.append({"cls": "machine", "group": group,
                    "src": "%s/%s" % (tags[0], f.name),
                    "text": window(f.read_text(encoding="utf-8-sig"))})
    return out[:k]


def read_smart(p: Path) -> str:
    """**编码自适应读取**：utf-8 → gb18030 → 最后才 replace。

    2026-12-06 修：原来这里对何夕原著用 `errors="replace"`，而何夕的 txt 是 GBK，
    导致 24 条里 6 条（人类组一半）是乱码（`plans/364`）。
    """
    raw = p.read_bytes()
    for enc in ("utf-8-sig", "gb18030"):
        try:
            return raw.decode(enc)
        except UnicodeDecodeError:
            continue
    return raw.decode("utf-8", errors="replace")


def build() -> int:
    rng = random.Random(SEED)
    items = []
    pool = {}
    for a, dirs in AUTHOR_DIRS.items():
        fs = []
        for dn in dirs:
            d = WORKS / dn
            if d.is_dir():
                fs.extend(sorted(d.glob("*.txt")))
        if fs:
            pool[a] = fs
    picked = []
    per_author = max(1, N_HUMAN // max(1, len(pool)))
    for a, fs in pool.items():
        picked.extend((a, f) for f in (fs if len(fs) <= per_author else rng.sample(fs, per_author)))
    used = {f for _, f in picked}
    rest = [(a, f) for a, fs in pool.items() for f in fs if f not in used]
    rng.shuffle(rest)
    while len(picked) < N_HUMAN and rest:
        picked.append(rest.pop())
    for a, f in picked[:N_HUMAN]:
        items.append({"cls": "human", "group": "human", "src": "%s/%s" % (a, f.stem),
                      "text": window(read_smart(f))})
    items += pick_batch(CLOSE, N_CLOSE, rng, "close")
    items += pick_batch(FAR, N_FAR, rng, "far")
    for it in items:
        it["text"] = normalize(it["text"])
    rng.shuffle(items)
    for i, it in enumerate(items, 1):
        it["id"] = i
    PACK.write_text(json.dumps({"items": items, "len": LEN, "seed": SEED,
                                "design": "12 human / 6 close(lean6) / 6 far(空fill)"},
                               ensure_ascii=False, indent=1), encoding="utf-8")
    lines = ["# 阶段 B 盲评表 **v2（对比设计）** — 24 条", "",
             "> 由 `code/qq_blind_pack2.py build` 生成；标签在 `results/qq_blind_pack2.json`。",
             "> **每段均取自原著或生成文本的 200 字、从整句开始的窗口。**",
             "> 请逐条判断：这一段更像**人写的**还是**机器生成的**？填「人」或「机」，再给信心 1–3。",
             "> 不必追求正确率，**如实凭感觉**才有信息量；拿不准就填信心 1。", "",
             "> 完成后把答案存成文本（每条一行，格式：`编号 人/机 信心`），例如：",
             "> ```",
             "> 1 人 2",
             "> 2 机 1",
             "> ```",
             "> 再运行 `python -X utf8 code/qq_blind_pack2.py score <你的文件>`。", "",
             "---", ""]
    for it in items:
        lines.append("### %d" % it["id"])
        lines.append("")
        lines.append(it["text"])
        lines.append("")
    lines += ["---", "", "## 答题区", "", "```"]
    for it in items:
        lines.append("%d ?  " % it["id"])
    lines += ["```", ""]
    FORM.write_text("\n".join(lines), encoding="utf-8")
    nh = sum(1 for i in items if i["group"] == "human")
    nc = sum(1 for i in items if i["group"] == "close")
    nf = sum(1 for i in items if i["group"] == "far")
    print("已写 %s（24 条）与 %s" % (FORM.name, PACK.name))
    print("人 %d / 近人类机器 %d / 远人类机器 %d" % (nh, nc, nf))
    return 0


def score(path: str) -> int:
    pack = json.loads(PACK.read_text(encoding="utf-8"))
    items = {it["id"]: it for it in pack["items"]}
    text = Path(path).read_text(encoding="utf-8", errors="replace")
    pat = re.compile(r"(\d{1,2})\s*[.、:：]?\s*(人|机|人类|机器)\s*([123]?)")
    ans = {}
    for m in pat.finditer(text):
        i = int(m.group(1))
        if i in items:
            ans[i] = (0 if m.group(2) in ("人", "人类") else 1,
                      int(m.group(3)) if m.group(3) else 2)
    print("解析到 %d / %d 条答案" % (len(ans), len(items)))
    if not ans:
        return 1
    rows = []
    for i, (jud, conf) in ans.items():
        it = items[i]
        truth = 0 if it["cls"] == "human" else 1
        rows.append({"id": i, "jud": jud, "conf": conf, "truth": truth,
                     "group": it["group"], "correct": jud == truth, "src": it["src"],
                     "said_machine": jud == 1})
    n = len(rows)
    acc = sum(r["correct"] for r in rows) / n
    print("\n总判对率 = %.3f（%d/%d）" % (acc, sum(r["correct"] for r in rows), n))
    rate = {}
    for g in ("human", "close", "far"):
        sub = [r for r in rows if r["group"] == g]
        if not sub:
            continue
        rate[g] = {"n": len(sub), "said_machine": float(np.mean([r["said_machine"] for r in sub])),
                   "acc": float(np.mean([r["correct"] for r in sub]))}
        print("  %-6s n=%2d  被判为机器 = %.2f  判对率 = %.2f"
              % (g, len(sub), rate[g]["said_machine"], rate[g]["acc"]))
    verdict = "无法判定（组样本不足）"
    diff = None
    if "far" in rate and "close" in rate:
        diff = rate["far"]["said_machine"] - rate["close"]["said_machine"]
        print("\n【核心对比】远人类组被判机器 %.2f − 近人类组被判机器 %.2f = **%+.2f**"
              % (rate["far"]["said_machine"], rate["close"]["said_machine"], diff))
        if diff >= 0.33:
            verdict = "W1 成立：人评支持 AUC 的排序（远人类更容易被识破）"
        elif diff > 0:
            verdict = "W2 方向对但弱：人评与 AUC 排序一致但差别不明显"
        else:
            verdict = "W3 ❌ 人评与 AUC 脱钩：AUC 高的一组并未更容易被识破"
        print("判据（plans/330 §三）：%s" % verdict)
    if "human" in rate and rate["human"]["said_machine"] > 0.5:
        print("⚠ 人类段被判为机器的比例 %.2f > 0.5 ⇒ 任务过难或取样有问题，结论要谨慎"
              % rate["human"]["said_machine"])
    out = {"acc": float(acc), "n": n, "groups": rate, "diff_far_close": diff,
           "verdict": verdict, "per_item": rows}
    SCORE.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print("已写 %s" % SCORE.name)
    return 0


def main(argv: list[str]) -> int:
    if len(argv) < 2 or argv[1] not in ("build", "score"):
        print(__doc__)
        return 2
    if argv[1] == "build":
        return build()
    if len(argv) < 3:
        print("用法：qq_blind_pack2.py score <答案文件>")
        return 2
    return score(argv[2])


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
