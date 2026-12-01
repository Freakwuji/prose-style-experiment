# -*- coding: utf-8 -*-
"""第 20 条：少样本锚段 vs 指令路线。

为什么换方法：第 15–19 条五轮下来形状已经稳定——**每根轴都能单独打中，
但同时打中三根做不到**。典型的取舍面：

             每边界顶针率      的串比     句长比
  作者          0.0107        1.00       1.00
  第19条 VB     0.030         0.74       0.64   ← 顶针最好
  第19条 VC     0.101         1.20       0.86   ← 的串/句长最好
  第17条 QB     0.107(约)     0.94       1.23

加约束互相抵消，这个现象在第 15、17、18 条各出现一次（QC < QB，UC < UB，QC < QA）。
指令路线已经摸到它自己的天花板，所以本轮测试唯一没试过的手段：
**直接把作者的段落作为示范放进上下文**（少样本 / 锚段）。

三臂 × 两场景 × 2 份 = 12，n=4：
  XA 指令路线（第 19 条 VB 原样）—— 对照臂
  XB 指令 + 两段锚段
  XC 只有锚段，不给任何规则

锚段取自本地语料的留出池，只写入本地提示词文件，不进入任何报告或对话输出。
每段 600–900 字、叙述为主、避免数字密集，固定索引以保证可重复。

预注册判据：
  R1 三臂 每边界顶针率 ≤ 0.03（作者 0.0107；第 19 条 VB 0.030）
  R2 三臂 的串同带比 ≥ 0.85
  R3 三臂 句长同带比 0.85–1.15
  R4 三臂 不是X是Y ≤ 0.4
  R5 三臂 数字中位 1.11–4.43
  R6 报告组内 sd；sd > 臂间差则判不可分辨
  R7【本轮特有】同时达标计数：三臂各自在 R1–R3 里过了几条，取最多者。
     这是本轮的主判据——因为取舍面意味着单看任一轴都会误判。

分支：
  S1 若 XB 或 XC 的 R7 优于 XA → 锚段能突破指令的取舍面，第 21 条用它做最终配方。
  S2 若三者 R7 相同 → 锚段无效，第 21 条退回指令路线并在报告里写明天花板。
"""
import json
import random
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(r"D:\My World\Study\项目\文风")
sys.path.insert(0, str(ROOT / "code"))
OUT = ROOT / "results" / "prompts_reg14"
RES = ROOT / "results"

from metrics import n_chars, metrics, paragraphs          # noqa: E402
from narrative_dims import narr_dims                      # noqa: E402
import corpus_pools as cp                                 # noqa: E402
from split_liucixin import SRC, split_works                # noqa: E402

SCENES = {
    "b": "一个工程奇观，或一场灾难的物理过程。",
    "c": "一个人站在极大尺度上的独白，作为一部长篇小说的结尾。",
}

POS = ("分句和分句交界的地方，下一个分句用代词或连词起头——他、它、这、那、其，"
       "或者但、而、于是、所以、不过。")
BAN = "上一个分句末尾落在的那个名词，不要拿它当下一个分句的开头。"

COMMON = ("【定语】形容一个东西的时候，把两三层修饰嵌着挂到名词前面"
          "（像「他很多年前见过的那种旧式的名字」这种层层往里收的说法），"
          "不要拆成一串并列的短定语。\n\n"
          "【句式】不要写「不是……，是……」这种先否定再纠正的句式，一次都不要。")

NUM = "数字只在其中一处地方出现，那里给两三个确切的读数或尺寸，其余部分完全不给量值。"


def pick_anchors(n=2, lo=600, hi=900):
    """从留出池里固定地取锚段：叙述为主、数字不密、长度 600–900。"""
    pools = json.loads((RES / "corpus_pools.json").read_text(encoding="utf-8"))["pools"]
    _, works, _ = split_works(SRC.read_text(encoding="utf-8-sig", errors="replace"))
    by = {w["num"]: w for w in works}
    cands = []
    for num in pools["heldout"]["nums"]:
        body, _ = cp.clean(by[num]["body"], num)
        buf = ""
        for p in paragraphs(body):
            buf = (buf + "\n" + p) if buf else p
            if n_chars(buf) >= lo:
                if n_chars(buf) <= hi:
                    d = narr_dims(buf)
                    d.update(metrics(buf))
                    # 数字不密、对白不太多，避免把别的特征带进来
                    if d["num_unit_per1k"] <= 6 and d["dialogue_line_share"] <= 35:
                        cands.append((num, buf))
                buf = ""
    random.Random(20261215).shuffle(cands)
    seen = set()
    out = []
    for num, buf in cands:
        if num in seen:
            continue
        seen.add(num)
        out.append((num, buf))
        if len(out) == n:
            break
    return out


HEAD = ("写一段约 1200 字的中文科幻小说片段。\n\n场景：{scene}\n\n"
        "【本段对量化的安排】\n{num}\n\n"
        "{common}\n\n"
        "{body}"
        "以上说的是数字、定语和分句怎么放，照这个感觉写就行。\n\n"
        "只写这一段正文，不要标题，不要任何解释、说明或创作意图的文字。")

RULE_BLOCK = "【分句交界处怎么开头】\n{pos}\n{ban}\n\n"
ANCHOR_HEAD = "【下面两段是从同一作者的作品里摘的，只作为语感的参照，不要照抄内容】\n\n"


def main() -> int:
    OUT.mkdir(exist_ok=True)
    anchors = pick_anchors()
    print(f"锚段：{[(n, n_chars(b)) for n, b in anchors]}")
    anchor_text = ANCHOR_HEAD + "\n\n".join(b for _, b in anchors) + "\n\n"
    meta = {}
    for arm in ("XA", "XB", "XC"):
        for sc, scene in SCENES.items():
            for rep in (1, 2):
                stem = f"{arm.lower()}_{sc}{rep}"
                body = ""
                if arm in ("XA", "XB"):
                    body += RULE_BLOCK.format(pos=POS, ban=BAN)
                if arm in ("XB", "XC"):
                    body += anchor_text
                (OUT / f"{stem}.txt").write_text(
                    HEAD.format(scene=scene, num=NUM, common=COMMON, body=body),
                    encoding="utf-8")
                meta[stem] = {"arm": arm, "scene": sc, "rep": rep}
    (OUT / "_meta.json").write_text(json.dumps(meta, ensure_ascii=False, indent=2),
                                    encoding="utf-8")
    print(f"生成 {len(meta)} 条 -> {OUT}")
    print(f"  构成 {dict(Counter(m['arm'] for m in meta.values()))}（每臂 4 份）")
    print("  主判据 R7：各臂在 R1(顶针率≤0.03)/R2(的串比≥0.85)/R3(句长比0.85–1.15) 过几条")
    return 0


if __name__ == "__main__":
    sys.exit(main())
