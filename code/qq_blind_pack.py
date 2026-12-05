"""阶段 B 盲评包：生成（build）与判分（score）。

用法：
  python -X utf8 code/qq_blind_pack.py build            # 造盲评表（24 条，标签隐藏）
  python -X utf8 code/qq_blind_pack.py score <答案文件>  # 判分（答案格式：`1 人 3` 或 `1 机 2`）

答案文件可以是任意文本：解析每一行里的「编号 + 人/机 + 信心(1-3)」。
未填的项目自动跳过。
"""
from __future__ import annotations

import json
import random
import re
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
from qq_feat_cache import feats_tag  # noqa: E402

WORKS = ROOT / "作品"
POOL = ROOT / "results" / "pool_n19"
PACK = ROOT / "results" / "qq_blind_pack.json"
FORM = ROOT / "plans" / "311-阶段B盲评表-2026-12-06.md"
SCORE = ROOT / "results" / "qq_blind_score.json"
AX = ["O3c", "O3", "S1", "C2", "C", "Bc", "ci"]
# 作者 → 可能的目录名（按序取第一个存在的）
AUTHOR_DIRS = {
    "何夕": ["何夕科幻小说合集（TXT）", "何夕"],
    "王晋康": ["王晋康", "_H带外部/王晋康"],
    "韩松": ["韩松"],
}
MACHINE_BATCHES = ["lean6_b2_200", "r8k_long2_b3_200", "s1_lean6_200"]
N_PER_AUTHOR = 4
N_PER_BATCH = 4
LEN = 200
SEED = 311


def window(text: str, n: int = LEN, skip: int = 120) -> str:
    """取一段**从整句开始**的窗口，避免把词从中间劈开。"""
    t = re.sub(r"\s+", "", text)
    if len(t) < skip + n:
        return t[-n:]
    start = t.find("。", skip)
    start = 0 if start < 0 else start + 1
    seg = t[start:start + n]
    cut = seg.rfind("。")
    return seg[: cut + 1] if cut > n * 0.6 else seg


def build() -> int:
    rng = random.Random(SEED)
    items = []
    pool = {}                     # 作者 -> [Path]
    for a, dirs in AUTHOR_DIRS.items():
        fs = []
        for dn in dirs:
            d = WORKS / dn
            if d.is_dir():
                fs.extend(sorted(d.glob("*.txt")))
        if fs:
            pool[a] = fs
            print("作者 %s：%d 个作品文件" % (a, len(fs)))
        else:
            print("⚠ 无 %s 作品" % a)
    # 先每作者最多 N_PER_AUTHOR，不足 12 条从剩余文件补
    picked = []
    for a, fs in pool.items():
        picked.extend((a, f) for f in (fs if len(fs) <= N_PER_AUTHOR else rng.sample(fs, N_PER_AUTHOR)))
    used = {f for _, f in picked}
    rest = [(a, f) for a, fs in pool.items() for f in fs if f not in used]
    rng.shuffle(rest)
    while len(picked) < 12 and rest:
        picked.append(rest.pop())
    for a, f in picked:
        items.append({"cls": "human", "src": "%s/%s" % (a, f.stem),
                      "text": window(f.read_text(encoding="utf-8", errors="replace"))})
    for tag in MACHINE_BATCHES:
        files = sorted((POOL / tag).glob("*.md"))
        if not files:
            print("⚠ 无批次 %s" % tag)
            continue
        pick = rng.sample(files, min(N_PER_BATCH, len(files)))
        for f in pick:
            items.append({"cls": "machine", "src": "%s/%s" % (tag, f.name),
                          "text": window(f.read_text(encoding="utf-8-sig"))})
    rng.shuffle(items)
    for i, it in enumerate(items, 1):
        it["id"] = i
    PACK.write_text(json.dumps({"items": items, "len": LEN, "seed": SEED},
                               ensure_ascii=False, indent=1), encoding="utf-8")
    lines = ["# 阶段 B 盲评表（24 条）", "",
             "> 生成：`code/qq_blind_pack.py build`。标签在 `results/qq_blind_pack.json`，请先别看。",
             "> 每题读完，填「人」或「机」，再给信心 1–3（1=猜的，3=很确定），**依据**可留空。",
             "> 填完存成任意文本文件（每条一行），再跑 `python -X utf8 code/qq_blind_pack.py score <文件>`。", ""]
    for it in items:
        lines.append("### %d" % it["id"])
        lines.append("")
        lines.append(it["text"])
        lines.append("")
    lines += ["---", "", "## 答题区（把「人」或「机」填进方括号后的位置，格式：`编号 判断 信心`）", "", "```"]
    for it in items:
        lines.append("%d ?  " % it["id"])
    lines += ["```"]
    FORM.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("已写 %s（%d 条）与 %s" % (FORM.name, len(items), PACK.name))
    print("人 %d 条 / 机 %d 条" % (sum(1 for i in items if i["cls"] == "human"),
                                  sum(1 for i in items if i["cls"] == "machine")))
    return 0


def score(path: str) -> int:
    pack = json.loads(PACK.read_text(encoding="utf-8"))
    items = {it["id"]: it for it in pack["items"]}
    text = Path(path).read_text(encoding="utf-8", errors="replace")
    pat = re.compile(r"(\d{1,2})\s*[.、:]?\s*(人|机|人类|机器)\s*([123]?)")
    ans = {}
    for m in pat.finditer(text):
        i = int(m.group(1))
        if i in items:
            ans[i] = (0 if m.group(2) in ("人", "人类") else 1,
                      int(m.group(3)) if m.group(3) else 2)
    print("解析到 %d / %d 条答案" % (len(ans), len(items)))
    if not ans:
        return 1
    hit = []
    for i, (jud, conf) in ans.items():
        truth = 0 if items[i]["cls"] == "human" else 1
        hit.append({"id": i, "jud": jud, "conf": conf, "truth": truth,
                    "correct": jud == truth, "src": items[i]["src"]})
    n = len(hit)
    acc = sum(h["correct"] for h in hit) / n
    # 人类判对率 / 机器判对率
    h_hit = [h for h in hit if h["truth"] == 0]
    m_hit = [h for h in hit if h["truth"] == 1]
    print("\n总判对率 = %.3f（%d/%d）" % (acc, sum(h["correct"] for h in hit), n))
    if h_hit:
        print("  人类段被判对（说成人）= %.3f（%d/%d）" % (np.mean([h["correct"] for h in h_hit]),
                                                     sum(h["correct"] for h in h_hit), len(h_hit)))
    if m_hit:
        print("  机器段被判对（说成机）= %.3f（%d/%d）" % (np.mean([h["correct"] for h in m_hit]),
                                                     sum(h["correct"] for h in m_hit), len(m_hit)))
    conf_hit = [h["correct"] for h in hit if h["conf"] == 3]
    conf_miss = [h["correct"] for h in hit if h["conf"] == 1]
    if conf_hit:
        print("  信心=3 的判对率 = %.3f（n=%d）" % (np.mean(conf_hit), len(conf_hit)))
    if conf_miss:
        print("  信心=1 的判对率 = %.3f（n=%d）" % (np.mean(conf_miss), len(conf_miss)))
    # 二项检验（对照 0.5）
    from math import comb
    k = sum(h["correct"] for h in hit)
    p = sum(comb(n, j) for j in range(k, n + 1)) / 2 ** n
    print("  单侧二项检验（H0: 0.5）p = %.4f" % p)
    # 与 |d| 的关系（若机器段能取到特征）
    out = {"acc": float(acc), "n": n, "p_binom": float(p),
           "per_item": hit, "human_acc": float(np.mean([h["correct"] for h in h_hit])) if h_hit else None,
           "machine_acc": float(np.mean([h["correct"] for h in m_hit])) if m_hit else None}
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
        print("用法：qq_blind_pack.py score <答案文件>")
        return 2
    return score(argv[2])


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
