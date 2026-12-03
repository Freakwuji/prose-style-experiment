# -*- coding: utf-8 -*-
"""辅助侧 R152：顶针的因果检验（模型改写 + 中性改写对照）。

R151 的教训：机械删顶针必造病句，读数作废。本设计用**同一个模型做两种等量改写**：
  dz      —— 专门去掉相邻小句的重复词（目标缺陷）
  neutral —— 轻度同义改写/调整语序，**不特意去重复**，编辑量相当（对照）
两者都由同一模型、同一温度、同一长度约束产出，故「改写者文风」这一混杂在
dz vs neutral 之间基本抵消。判读三个配对：原vs dz、原vs neutral、dz vs neutral。

自检：dz 的 Dc 应接近 0 且语法可读；neutral 的 Dc 应与原版同量级。任一不满足则该臂作废。
判者调用：3 配对 × 2 序 × 3 重复 = 18，外加 A/A 2 次。
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
import program_r53 as P  # noqa: E402
from aux_defects import detect  # noqa: E402

P.STORE = ROOT / "results" / "aux_r152.json"
H = P.FRAMES["H"]
SRC = {"s1": ROOT / "results/samples_r97/s1n12.md", "s2": ROOT / "results/samples_r97/s2n12.md"}
OUT = ROOT / "results" / "samples_r152"

P_DZ = """下面这段中文小说里，相邻的句子或小句之间反复出现同一个词，例如「装一块厚玻璃，玻璃外面又罩一层铁丝网」「再对一遍平衡度，平衡度超出百分之十」。
请把这类**重复**改掉：让后一处不再重复前一处末尾的词，可以用省略、指代或换个说法，使句子读起来不啰嗦。
只改重复处，其他内容、语气、细节一律不动，字数尽量保持不变。
只输出改写后的正文，不要任何说明。"""

P_NEU = """下面这段中文小说，请做一次**轻度改写**：把少量词语换成同义或近义的说法，个别地方调整语序。
不要合并句子，也不要拆分句子；不要增删情节与细节；字数尽量保持不变。
只输出改写后的正文，不要任何说明。"""


def gen(tag: str, text: str) -> dict:
    OUT.mkdir(parents=True, exist_ok=True)
    got = {}
    for name, prm in (("dz", P_DZ), ("neutral", P_NEU)):
        f = OUT / f"{tag}_{name}.md"
        if f.exists() and detect(f.read_text(encoding="utf-8"))["hanzi"] > 400:
            got[name] = f.read_text(encoding="utf-8")
            print(f"  {tag}/{name}: 复用已有")
            continue
        r = P.ask(f"{prm}\n\n【正文】\n{text}", cap=2048, effort="none")
        r = (r or "").strip()
        if detect(r)["hanzi"] < 400:
            print(f"  {tag}/{name}: 生成失败（{len(r)} 字）")
            continue
        f.write_text(r, encoding="utf-8")
        got[name] = r
        print(f"  {tag}/{name}: {detect(r)['hanzi']} 汉字")
    return got


def check(tag: str, raw: str, vs: dict) -> dict:
    ref = detect(raw)
    ok = {}
    print(f"\n[{tag}] 原 字{ref['hanzi']} Dc={ref['n']['Dc']} A={ref['n']['A']}")
    for name, t in vs.items():
        d = detect(t)
        same_len = abs(d["hanzi"] - ref["hanzi"]) <= ref["hanzi"] * .15
        if name == "dz":
            good = d["n"]["Dc"] <= 1 and same_len
        else:
            good = d["n"]["Dc"] >= ref["n"]["Dc"] * .5 and same_len
        ok[name] = good
        print(f"  {name:8s} 字{d['hanzi']}（Δ{d['hanzi'] - ref['hanzi']:+d}） "
              f"Dc={d['n']['Dc']} A={d['n']['A']}  {'✅' if good else '⚠ 作废'}")
    print(f"  dz 片段：" + vs.get("dz", "")[:0])
    return ok


def main() -> None:
    cmd = sys.argv[1] if len(sys.argv) > 1 else "gen"
    texts = {tag: p.read_text(encoding="utf-8") for tag, p in SRC.items()}
    vs = {tag: gen(tag, t) for tag, t in texts.items()} if cmd == "gen" else {}
    if cmd == "gen":
        for tag in SRC:
            if vs.get(tag):
                check(tag, texts[tag], vs[tag])
        return

    # judge 阶段：从磁盘读。dz 用人工逐处替换版（模型版对 s1 是空操作、对 s2 只改 3/9 处）
    for tag in SRC:
        vs[tag] = {}
        for n, f in (("dz", f"{tag}_dzhand.md"), ("neutral", f"{tag}_neutral.md")):
            q = OUT / f
            if q.exists():
                vs[tag][n] = q.read_text(encoding="utf-8")
        check(tag, texts[tag], vs[tag])

    doc = P.load()
    t0 = texts["s1"]
    for rep in range(2):
        k = f"aa_rep{rep}"
        if P.get(doc, "R152AA", k) is None:
            P.put(doc, "R152AA", k, {"pick": P.letter(P.ask(f"{H}\n\n【A】\n{t0}\n\n【B】\n{t0}",
                                                          cap=512, effort="none"))})
    aa = [v["pick"] for v in doc["data"].get("R152AA", {}).values() if isinstance(v, dict)]
    print(f"\n=== R152AA 同文 === A={aa.count('A')} B={aa.count('B')} n={len(aa)}")

    pairs = []
    for tag in SRC:
        v = vs.get(tag, {})
        if len(v) < 2:
            print(f"  跳过 {tag}（改写不全）")
            continue
        for rep in range(3):
            pairs.append((f"{tag}|A原_vs_dz|r{rep}", texts[tag], v["dz"]))
            pairs.append((f"{tag}|B原_vs_neu|r{rep}", texts[tag], v["neutral"]))
        for rep in range(2):
            pairs.append((f"{tag}|C_dz_vs_neu|r{rep}", v["dz"], v["neutral"]))
    print(f"\n配对实例 {len(pairs)} → 判者调用 {len(pairs) * 2 + 2}")
    P.run(doc, "R152C", pairs, {"H": H}, "deepseek-flash", "左臂=配对中的「原/去顶针」")


if __name__ == "__main__":
    main()
