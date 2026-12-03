# -*- coding: utf-8 -*-
"""衔接诊断量（S1 承接词 / O3 零重叠邻接 / O1 悬空指代）。

定位：这是**诊断轴**，不是判决轴。`gate_axes.ALL_AXES` / `results/gate.json` 一个字都不动
（理由同 `plans/90` §4：诊断轴进判决会把刘慈欣的句子也判掉，Bc 的前车之鉴）。
它住在 `defect_axes` 之外，就是为了让「量了但不判」这件事在代码结构上也成立。

三个量（每千句，独立于汉字数，也不受稿子裁到多长影响）：

  S1  句首承接词密度：句子以「于是/所以/但是/然后/接着/后来/随即…」开头的频率。
      **越大越像人**（人锚中位 40/千句，机器稿中位 0，200 份里 162 份一个都没有）。
      洗牌不变——承接词在句首，打乱句序它还在句首，所以它是**词汇层**的衔接量。
  O3  零重叠邻接：相邻两句之间一个两字实词都不共享的相邻对占比。**越大越差**。
      对句序敏感：人锚打乱后 636→762（Δ中位 +126，75% 变差，符号 p=0.0011，见 plans/104）。
  O1  悬空指代：句子以「他/她/它/这/那」开头而前两句无任何人/物指称。**越大越差**。
      人锚恒为 0，只在机器侧触发（48.8/千句）⇒ 只能当「机器侧特有」的登记项。
  dlg 对话占比（引号内汉字/总汉字），用于混杂检查，不是评价量。

用法：
    python -X utf8 code/cohesion.py                 # 人锚 vs 池机器稿 对照
    python -X utf8 code/cohesion.py --by-device     # 按装置（N13/N14/R101/R102/R103）分组
    python -X utf8 code/cohesion.py --json          # 写 results/cohesion_profile.json
    python -X utf8 code/cohesion.py --text 路径.md   # 看单份稿
"""
from __future__ import annotations

import argparse
import json
import re
import statistics as st
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

from defect_axes import hz      # noqa: E402

SENT_END = "。！？…"

ANAPHOR = ("他们", "她们", "它们", "他", "她", "它", "这", "那", "此")
PERSON = set("他她它我你您咱")
PERSON_W = ("男人", "女人", "孩子", "老人", "师傅", "姑娘", "小伙子", "医生", "护士", "工程师",
            "妻子", "丈夫", "母亲", "父亲", "儿子", "女儿", "青年", "中年", "对方", "来人",
            "客人", "人们", "人家", "大伙", "队长", "所长", "主任", "同事", "朋友")
CONNECT = ("于是", "所以", "因此", "但是", "可是", "然而", "然后", "接着", "后来", "随即",
           "紧接着", "与此同时", "不过", "而且", "并且", "结果", "果然", "总之")
FUNC = set("的了着过是在和与把被给对从向就也都很更太挺还又才只不没个一这那有到于而且但所以因为如果虽然"
           "他她它我你您咱其之此上下里中后前时外")
QUOTE = re.compile(r"[“「]([^”」]{1,200})[”」]")


def split_sents(text: str) -> list[str]:
    """按句末标点切句（与 make_controls.shuffle_sentences 同口径）。"""
    out, buf = [], ""
    for ch in text:
        buf += ch
        if ch in SENT_END and len(buf) > 1:
            out.append(buf)
            buf = ""
    if buf.strip():
        out.append(buf)
    return [s for s in out if hz(s)]


def content(s: str) -> str:
    return "".join(c for c in hz(s) if c not in FUNC)


def bigrams(s: str) -> set[str]:
    c = content(s)
    return {c[i:i + 2] for i in range(len(c) - 1)} if len(c) >= 2 else set()


def starts_with(s: str, words) -> bool:
    return any(s.lstrip("“「‘ \n").startswith(w) for w in words)


def has_person_ref(s: str) -> bool:
    return any(ch in PERSON for ch in s) or any(w in s for w in PERSON_W)


def rates(text: str) -> dict:
    """三个诊断量的每千句率 + 句数/对话占比（不写盘）。"""
    ss = split_sents(text)
    n = len(ss)
    qh = sum(len(hz(q)) for q in QUOTE.findall(text))
    tot = max(len(hz(text)), 1)
    base = {"n_sents": n, "n_hz": len(hz(text)), "dlg": 100.0 * qh / tot}
    if n < 3:
        base.update({"S1": 0.0, "O3": 0.0, "O3long": 0.0, "O1": 0.0})
        return base
    k = 1000.0 / (n - 1)
    o1 = o3 = s1 = o3l = nl = 0
    for i in range(1, n):
        cur, prev1 = ss[i], ss[i - 1]
        prev2 = ss[max(0, i - 2):i]
        if starts_with(cur, ANAPHOR) and len(hz(cur)) >= 5 and not any(has_person_ref(x) for x in prev2):
            o1 += 1
        if content(cur) and content(prev1) and not (bigrams(cur) & bigrams(prev1)):
            o3 += 1
            if len(hz(cur)) >= 10 and len(hz(prev1)) >= 10:
                o3l += 1
        if len(hz(cur)) >= 10 and len(hz(prev1)) >= 10:
            nl += 1
        if starts_with(cur, CONNECT) and len(hz(cur)) >= 5:
            s1 += 1
    base.update({"S1": s1 * k, "O3": o3 * k,
                 "O3long": (o3l * 1000.0 / nl) if nl else 0.0, "O1": o1 * k})
    return base


def char_overlap(text: str) -> dict:
    """字面之外的衔接：相邻句的**实字**重合（不要求连续两字相同，同义替换也能部分捕到）。

    O3 只认「两字实词原样复现」，所以「机柜 → 那台柜子」这种换说法在 O3 里等于零重叠。
    本函数用「实字集合的交集/并集」（Jaccard）补这个盲区：中位值越高，说明相邻句越咬合。
    它是**诊断量**，不进闸门；与 O3 一起看，才能分清「没有衔接」与「换说法衔接」。
    """
    ss = split_sents(text)
    n = len(ss)
    if n < 3:
        return {"O3c": 0.0, "n_sents": n}
    vals = []
    for i in range(1, n):
        a, b = set(content(ss[i])), set(content(ss[i - 1]))
        if a and b:
            vals.append(len(a & b) / len(a | b))
    if not vals:
        return {"O3c": 0.0, "n_sents": n}
    return {"O3c": round(1000.0 * sum(vals) / len(vals), 1), "n_sents": n}


KEYS = ("S1", "O3", "O3long", "O1")


def composite(r: dict) -> float:
    """「越差越高」的合计：O1 + O3（S1 方向相反，不并进来）。"""
    return r["O1"] + r["O3"]


def group_table(groups: dict[str, list[dict]], keys=KEYS) -> dict:
    out = {}
    for name, rows in groups.items():
        if not rows:
            continue
        out[name] = {"n": len(rows)}
        for k in keys:
            out[name][k] = round(st.median([r[k] for r in rows]), 1)
        out[name]["dlg"] = round(st.median([r.get("dlg", 0) for r in rows]), 1)
    return out


def load_human() -> list[tuple[str, str]]:
    from build_pool_specs import human_anchors
    return [("人锚%02d" % (i + 1), t) for i, t in enumerate(human_anchors())]


def load_pool_machine() -> list[tuple[str, str]]:
    """池页（wave3）机器侧正文 + 装置标签。"""
    from make_controls import machine_side_specs
    return [(x["id"], x["text"]) for x in machine_side_specs()]


def load_h7_sides() -> list[tuple[str, str, str]]:
    """h7 四组里评者真正看到的 5 类文本：(arm, 变体, 正文)。同一段可能被多个变体复用。"""
    seen, out = set(), []
    for f in sorted((ROOT / "results" / "eval_specs_v3").glob("pool3_v*.json")):
        d = json.loads(f.read_text(encoding="utf-8-sig"))
        for p in d.get("pairs") or []:
            if not str(p.get("id", "")).startswith("h"):
                continue
            for side in ("a", "b"):
                s = p.get(side) or {}
                t, arm = s.get("text") or "", s.get("arm") or "?"
                if t and (arm, t) not in seen:
                    seen.add((arm, t))
                    out.append((arm, f.stem, t))
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--by-device", action="store_true")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--text", default=None)
    a = ap.parse_args()

    if a.text:
        t = Path(a.text).read_text(encoding="utf-8-sig")
        r = rates(t)
        print("%s：%d 汉字 / %d 句｜S1 %.1f｜O3 %.1f（O3long %.1f）｜O1 %.1f｜对话 %.1f%%"
              % (a.text, r["n_hz"], r["n_sents"], r["S1"], r["O3"], r["O3long"], r["O1"], r["dlg"]))
        return 0

    hum = [rates(t) for _, t in load_human()]
    pool = [rates(t) for _, t in load_pool_machine()]
    base = group_table({"人锚": hum, "池机器稿": pool})
    print("== 基线（中位，每千句）")
    print("  %-10s %4s %8s %8s %9s %7s %7s" % ("组", "n", "S1↑像人", "O3↓", "O3long↓", "O1↓", "对话%"))
    for name, v in base.items():
        print("  %-10s %4d %8.1f %8.1f %9.1f %7.1f %7.1f"
              % (name, v["n"], v["S1"], v["O3"], v["O3long"], v["O1"], v["dlg"]))
    print("  ↑S1 越大越像人（承接词）；O3/O3long/O1 越大越差。口径见文件头。")

    prof = {"baseline": base}
    if a.by_device:
        dev = {}
        for arm, _v, t in load_h7_sides():
            dev.setdefault(arm, []).append(rates(t))
        # 池页两代装置的正文也标一下（N13/N14 由 index 的 file 指到 pool_200）
        idx = json.loads((ROOT / "results" / "pool_index_v3.json").read_text(encoding="utf-8"))["index"]
        seen = set()
        for it in idx.values():
            d = it.get("device")
            if d in (None, "人类") or it.get("instrument") == "h7":
                continue
            fp = ROOT / it["file"]
            if not fp.exists() or fp in seen:
                continue
            seen.add(fp)
            dev.setdefault(d, []).append(rates(fp.read_text(encoding="utf-8-sig")))
        tab = group_table(dev)
        print("\n== 按装置（中位，每千句）")
        print("  %-8s %4s %8s %8s %9s %7s %7s" % ("装置", "n", "S1↑像人", "O3↓", "O3long↓", "O1↓", "对话%"))
        for name in sorted(tab, key=lambda x: -tab[x]["S1"]):
            v = tab[name]
            print("  %-8s %4d %8.1f %8.1f %9.1f %7.1f %7.1f"
                  % (name, v["n"], v["S1"], v["O3"], v["O3long"], v["O1"], v["dlg"]))
        print("  注：R101/R102/R103 取 h7 四组里评者实际看到的文本（约 780 汉字）；"
              "N13/N14 取池页正文。两批长度不同，但三个量都按千句归一，可横比。")
        prof["by_device"] = tab

    if a.json:
        out = ROOT / "results" / "cohesion_profile.json"
        out.write_text(json.dumps(prof, ensure_ascii=False, indent=1), encoding="utf-8")
        print("\n→ results/cohesion_profile.json")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
