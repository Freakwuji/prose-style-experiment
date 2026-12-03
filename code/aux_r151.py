# -*- coding: utf-8 -*-
"""辅助侧 R151：把 R101 的缺陷「反向去除」，看判者偏好是否随之掉落。

设计（内容不变，只动缺陷）：
  s1 只含小句级顶针（A=0）→ 只去顶针（deD）
  s2 同时含顶针与助词省略   → 去顶针 + 补「着」（deAll）
每条清洗后先自查：Dc 必须归零、A 必须归零、汉字数变化 ≤10%。
判读：原 vs 清洗，A/B 双向 ×3 重复；另跑 2 次 A/A 同文对照确认默认 A 未变。
缓存独立：results/aux_r151.json。判者调用：12 + 2 = 14。
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
import program_r53 as P  # noqa: E402
from aux_defects import detect, overlap  # noqa: E402

P.STORE = ROOT / "results" / "aux_r151.json"
H = P.FRAMES["H"]
SRC = {"s1": ROOT / "results/samples_r97/s1n12.md", "s2": ROOT / "results/samples_r97/s2n12.md"}
OUT = ROOT / "results" / "samples_r151"

VERBS_A = "挂贴摆摊罩蒙垂悬搁钉铺拴系绑围架摞隔压"
QUANT = "张条块幅片根道层扇排个只把手面"


def de_dingzhen(t: str) -> str:
    """删掉相邻小句间的顶针重叠（长度可变的公共前后缀，≥2 字）。
    例：「装一块厚玻璃，玻璃外面又罩」→「装一块厚玻璃，外面又罩」；
        「再对一遍平衡度，平衡度超出」→「再对一遍平衡度，超出」。"""
    out = []
    for par in t.split("\n"):
        parts = re.split(r"([，、；])", par)
        i = 0
        while i < len(parts) - 2:          # parts[i]=小句 parts[i+1]=分隔符 parts[i+2]=下一个小句
            a, b = parts[i], parts[i + 2]
            k = overlap(a, b)
            if k and k < len(b):
                parts[i + 2] = b[k:]
            i += 2
        out.append("".join(parts))
    return "\n".join(out)


def add_zhe(t: str) -> str:
    """存续态动词 + 数量词 → 插入「着」。"""
    return re.sub(rf"([{VERBS_A}])(?=[一两三四几半]?[{QUANT}])", r"\1着", t)


def check(name: str, t: str, ref: dict) -> None:
    d = detect(t)
    dh = d["hanzi"] - ref["hanzi"]
    print(f"  {name:10s} 字{ref['hanzi']}→{d['hanzi']}（Δ{dh:+d}） "
          f"A {ref['n']['A']}→{d['n']['A']}  Dc {ref['n']['Dc']}→{d['n']['Dc']}"
          f"{'  ✅' if d['n']['Dc'] == 0 and abs(dh) <= ref['hanzi'] * .1 else '  ⚠'}")


def build() -> dict:
    OUT.mkdir(parents=True, exist_ok=True)
    made = {}
    for tag, p in SRC.items():
        raw = p.read_text(encoding="utf-8")
        ref = detect(raw)
        print(f"\n[{tag}] 原：A={ref['n']['A']} Dc={ref['n']['Dc']}")
        variants = {"deD": de_dingzhen(raw)}
        if ref["n"]["A"]:
            variants["deA"] = add_zhe(raw)
            variants["deAll"] = add_zhe(de_dingzhen(raw))
        for name, t in variants.items():
            check(name, t, ref)
            (OUT / f"{tag}_{name}.md").write_text(t, encoding="utf-8")
        made[tag] = {"raw": raw, "ref": ref, **variants}
        print(f"  样本片段 deD：" + de_dingzhen(raw)[:0] * 0 + "")
        for line in de_dingzhen(raw).splitlines():
            if "玻璃" in line or "铁锈" in line or "浮子" in line or "表" in line:
                print("   · ", line[:96])
                break
    return made


def main() -> None:
    cmd = sys.argv[1] if len(sys.argv) > 1 else "build"
    made = build()
    if cmd == "build":
        return

    doc = P.load()
    # A/A 同文对照（清洗后的 s1_deD 两侧同文）
    t_aa = made["s1"]["deD"]
    for rep in range(2):
        k = f"aa_rep{rep}"
        if P.get(doc, "R151AA", k) is None:
            P.put(doc, "R151AA", k, {"pick": P.letter(P.ask(f"{H}\n\n【A】\n{t_aa}\n\n【B】\n{t_aa}",
                                                          cap=512, effort="none"))})
    aa = [v["pick"] for v in doc["data"].get("R151AA", {}).values() if isinstance(v, dict)]
    print(f"\n=== R151AA 同文（清洗版）=== A={aa.count('A')} B={aa.count('B')} n={len(aa)}")

    pairs = []
    # s1 无 A 缺陷 ⇒ deD 只动顶针；s2 两者都有 ⇒ deA 只补「着」(长度 749→752，几乎等长)、deAll 两者都动
    plan = [("s1", "deD"), ("s2", "deA"), ("s2", "deAll")]
    for tag, key in plan:
        for rep in range(3):
            pairs.append((f"{tag}|{key}|r{rep}", made[tag]["raw"], made[tag][key]))
    P.run(doc, "R151C", pairs, {"H": H}, "deepseek-flash", "左臂=R101 原（含缺陷）")
    print("  注：左臂胜 = 判者仍偏爱**含缺陷**的原版；若 <50% 则缺陷是其偏好来源。")


if __name__ == "__main__":
    main()
