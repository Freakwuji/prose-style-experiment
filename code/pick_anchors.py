# -*- coding: utf-8 -*-
"""从参照池抽锚例段落，按**功能类型**分配，供 few-shot 用。

为什么要按功能分型而不是按「写得好」挑：
  我们的缺失是特定的（明喻轴为 0），而刘慈欣的强项是特定的（长句/长段/高「的」、
  说明段、比喻）。随机抽锚例大概率抽到的都是普通叙述段，喂进去不改变任何轴。
  所以按轴定额：哪种功能稀缺就抽哪种。

只把元数据打到屏幕（篇号、字数、各轴读数），段落原文只写进本地文件，
不进聊天、不进报告。

输出：
  results/anchors/anchors.md   给生成用的锚例（本地）
  results/anchors/anchors.json 元数据（可进报告）
"""
import json
import re
import statistics as st
import sys
from pathlib import Path

ROOT = Path(r"D:\My World\Study\项目\文风")
sys.path.insert(0, str(ROOT / "code"))

import corpus_pools as cp                                   # noqa: E402
from split_liucixin import SRC, split_works                  # noqa: E402
from metrics import n_chars, paragraphs                      # noqa: E402
from narrative_dims import num_expr, SIMILE, _c              # noqa: E402

RES = ROOT / "results"
OUTDIR = RES / "anchors"
LO, HI = 400, 620          # 单段锚例的目标长度
PER_TYPE = 2               # 每型抽几段

QUOTE = re.compile(r"[“\"][^”\"]{0,300}[”\"]")


def classify(p):
    C = max(1, n_chars(p))
    sim = _c(p, SIMILE)
    nu = num_expr(p)
    q = len(QUOTE.findall(p))
    sim_d = sim / C * 1000
    nu_d = nu / C * 1000
    if sim >= 2 and sim_d >= 2.0:
        return "A_比喻"
    if q >= 2 and nu_d < 6:
        return "D_对话"
    if nu >= 4 and q == 0:
        return "B_说明"
    return None


def main() -> int:
    pools = json.loads((RES / "corpus_pools.json").read_text(encoding="utf-8"))["pools"]
    _, works, _ = split_works(SRC.read_text(encoding="utf-8-sig", errors="replace"))
    by = {w["num"]: w for w in works}

    cand = {t: [] for t in ("A_比喻", "B_说明", "C_场面", "D_对话")}
    for n in pools["reference"]["nums"]:
        body, _ = cp.clean(by[n]["body"], n)
        title = by[n]["title"]
        for p in paragraphs(body):
            L = n_chars(p)
            if not (LO <= L <= HI):
                continue
            t = classify(p)
            if t:
                cand[t].append({"num": n, "title": title, "len": L, "text": p})
            # 场面无引号、动作与尺度并重
            if t is None and QUOTE.search(p) is None and num_expr(p) >= 2:
                verbs = sum(p.count(v) for v in "走跑转抬抓推拉撞冲落飞打劈挥扑蹲踢爬退闪")
                if verbs >= 4:
                    cand["C_场面"].append({"num": n, "title": title, "len": L, "text": p})

    OUTDIR.mkdir(parents=True, exist_ok=True)
    chosen, meta = [], []
    used = {}                       # 全局按篇计数：同一篇最多出 1 段（不够才放宽到 2）
    for t in ("A_比喻", "B_说明", "C_场面", "D_对话"):
        pool = cand[t]
        picked = []
        for cap in (0, 1):          # 先只用未出过的篇；不够再放宽
            for c in pool:
                if len(picked) >= PER_TYPE:
                    break
                if c in picked or used.get(c["num"], 0) > cap:
                    continue
                picked.append(c)
                used[c["num"]] = used.get(c["num"], 0) + 1
        for c in picked:
            C = max(1, c["len"])
            chosen.append(f"<!-- {t} 第{c['num']}篇 -->\n{c['text']}")
            meta.append({"type": t, "work_num": c["num"], "len": c["len"],
                         "simile_per1k": round(_c(c["text"], SIMILE) / C * 1000, 2),
                         "num_expr_per1k": round(num_expr(c["text"]) / C * 1000, 2),
                         "de_per1k": round(c["text"].count("的") / C * 1000, 2)})
        print(f"{t}: 候选 {len(pool)}，抽取 {len(picked)} 篇 -> 篇号 {[c['num'] for c in picked]}")

    (OUTDIR / "anchors.md").write_text(
        "# 参考文风段落（本地素材，仅供生成时参考，勿外传）\n\n" + "\n\n---\n\n".join(chosen),
        encoding="utf-8")
    (OUTDIR / "anchors.json").write_text(
        json.dumps({"target_len": [LO, HI], "per_type": PER_TYPE, "anchors": meta},
                   ensure_ascii=False, indent=2), encoding="utf-8")

    tot = sum(m["len"] for m in meta)
    print(f"\n共 {len(meta)} 段 / {tot} 字")
    for m in meta:
        print(f"  {m['type']:<8} 第{m['work_num']:>2}篇 {m['len']:>4}字  "
              f"明喻{m['simile_per1k']:>6.2f} 数词{m['num_expr_per1k']:>6.2f} 的{m['de_per1k']:>6.2f}")
    print(f"\n-> {OUTDIR/'anchors.md'}（本地）  {OUTDIR/'anchors.json'}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
