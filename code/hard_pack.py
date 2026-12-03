# -*- coding: utf-8 -*-
"""第三轮五轮（R11–R15）：从「仪器能看见什么」走到「交给评者的题包」。

R11 段级破绽谱：机器稿的破绽集中在哪类段落（对话/心理/动作/环境）
R12 方案C 有没有把破绽谱改好（c18 系列 vs wave3）
R13 造题包：M50 / M20 各 10 组混合稿（人写底稿 + 机器句、段首优先注入）
R14 题包自检：可检出性、长度、位置平衡、重复检查
R15 交付：格式与 build 步骤写成交接文档

产物（全部新建，不动既有波次）：
  results/hard_pack/m50_01.md … m20_10.md      混合稿正文
  results/eval_specs_hard/hard_v01.json (M50×10) / hard_v02.json (M20×10)
  results/eval_keys_hard/hard_v01.json / hard_v02.json
  results/pool_index_hard.json                 （variant/scene/device/file/n_cjk）
  results/hard_pack_report.json                （R11–R14 读数）

用法：
  python -X utf8 code/hard_pack.py --round r11 [--json]
  python -X utf8 code/hard_pack.py --build --json      # R13+R14，落盘题包
"""
from __future__ import annotations

import argparse
import io
import json
import random
import re
import statistics as st
import sys
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import cue_detect as C                    # noqa: E402
from cohesion import hz, rates as coh, split_sents   # noqa: E402

SEED = 20261203
DIALOG = re.compile(r"[「“]")
ACT = re.compile(r"[推拉转走坐拿放拧掀伸抬握搁碰敲踩蹲靠倾掏摸揩甩攥掰拽按捏塞]")
ENV = re.compile(r"[光风夜雨雪墙窗灯声音响味温度影子烟雾尘土天花板机柜街巷]")
PSY = re.compile(r"[想觉知记怕希望意识明白猜犹豫后悔]")
OUTDIR = ROOT / "results" / "hard_pack"


def para_type(p: str) -> str:
    """启发式段落分类（对话 > 心理 > 动作 > 环境 > 其他）。"""
    if DIALOG.search(p):
        return "对话段"
    if PSY.search(p):
        return "心理段"
    if len(ACT.findall(p)) >= 2:
        return "动作段"
    if len(ENV.findall(p)) >= 2:
        return "环境段"
    return "其他"


def pair_type(a: str, b: str) -> str:
    """相邻句对分类：任一句带引号=对话对；再看心理/动作/环境词。"""
    if DIALOG.search(a) or DIALOG.search(b):
        return "对话对"
    if PSY.search(a) or PSY.search(b):
        return "心理对"
    if len(ACT.findall(a + b)) >= 2:
        return "动作对"
    if len(ENV.findall(a + b)) >= 2:
        return "环境对"
    return "其他"


def pair_breaks(text: str) -> list[tuple[str, bool]]:
    """返回每个相邻句对的 (类型, 是否断裂)。只统计两侧都 ≥10 汉字的长句对（与 O3long 同口径）。"""
    from cohesion import bigrams, content
    ss = split_sents(text)
    out = []
    for i in range(1, len(ss)):
        a, b = ss[i - 1], ss[i]
        if len(hz(a)) < 10 or len(hz(b)) < 10 or not content(a) or not content(b):
            continue
        out.append((pair_type(a, b), not (bigrams(b) & bigrams(a))))
    return out


def break_rate(pairs: list[bool]) -> float:
    return 100.0 * sum(1 for x in pairs if x) / len(pairs) if pairs else 0.0


def o3long(text: str) -> float:
    return float(coh(text).get("O3long", 0.0))


# ---------- 语料 ----------
def specs() -> list[dict]:
    """题包里的配对，带场景与双方文本。"""
    idx = json.loads((ROOT / "results" / "pool_index_v3.json").read_text(encoding="utf-8"))["index"]
    out = []
    for f in sorted(ROOT.glob("results/eval_specs_v3/pool3_v*.json")):
        for pr in json.loads(f.read_text(encoding="utf-8-sig")).get("pairs", []):
            if str(pr.get("id", "")).startswith("h"):
                continue
            a, b = pr.get("a") or {}, pr.get("b") or {}
            ha, hb = a.get("arm") == "人类", b.get("arm") == "人类"
            if ha == hb:
                continue
            meta = idx.get(pr["id"], {})
            out.append({"id": pr["id"], "scene": meta.get("scene", "?"), "device": meta.get("device", "?"),
                        "human": (b if hb else a).get("text", ""), "machine": (a if hb else b).get("text", "")})
    return out


def c18() -> dict[str, list[str]]:
    return {d.name: [p.read_text(encoding="utf-8", errors="replace")
                     for p in sorted((ROOT / "results" / d.name).glob("*.md"))]
            for d in [ROOT / "results" / "pool_c18", ROOT / "results" / "pool_c18b",
                      ROOT / "results" / "pool_c18c"]}


# ---------- R11 段级破绽谱 ----------
def r11(sp: list[dict]) -> dict:
    print("== R11 段级破绽谱（句对口径：只算两侧都至少 10 汉字的相邻对）")
    rows = defaultdict(lambda: [0, 0])
    for s in sp:
        for src, t in (("机器", s["machine"]), ("人写", s["human"])):
            for ty, brk in pair_breaks(t):
                rows[(src, ty)][0] += 1
                rows[(src, ty)][1] += 1 if brk else 0
    types = ["对话对", "心理对", "动作对", "环境对", "其他"]
    print("   %-6s %-7s %7s %8s    %-6s %7s %8s" % ("来源", "对型", "n对", "断裂率", "来源", "n对", "断裂率"))
    res = {}
    for ty in types:
        mn, mb = rows.get(("机器", ty), [0, 0])
        hn, hb = rows.get(("人写", ty), [0, 0])
        mr = 100.0 * mb / mn if mn else 0.0
        hr = 100.0 * hb / hn if hn else 0.0
        print("   %-6s %-7s %7d %7.1f%%    %-6s %7d %7.1f%%" % ("机器", ty, mn, mr, "人写", hn, hr))
        res[ty] = {"machine_n": mn, "machine_break": round(mr, 1),
                   "human_n": hn, "human_break": round(hr, 1)}
    cand = [(ty, v["machine_break"] - v["human_break"]) for ty, v in res.items() if v["machine_n"] >= 30]
    gap = max(cand, key=lambda x: x[1])
    print("   -> 人机断裂率差最大的对型：%s（%.0f 个百分点）" % gap)
    return res


# ---------- R12 方案C 的段级收益 ----------
def r12(sp: list[dict]) -> dict:
    print("\n== R12 方案C 有没有把破绽谱改好（句对断裂率）")
    groups = {"wave3": [s["machine"] for s in sp]}
    groups.update(c18())
    res = {}
    for name, texts in groups.items():
        agg = defaultdict(lambda: [0, 0])
        for t in texts:
            for ty, brk in pair_breaks(t):
                agg[ty][0] += 1
                agg[ty][1] += 1 if brk else 0
        tot_n = sum(v[0] for v in agg.values())
        tot_b = sum(v[1] for v in agg.values())
        row = {ty: round(100.0 * v[1] / v[0], 1) if v[0] else None for ty, v in agg.items()}
        row["_all"] = round(100.0 * tot_b / tot_n, 1) if tot_n else None
        row["_npairs"] = tot_n
        res[name] = row
        print("   %-8s 全部  n=%d  断裂率 %.1f%%" % (name, tot_n, row["_all"] or 0))
        for ty in ("对话对", "心理对", "动作对", "环境对", "其他"):
            if row.get(ty) is not None:
                print("            %-7s %.1f%%" % (ty, row[ty]))
    print("   ! wave3 200 份 vs c18 各 12 份试点：只看方向")
    return res


# ---------- R13/R14 造题包 + 自检 ----------
def pick_bases(sp: list[dict], per_scene: int = 16) -> dict:
    """每场景取 per_scene 段人写底稿，**按场景对半分给 M50 / M20**。

    复盘（plans/113）两处修正：
    1) 旧版按 src_item 去重，但同一段人写原文会挂在多个 src_item 下 → 仍会重复；
       改为**按原文去重**（全局 used 集合）。
    2) 旧版让同一段原文同时出现在 M50 与 M20 的题里，同一评者两组都看到就被提前告知答案
       → 两档底稿**不相交**。
    """
    seen = defaultdict(int)
    for s in sp:
        seen[s["human"]] += 1
    by = defaultdict(list)
    for s in sp:
        by[s["scene"]].append(s)
    out = {"M50": [], "M20": []}
    global_used: set[str] = set()
    for sc in sorted(by):
        cand, local = [], set()
        for s in by[sc]:
            if s["id"] in local or s["human"] in global_used:
                continue
            local.add(s["id"])
            cand.append((seen[s["human"]], s))
        cand.sort(key=lambda x: x[0])
        picked = []
        for _, s in cand:
            if len(picked) >= per_scene:
                break
            if s["human"] in global_used:
                continue
            global_used.add(s["human"])
            picked.append(s)
        half = len(picked) // 2
        out["M50"].extend(picked[:half])
        out["M20"].extend(picked[half:])
    return out


def replace_sentences(text: str, p: float, donor: list[str], rng: random.Random) -> str:
    """等长替换：把 p 比例的人写句子换成机器句（长度相近），段落数与总长基本不变。

    为什么用替换而不是插入（plans/110 原本用插入）：插入会让混合稿长度 +35%，
    而长度本身是人可能依赖的线索（plans/101 §2），会造成混杂。替换把长度差压到 ~1.0。
    """
    paras = [x for x in text.split("\n") if x.strip()]
    n_all = len(split_sents(text))
    k = max(1, int(round(p * n_all)))
    per = [split_sents(x) for x in paras]
    idx = [(i, j) for i, ss in enumerate(per) for j in range(len(ss))]
    if not idx or not donor:
        return text
    rng.shuffle(idx)
    for i, j in idx[:k]:
        cur = per[i][j]
        want = len(hz(cur))
        cand = [d for d in donor if abs(len(hz(d)) - want) <= max(4, 0.5 * want)] or donor
        per[i][j] = rng.choice(cand)
    return "\n".join("".join(ss) for ss in per)


def build(per_scene: int = 16) -> dict:
    sp = specs()
    pool = pick_bases(sp, per_scene)
    donors = defaultdict(list)
    for s in sp:
        for x in split_sents(s["machine"]):
            if 8 <= len(hz(x)) <= 60 and "「" not in x:
                donors[s["scene"]].append(x)
    rng = random.Random(SEED)
    OUTDIR.mkdir(parents=True, exist_ok=True)
    for d in ("eval_specs_hard", "eval_keys_hard"):
        for old in (ROOT / "results" / d).glob("*.json"):
            old.unlink()

    doses = [("M50", 0.5, 2), ("M20", 0.2, 4)]      # 装置, 剂量, 变体数（每变体 10 组）
    PER_VARIANT = 10
    index, report = {}, {"build": {}, "mode": "replace(等长替换)",
                         "power_target": {"M50": "AUC≈.84 → 需 17 组", "M20": "AUC≈.73 → 需 38 组"}}
    vno = 0
    for dev, p, nvar in doses:
        bases = pool[dev]
        for vi in range(nvar):
            chunk = bases[vi * PER_VARIANT:(vi + 1) * PER_VARIANT]
            if not chunk:
                continue
            vno += 1
            pairs, keys = [], {}
            for i, b in enumerate(chunk):
                mixed = replace_sentences(b["human"], p, donors[b["scene"]], rng)
                pid = "%sp%02d%d" % ("h9" if dev == "M50" else "h2", vno, i + 1)
                side = "a" if i % 2 else "b"
                a = {"arm": dev, "text": mixed} if side == "a" else {"arm": "人类", "text": b["human"]}
                bb = {"arm": "人类", "text": b["human"]} if side == "a" else {"arm": dev, "text": mixed}
                pairs.append({"id": pid, "a": a, "b": bb})
                keys[pid] = {"a": a["arm"], "b": bb["arm"]}
                index[pid] = {"variant": vno, "scenario": b["scene"], "scene": b["scene"],
                              "device": dev, "dose": p, "file": None, "src_item": b["id"],
                              "n_cjk_a": len(hz(a["text"])), "n_cjk_b": len(hz(bb["text"]))}
            tag = "hard_v%02d" % vno
            spec = ROOT / "results" / "eval_specs_hard" / ("%s.json" % tag)
            spec.write_text(json.dumps({"tag": tag,
                                        "title": "难例集：%s 混合稿 vs 人写原文" % dev,
                                        "question": "哪一段更像人写的？",
                                        "pairs": pairs}, ensure_ascii=False, indent=1),
                            encoding="utf-8", newline="")
            kp = ROOT / "results" / "eval_keys_hard" / ("%s.json" % tag)
            kp.write_text(json.dumps(keys, ensure_ascii=False, indent=1), encoding="utf-8", newline="")
            report["build"][tag] = {"device": dev, "dose": p, "n_pairs": len(pairs),
                                    "spec": str(spec.relative_to(ROOT)),
                                    "keys": str(kp.relative_to(ROOT))}

    (ROOT / "results" / "pool_index_hard.json").write_text(
        json.dumps({"index": index}, ensure_ascii=False, indent=1), encoding="utf-8", newline="")
    print("\n== R13 题包已生成：results/eval_specs_hard/（等长替换，两档底稿不相交）")
    for tag, v in report["build"].items():
        print("   %s  %s p=%.1f  %d 组 → %s" % (tag, v["device"], v["dose"], v["n_pairs"], v["spec"]))

    print("\n== R14 题包自检")
    chk = {}
    for tag, v in report["build"].items():
        spec = json.loads((ROOT / v["spec"]).read_text(encoding="utf-8"))
        keys = json.loads((ROOT / v["keys"]).read_text(encoding="utf-8"))
        assert set(keys) == {x["id"] for x in spec["pairs"]}, "答案键与题目不一致"
        dev = v["device"]
        mix, hum = [], []
        for pr in spec["pairs"]:
            s = pr["a"] if pr["a"]["arm"] == dev else pr["b"]
            h = pr["b"] if pr["a"]["arm"] == dev else pr["a"]
            mix.append(s["text"])
            hum.append(h["text"])
        a_auc = auc([o3long(t) for t in mix], [o3long(t) for t in hum])
        ratio = st.median([len(hz(m)) / max(len(hz(h)), 1) for m, h in zip(mix, hum)])
        dup = len(mix) - len(set(mix))
        pos = sum(1 for pr in spec["pairs"] if pr["a"]["arm"] == dev)
        print("   %s(%s): O3long AUC %.2f｜长度比 %.3f｜重复 %d｜甲位 %d/%d"
              % (tag, dev, a_auc, ratio, dup, pos, len(spec["pairs"])))
        chk[tag] = {"device": dev, "o3long_auc": round(a_auc, 3), "cjk_ratio": round(ratio, 3),
                    "duplicates": dup, "a_side_count": pos, "n": len(spec["pairs"])}
    ok = all(c["duplicates"] == 0 and 0.85 <= c["cjk_ratio"] <= 1.15 and c["a_side_count"] * 2 == c["n"]
             for c in chk.values())
    print("   -> 自检 %s" % ("通过（无重复、长度比 0.85-1.15、甲位对半）" if ok else "未通过"))
    report["check"] = chk
    report["ok"] = ok
    report["n_by_device"] = {d: sum(c["n"] for c in chk.values() if c["device"] == d)
                             for d in ("M50", "M20")}
    (ROOT / "results" / "hard_pack_report.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=1), encoding="utf-8", newline="")
    print("   -> results/hard_pack_report.json（M50 %d 组 / M20 %d 组）"
          % (report["n_by_device"]["M50"], report["n_by_device"]["M20"]))
    return report


def insert_at_para_start(text: str, k: int, donor: list[str], rng: random.Random) -> str:
    """段首优先注入（R4 结论：段首最难被抓）。"""
    paras = [p for p in text.split("\n") if p.strip()]
    if not paras or k <= 0 or not donor:
        return text
    w = [max(1, len(hz(p))) for p in paras]
    tot = sum(w)
    counts = [max(0, round(k * x / tot)) for x in w]
    while sum(counts) < k:
        counts[rng.randrange(len(counts))] += 1
    out = []
    for p, c in zip(paras, counts):
        ss = split_sents(p)
        for _ in range(c):
            ss.insert(0, rng.choice(donor))
        out.append("".join(ss))
    return "\n".join(out)


def auc(pos: list[float], neg: list[float]) -> float:
    n1, n2 = len(pos), len(neg)
    if not n1 or not n2:
        return 0.5
    allv = sorted([(v, 1) for v in pos] + [(v, 0) for v in neg])
    ranks, i = [0.0] * len(allv), 0
    while i < len(allv):
        j = i
        while j + 1 < len(allv) and allv[j + 1][0] == allv[i][0]:
            j += 1
        for t in range(i, j + 1):
            ranks[t] = (i + j) / 2 + 1
        i = j + 1
    r1 = sum(r for r, (_, g) in zip(ranks, allv) if g == 1)
    return (r1 - n1 * (n1 + 1) / 2) / (n1 * n2)


# ---------- 复盘修正：未用过的原文窗口 ----------
CORPUS = ROOT / "作品" / "刘慈欣小说全合集-50篇短中长.txt"


def _shingles(t: str, k: int = 18) -> set[str]:
    t = re.sub(r"\s+", "", t)
    return {t[i:i + k] for i in range(0, max(len(t) - k + 1, 1), 4)}


def fresh_windows(n: int, lo: int = 600, hi: int = 820) -> list[str]:
    """从语料里取 n 段未进入主池的窗口（按段落对齐，长度 lo-hi 汉字）。"""
    if not CORPUS.exists():
        raise SystemExit("找不到语料：%s" % CORPUS)
    used = set()
    for x in specs():
        used |= _shingles(x["human"])
        used |= _shingles(x["machine"])
    raw = io.open(CORPUS, encoding="utf-8", errors="replace").read()
    paras = [re.sub(r"[ \t　]+", "", ln).strip() for ln in raw.split("\n")]
    paras = [x for x in paras if len(hz(x)) >= 30]
    out, buf, seen = [], [], set()
    for para in paras:
        cand = "\n".join(buf + [para])
        if len(hz(cand)) < lo:
            buf.append(para)
            continue
        if len(hz(cand)) <= hi:
            key = re.sub(r"\s+", "", cand)
            if key not in seen and not (_shingles(cand) & used):
                seen.add(key)
                out.append(cand)
            buf = []
            if len(out) >= n:
                break
        else:
            buf = [para]
    return out[:n]


def build_fresh(n_m50: int = 20, n_m20: int = 20, per_variant: int = 10) -> dict:
    """与 build() 同结构，但底稿与对照都取未用窗口（无泄露）。"""
    need = n_m50 + n_m20
    wins = fresh_windows(2 * need + 20)
    if len(wins) < 2 * need:
        raise SystemExit("未用窗口不够：%d < %d" % (len(wins), 2 * need))
    donors, seen_d = [], set()
    for x in specs():
        for t in split_sents(x["machine"]):
            if 8 <= len(hz(t)) <= 60 and "「" not in t and t not in seen_d:
                seen_d.add(t)
                donors.append(t)
    rng = random.Random(SEED)
    OUTDIR.mkdir(parents=True, exist_ok=True)
    for d in ("eval_specs_hard", "eval_keys_hard"):
        for old in (ROOT / "results" / d).glob("*.json"):
            old.unlink()

    plan = [("M50", 0.5, n_m50)] * 1 + [("M20", 0.2, n_m20)]
    index, report = {}, {"build": {}, "mode": "fresh-window + replace(等长替换)",
                         "corpus": str(CORPUS.relative_to(ROOT)),
                         "note": "底稿与对照均为未进入主池的原文窗口，泄露=0"}
    vno, pos_i = 0, 0
    for dev, dose, cnt in plan:
        nvar = cnt // per_variant
        for vi in range(nvar):
            pairs, keys = [], {}
            vno += 1
            for i in range(per_variant):
                base = wins[pos_i]
                partner = wins[need + pos_i]
                pos_i += 1
                mixed = replace_sentences(base, dose, donors, rng)
                pid = "%sp%02d%d" % ("h8" if dev == "M50" else "h3", vno, i + 1)
                side = "a" if i % 2 else "b"
                a = {"arm": dev, "text": mixed} if side == "a" else {"arm": "人类", "text": partner}
                bb = {"arm": "人类", "text": partner} if side == "a" else {"arm": dev, "text": mixed}
                pairs.append({"id": pid, "a": a, "b": bb})
                keys[pid] = {"a": a["arm"], "b": bb["arm"]}
                o3m, o3h = o3long(mixed), o3long(partner)
                index[pid] = {"variant": vno, "scenario": "刘慈欣合集(未用窗口)", "scene": "未用窗口",
                              "device": dev, "dose": dose, "file": None, "src_item": None,
                              "n_cjk_a": len(hz(a["text"])), "n_cjk_b": len(hz(bb["text"])),
                              "o3long_mixed": round(o3m, 1), "o3long_human": round(o3h, 1),
                              "o3long_delta": round(o3m - o3h, 1)}
            tag = "hard_v%02d" % vno
            spec = ROOT / "results" / "eval_specs_hard" / ("%s.json" % tag)
            spec.write_text(json.dumps({"tag": tag, "title": "难例集：%s 混合稿 vs 人写原文" % dev,
                                        "question": "哪一段更像人写的？", "pairs": pairs},
                                       ensure_ascii=False, indent=1), encoding="utf-8", newline="")
            kp = ROOT / "results" / "eval_keys_hard" / ("%s.json" % tag)
            kp.write_text(json.dumps(keys, ensure_ascii=False, indent=1), encoding="utf-8", newline="")
            report["build"][tag] = {"device": dev, "dose": dose, "n_pairs": len(pairs),
                                    "spec": str(spec.relative_to(ROOT)),
                                    "keys": str(kp.relative_to(ROOT))}
    (ROOT / "results" / "pool_index_hard.json").write_text(
        json.dumps({"index": index}, ensure_ascii=False, indent=1), encoding="utf-8", newline="")

    print("\n== 新题包（未用窗口）已生成：%d 组" % len(index))
    chk = {}
    for tag, v in report["build"].items():
        spec = json.loads((ROOT / v["spec"]).read_text(encoding="utf-8"))
        keys = json.loads((ROOT / v["keys"]).read_text(encoding="utf-8"))
        assert set(keys) == {x["id"] for x in spec["pairs"]}
        dev = v["device"]
        mix, hum = [], []
        for pr in spec["pairs"]:
            mix.append((pr["a"] if pr["a"]["arm"] == dev else pr["b"])["text"])
            hum.append((pr["b"] if pr["a"]["arm"] == dev else pr["a"])["text"])
        a_auc = auc([o3long(t) for t in mix], [o3long(t) for t in hum])
        ratio = st.median([len(hz(m)) / max(len(hz(h)), 1) for m, h in zip(mix, hum)])
        print("   %s(%s): O3long AUC %.2f｜长度比 %.3f｜重复 %d｜甲位 %d/%d"
              % (tag, dev, a_auc, ratio, len(mix) - len(set(mix)),
                 sum(1 for pr in spec["pairs"] if pr["a"]["arm"] == dev), len(spec["pairs"])))
        chk[tag] = {"device": dev, "o3long_auc": round(a_auc, 3), "cjk_ratio": round(ratio, 3),
                    "duplicates": len(mix) - len(set(mix)), "n": len(spec["pairs"]),
                    "a_side_count": sum(1 for pr in spec["pairs"] if pr["a"]["arm"] == dev)}
    pool_h = {x["human"] for x in specs()}
    all_h = []
    for tag, v in report["build"].items():
        spec = json.loads((ROOT / v["spec"]).read_text(encoding="utf-8"))
        all_h += [(pr["b"] if pr["a"]["arm"] == v["device"] else pr["a"])["text"] for pr in spec["pairs"]]
    leak = sum(1 for t in all_h if t in pool_h)
    print("   泄露检查：人侧与主池逐字相同 %d/%d；人侧去重 %d 段" % (leak, len(all_h), len(set(all_h))))
    report["check"] = chk
    report["leak"] = {"same_as_main_pool": leak, "n": len(all_h)}
    report["n_by_device"] = {d: sum(c["n"] for c in chk.values() if c["device"] == d) for d in ("M50", "M20")}
    report["ok"] = leak == 0 and all(c["duplicates"] == 0 for c in chk.values())
    (ROOT / "results" / "hard_pack_report.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=1), encoding="utf-8", newline="")
    return report


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--round", default="")
    ap.add_argument("--build", action="store_true")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--fresh", action="store_true", help="用未用过的原文窗口造题包（消泄露）")
    a = ap.parse_args()

    sp = specs()
    cur = {}
    p = ROOT / "results" / "hard_pack_report.json"
    if p.exists():
        cur = json.loads(p.read_text(encoding="utf-8"))
    if a.round == "r11":
        cur["r11"] = r11(sp)
    elif a.round == "r12":
        cur["r12"] = r12(sp)
    elif a.build and a.fresh:
        cur.update(build_fresh())
    elif a.build:
        cur.update(build())
    else:
        print("用 --round r11 / r12 或 --build")
        return 0
    if a.json and not a.build:
        p.write_text(json.dumps(cur, ensure_ascii=False, indent=1), encoding="utf-8", newline="")
        print("→ results/hard_pack_report.json")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
