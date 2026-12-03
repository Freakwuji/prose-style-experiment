# -*- coding: utf-8 -*-
"""N19：先写事件链骨架，再按骨架填句（两阶段生成）。

## 为什么要换范式

`plans/107/108/109` 的五轮尝试说明：**在提示词里加约束，只能让模型在「不衔接 ↔ 复读式衔接」
之间滑动**，咬合密度（O3c）始终停在 22–34，而人锚是 52.6。原因是单阶段生成时，模型是
一个句子一个句子往前蹚，手里没有「这条链上有哪些东西、下一句该回到哪个东西」的账本。

所以 N19 拆两步：
  A 骨架：先把情节拆成 6–8 个 beat，每个 beat 记「谁做什么 + 引入了/复用了哪件实物」；
  B 填句：把骨架和场景一起给模型，让它按 beat 一格格填，每格 2–3 句。

骨架是显式的账本 —— 复现（换说法）在结构上被强制，而不是靠一句「请复现」的口头要求。

## 五轮的可调旋钮（不写死，命令行选）

骨架规格 `--skel`
  plain    只列 beat（谁做什么）
  chain    每个 beat 必须写「复用了上一个 beat 的哪件实物」（默认）
  state    在 chain 之上再写「这一 beat 后，那件东西变成什么样」

填句规格 `--fill`
  base     形式约束 + 换说法复现 + 承接词每五六句一句
  tight    额外要求：每 beat 的第一句必须接住上一 beat 的最后一句
  nohead   额外要求：复现的那个词不许落在下句开头三字
  quota45  承接词配额改「每四五句一句」（默认每五六句）

用法：
    python -X utf8 code/gen_pool_n19.py --tag r1 --skel chain --fill base --n 6 --scenes 1,2
    python -X utf8 code/gen_pool_n19.py --score            # 所有轮次一张表
"""
from __future__ import annotations

import argparse
import json
import sys
import time
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import program_r53 as P           # noqa: E402  复用路线与凭据（只读）
from gen_r102 import MODEL, TEMP  # noqa: E402

PROMPTS = ROOT / "results" / "prompts_pool"
BASE = ROOT / "results" / "pool_n19"
CJK = lambda t: sum(1 for ch in t if "\u4e00" <= ch <= "\u9fff")  # noqa: E731


def _call(prompt: str, seed: int, min_len: int = 60, retries: int = 4) -> tuple[str, float]:
    """本文件专用：比 gen_r102.call 放宽「过短判失败」（骨架只有几百字）。"""
    body = {"model": MODEL, "temperature": TEMP, "max_tokens": 3500,
            "reasoning_effort": "none",
            "messages": [{"role": "user", "content": prompt}]}
    data = json.dumps(body, ensure_ascii=False).encode("utf-8")
    last = ""
    for k in range(retries):
        t0 = time.time()
        try:
            req = urllib.request.Request(
                P.API, data=data,
                headers={"Authorization": "Bearer " + P.KEY,
                         "Content-Type": "application/json; charset=utf-8"})
            with urllib.request.urlopen(req, timeout=600) as r:
                d = json.loads(r.read().decode("utf-8"))
            txt = (d["choices"][0]["message"]["content"] or "").strip()
            if len(txt) < min_len:
                raise RuntimeError("过短（%d 字）" % len(txt))
            return txt, time.time() - t0
        except Exception as e:                    # noqa: BLE001
            last = "%s: %s" % (type(e).__name__, e)
            time.sleep(1.5 * (k + 1))
    raise SystemExit("!! 调用失败：%s" % last)


def brief(scene: int) -> str:
    t = (PROMPTS / ("s%dn13.txt" % scene)).read_text(encoding="utf-8")
    paras = [p.strip() for p in t.split("\n") if p.strip()]
    head = [paras[0]]
    for p in paras[1:]:
        if p.startswith("场景"):
            head.append(p)
            break
    return "\n\n".join(head)


SKEL = {
    "plain": """把下面这段小说要写的情节，拆成 7 个 beat（事件拍）。每个 beat 一行，只写「谁做什么、结果怎样」，
不要写成正文，不要描写，不要对话。
输出格式：一行一个 beat，行首编号 1. 2. 3. …

场景：%s""",
    "chain": """把下面这段小说要写的情节，拆成 7 个 beat（事件拍），每个 beat 一行。
每一行必须同时写清两件事：
  (a) 谁做了什么、结果怎样；
  (b) 这个 beat 复用了**上一个 beat** 里的哪一件实物（写出那件实物的名字）。
第 1 个 beat 写它第一次出现的那件实物。只写这七行，不要写正文、不要描写、不要对话。
输出格式：1. 谁做什么 → 复用：某某东西

场景：%s""",
    "state": """把下面这段小说要写的情节，拆成 7 个 beat（事件拍），每个 beat 一行。
每一行写清三件事：
  (a) 谁做了什么、结果怎样；
  (b) 这个 beat 复用了上一个 beat 的哪一件实物（写名字）；
  (c) 这个 beat 之后，那件实物变成了什么样（状态/位置/归属的变化）。
第 1 个 beat 写它第一次出现的那件实物。只写这七行，不要写正文。
输出格式：1. 谁做什么 → 复用：某物 → 之后：某物变成……

场景：%s""",
    "conn": """把下面这段小说要写的情节，拆成 7 个 beat（事件拍），每个 beat 一行。
每一行写清三件事：
  (a) 谁做了什么、结果怎样；
  (b) 这个 beat 复用了上一个 beat 的哪一件实物（写名字）；
  (c) 这个 beat 之后，那件实物变成了什么样。
另外，第 2 到第 7 个 beat 的每一行末尾，都要写出**这一拍的第一句用哪个词开头**，
从这些词里选：于是、所以、但是、然后、后来、因此、不过（每个 beat 选的词不要连续两拍相同）。
第 1 个 beat 不写开头词。只写这七行，不要写正文。
输出格式：1. 谁做什么 → 复用：某物 → 之后：某物变成…… ｜ 开头：于是

场景：%s""",
    "conn2": """把下面这段小说要写的情节，拆成 7 个 beat（事件拍），每个 beat 一行。
每一行写清三件事：
  (a) 谁做了什么、结果怎样；
  (b) 这个 beat 复用了上一个 beat 的哪一件实物（写名字）；
  (c) 这个 beat 之后，那件实物变成了什么样。
**只有第 3 个和第 5 个 beat**，在行末再写一个开头词，从这些词里选：于是、所以、但是、然后、后来、因此、不过。
其余五个 beat 不写开头词（正文里就从人、物、动作起笔）。只写这七行，不要写正文。
输出格式：1. 谁做什么 → 复用：某物 → 之后：某物变成……（第 3、5 行末加「｜ 开头：于是」）

场景：%s""",
    "conn1": """把下面这段小说要写的情节，拆成 7 个 beat（事件拍），每个 beat 一行。
每一行写清三件事：
  (a) 谁做了什么、结果怎样；
  (b) 这个 beat 复用了上一个 beat 的哪一件实物（写名字）；
  (c) 这个 beat 之后，那件实物变成了什么样。
**只有第 4 个 beat**，在行末再写一个开头词，从这些词里选：于是、所以、但是、然后、后来、因此、不过。
其余六个 beat 不写开头词（正文里就从人、物、动作起笔）。只写这七行，不要写正文。
输出格式：1. 谁做什么 → 复用：某物 → 之后：某物变成……（第 4 行末加「｜ 开头：于是」）

场景：%s""",
    "conn1s": """把下面这段小说要写的情节，拆成 7 个 beat（事件拍），每个 beat 一行。
每一行必须写成 **「谁 + 做了什么 + 结果怎样」**——「谁」只能是人名或人称代词（林砚／周德海／他／她），
不许省略，也不许用物件当主语。行里再写清两件事：
  (b) 这个 beat 复用了上一个 beat 的哪一件实物（写名字）；
  (c) 这个 beat 之后，那件实物变成了什么样。
**只有第 4 个 beat**，在行末再写一个开头词，从这些词里选：于是、所以、但是、然后、后来、因此、不过。
只写这七行，不要写正文。
输出格式：1. 他做什么，结果怎样 → 复用：某物 → 之后：某物变成……（第 4 行末加「｜ 开头：于是」）

场景：%s""",
    # R46：r45 证明「补比喻」当第 9 条填句规则会亏 O3c −9.6。改把比喻写进骨架第 6 拍。
    "conn1f": """把下面这段小说要写的情节，拆成 7 个 beat（事件拍），每个 beat 一行。
每一行写清三件事：
  (a) 谁做了什么、结果怎样；
  (b) 这个 beat 复用了上一个 beat 的哪一件实物（写名字）；
  (c) 这个 beat 之后，那件实物变成了什么样。
**第 6 个 beat 的 (c)** 必须写成一句比喻（「某物像……」），全篇只有这一处比喻。
**只有第 4 个 beat**，在行末再写一个开头词，从这些词里选：于是、所以、但是、然后、后来、因此、不过。
其余六个 beat 不写开头词。只写这七行，不要写正文。
输出格式：1. 谁做什么 → 复用：某物 → 之后：某物变成……（第 4 行末加「｜ 开头：于是」；第 6 行的「之后」要写成比喻）

场景：%s""",
    # R48：C2（短句罗列）99 vs 人 128。照 conn1f 的路子，把「短句」写进骨架而不是加填句规则。
    "conn1c": """把下面这段小说要写的情节，拆成 7 个 beat（事件拍），每个 beat 一行。
每一行写清三件事：
  (a) 谁做了什么、结果怎样；
  (b) 这个 beat 复用了上一个 beat 的哪一件实物（写名字）；
  (c) 这个 beat 之后，那件实物变成了什么样。
**第 6 个 beat 的 (c)** 必须写成一句比喻（「某物像……」），全篇只有这一处比喻。
**第 2 和第 5 个 beat 的 (a) 末尾**，各再标一个「短」：这一拍正文里要有一句**不超过十个字的独立短句**
（只有主语加一个动作，不加修饰、不合并到别的句子里），用「｜ 短」标出来。
**只有第 4 个 beat**，在行末再写一个开头词，从这些词里选：于是、所以、但是、然后、后来、因此、不过。
其余六个 beat 不写开头词。只写这七行，不要写正文。
输出格式：1. 谁做什么 → 复用：某物 → 之后：某物变成……（第 4 行末加「｜ 开头：于是」；第 6 行的「之后」要写成比喻；第 2、5 行末加「｜ 短」）

场景：%s""",
    # R52：zeroana 走填句路线付 O3c −10.9（r51：40.0 vs 50.9）。照 r48 的经验搬进骨架：
    # 结构性要求写进骨架只付 −2.9，写进填句付 −10.7（plans/122 §1、plans/123 §1）。
    "conn1z": """把下面这段小说要写的情节，拆成 7 个 beat（事件拍），每个 beat 一行。
每一行写清三件事：
  (a) 谁做了什么、结果怎样；
  (b) 这个 beat 复用了上一个 beat 的哪一件实物（写名字）；
  (c) 这个 beat 之后，那件实物变成了什么样。
**第 6 个 beat 的 (c)** 必须写成一句比喻（「某物像……」），全篇只有这一处比喻。
**每个 beat 的 (a) 里**，同一拍相邻两句主语是同一个人时，第二句直接接动词、不重复「他」——
把这条写成 (a) 的文字本身（例：「林砚把椅子往前拖了半步，伸手去够杯子。」而不是「……。他伸手去够杯子。」）。
**只有第 4 个 beat**，在行末再写一个开头词，从这些词里选：于是、所以、但是、然后、后来、因此、不过。
其余六个 beat 不写开头词。只写这七行，不要写正文。
输出格式：1. 谁做什么 → 复用：某物 → 之后：某物变成……（第 4 行末加「｜ 开头：于是」；第 6 行的「之后」要写成比喻）

场景：%s""",
    # R62：conn2 在 O3c(54.9)/C(1.3)/C3(0) 上全面好于 conn1f，唯独 S1 64.5（人锚 40）——
    # 它给的是「第 3、5 两个 beat 各一个开头词」。只改这一处（改回第 4 个 beat 一个），
    # 用来把 S1 的抬升归因到「开头词个数」而不是 conn2 的其他差异。
    "conn2a": """把下面这段小说要写的情节，拆成 7 个 beat（事件拍），每个 beat 一行。
每一行写清三件事：
  (a) 谁做了什么、结果怎样；
  (b) 这个 beat 复用了上一个 beat 的哪一件实物（写名字）；
  (c) 这个 beat 之后，那件实物变成了什么样。
**只有第 4 个 beat**，在行末再写一个开头词，从这些词里选：于是、所以、但是、然后、后来、因此、不过。
其余六个 beat 不写开头词（正文里就从人、物、动作起笔）。只写这七行，不要写正文。
输出格式：1. 谁做什么 → 复用：某物 → 之后：某物变成……（第 4 行末加「｜ 开头：于是」）

场景：%s""",
}

FILL_HEAD = """下面是一段中文科幻小说片段的写作任务，以及已经定好的七个 beat。请照着这七个 beat 写成正文。

把每个 beat 写成 2 到 3 句，七个 beat 按顺序推进，不要跳过、不要合并、不要加新的 beat。

【衔接要求（最重要）】
- 每个 beat 里要出现上一行「复用」那件实物的**另一个说法**：上一行写「机柜」，这里写「那台铁柜」「柜门」；
  上一行写「拧紧」，这里写「拧到头」。**接着写，不重复写**：同一个词不要原样连写两遍。
- 每五六句里有一句用承接词开头就够：于是、所以、但是、然后、后来、因此、不过。
- 人、物在连续几句里是同一个对象时，用「他／她／它／这／那」接着写；但第一次提到它要先写出名字。
%s
【形式要求】
- 全文约 1200 汉字，一次成稿。
- 25 到 30 句；六字以内的短句不超过 5 句，四十字以上的长句 5 到 6 句，其余中长句。
- 分 9 到 11 个自然段，每段 100 到 220 字，每段至少三句；段之间空一行，段首不缩进。
- 引号里的对话约占 12%% 到 18%%。
- 每段最后一句不超过八字，且必须是一个动作或一句对话。
- 要写环境，就让人物先有个动作，环境从那动作里带出来，一句就够。

场景：%s

=== 七个 beat ===
@@BEATS@@

现在开始写正文，只输出正文。"""

# R17：r12↔r13/r16 证明模型不会同义改写，只会拿明喻顶上（plans/112 §2）。
# 这一条把「同一件东西的几种叫法」直接发到它手上，看它会不会用——如果会用，
# 咬合就不必再靠明喻或承接词来买。
TERMS = {
    1: """【换词表】（同一件东西的几种叫法。要回头提它的时候，从这一行里挑一个说法换上去，不要老用同一个词）
  · 那块显示地球演化结果的屏幕：屏幕／显示屏／那块板子／面前的画面
  · 机房里的机柜：机柜／柜子／铁皮箱／柜门那边
  · 键盘旁边的触控板：触控板／板面／手边那块塑料
  · 参数面板：参数面板／面板／那一栏
  · 油纸包着的烧饼：烧饼／那块饼／面饼／手里那点吃的
  · 机箱上的指示灯：指示灯／那一点绿／小灯
  · 关掉生命选项：关掉／摁下／把那一项抹去／让它停下
  · 时间轴：时间轴／进度条／那条线
""",
    2: """【换词表】（同一件东西的几种叫法。要回头提它的时候，从这一行里挑一个说法换上去，不要老用同一个词）
  · 数据磁带：磁带／那盘带子／卷盘／带子里的东西
  · 拷贝用的机子：拷贝机／那台机子／设备／机器
  · 采集机：采集机／机体／机器／那台东西
  · 机房：机房／车间／后区／这片地方
  · 屋顶：屋顶／房顶／顶棚／上头
  · 催促：催／赶／追着问／一遍遍问
  · 撞见：撞见／看见／碰上／走到跟前才发现
  · 越来越大：越来越大／一台比一台大／尺寸往上翻
""",
}

FILL_EXTRA = {
    "base": "",
    "tight": "- **每个 beat 的第一句，必须接住上一个 beat 最后一句**：用指代、或用上一 beat 末句里那件实物的换说法。\n",
    "nohead": "- 复现的那个词不许落在下一句开头的三个字里（写在句中或句尾都可以）。\n",
    "quota45": "- 承接词的密度按「每四五句一句」把握（比上面那条略密一点）。\n",
    # R4：O3c 量的是「相邻两句是不是在说同一件事」。把每个 beat 压短、让第二句只做补充说明，
    # 相邻句就更容易落在同一个话题上（这是 O3c 的直接成因，而非它的近似指标）。
    "dense": "- **下面这条覆盖前面「每个 beat 写 2 到 3 句」**：每个 beat 只写 1 到 2 句。\n"
             "- 一个 beat 里如果写两句，第二句必须是对第一句那件事的补充说明（同一个东西的另一面、\n"
             "  它导致的下一个现象），不要引入新的人、新的地点、新的动作。\n",
    # R6：r5 的 O3c 有一半靠明喻换说法（「铁柜似的机箱」），把 C 轴（比喻）从 1.73 推到 4.25。
    "nosim": "- **换说法不许用比喻**：不要用「像／好像／似的／仿佛／如同」给上一句的东西造喻体。\n"
             "  换说法只走三条路：上下位词（机箱→那台柜子）、部位词（柜门、指示灯、螺丝）、指代（它、那台东西）。\n",
    # R7：人锚 O3 636 而 r5 755 —— 人更常在**句内**把同一个词再说一遍，只是不摆在接缝上。
    "inword": "- **下面这条覆盖前面「同一个词不要原样连写两遍」**：同一个名词（屏幕、机柜、烧饼）可以在句中反复出现，\n"
              "  让读者一眼认出说的是同一件东西；但**相邻两句的接缝**仍要干净：上一句末尾的词，不要出现在下一句开头。\n"
              "  也就是说：让词在句子中间回来，不要在句子之间来回摆渡。\n",
    # R8：直接对着 O3c 的成因下指令 —— 每一句都挂着上一句的一个实字（但不许放句首、不许贴着接缝）。
    "charhook": "- **每一句都要挂着上一句的一个实字**：写这一句之前，先看上一句里出现过的一个实词（人、物、动作都算），\n"
                "  把那个字（或那个词）放进这一句的句中或句末，让人顺着这个字看出两句在说同一件事。\n"
                "  但不要放在句首三个字里，也不要紧贴上一句的末尾。\n",
    # R8 配套：骨架里已经指定了每拍的开头词，这里只负责「照做」。
    "openword": "- 骨架里给每一拍指定了开头词，那一拍的第一句就用那个词开头，别的句子不要再用它。\n",
    # R9：r8 把六个开头词全用上，S1 冲到 260/千句（人锚 40，6.5 倍）。人写 25 句只用一次。
    "openfew": "- 骨架里备了 6 个开头词，但**整篇只挑 1 到 2 个来用**（其余拍的第一句不要用承接词开头，\n"
               "  直接从人、物、动作起笔）。挑最需要转折或承接的那两处。\n",
    # R10：诊断发现 O3c 与篇幅强负相关（× 汉字数 = −0.41），而 N19 各轮只有 450–650 汉字，
    # 比 N13 的 856 短一半。dense 把 beat 压到 1–2 句是对的（话题聚拢），代价是篇幅掉下来。
    # 这条把每种拍放回 3–4 句，但每句仍只能做补充说明——保机理、补篇幅。
    "dense4": "- **下面这条覆盖前面「每个 beat 写 2 到 3 句」**：每个 beat 写 3 到 4 句，\n"
              "  每一句都只做补充说明（同一个东西的另一面、它的下一步变化、它引起的下一个现象），\n"
              "  不许引入新的人、新的地点、新的动作。全文因此要写到 1100 汉字以上。\n",
    # R13：r12 的 C 轴还剩 2.9（人 1.4）。nosim 只禁「拿比喻当换说法」，这里连装饰性比喻一起停掉。
    "nofig": "- **全文不许出现「像、好像、似的、如同、仿佛、宛如」这些字**。要写状态，就写物件的形状、位置、数量、\n"
             "  颜色、声音、温度，不要打比方。\n",
    # R14：r13 停掉比喻后只能靠同词重复接住，C3（句界顶针）从 0 反弹到 11.9。
    # 允许重复，但把重复赶进句子内部——这正好是人锚的形态（O3c 高、C3 为 0）。
    "seam": "- 同一个词可以重复用，但**不要摆在那两句的交界上**：上一句最后一个词，不要成为下一句的开头；\n"
            "  把它放到下一句的中间或后段去。句首三个字和句尾三个字都留给别的字。\n",
    # R15：r14 把句尾也限住了，模型索然不再重复（O3 679→812）。放宽：句尾随便用，只禁句首。
    "seam2": "- 同一个词可以反复用，只是**别让上一句末尾的那个词又出现在下一句的开头两个字里**。\n"
             "  它出现在下一句的中段、后段、或者上一句自己的末尾，都不算毛病；也不要为了避开它而改写整句的意思。\n",
    # R16：nofig（全禁）会把 C3 推回 11.9；允许（r12）又让 C 停在 2.9。配额制取中间。
    "figquota": "- **全文最多只允许一处比喻**：「像／好像／似的／仿佛／如同／宛如」这些字，整篇加起来只能用一次。\n"
                "  其余地方要写状态，就写形状、位置、数量、颜色、声音、温度。\n",
    # R19：留出场景上 Bc（无主小句）没降（6.6 ≈ N13 6.8），r12 的 2.6 看着是场景特异。
    # Bc 量的是「短分句起头就是动词、前十字没主语」，所以直接补主语。
    "nobare": "- **不要写没有主语的分句**：凡是写动作，前面要有人或物做主语（他／她／它／那人／柜子／屏幕）。\n"
              "  不要连着两个分句都不用主语；也不要为了省字把主语砍掉，写成「挂了张纸」「抹掉碎屑」这种。\n",
    # R21：Bc 量的是「短分句以动词开头、前十字无主语」。nobare 只是泛泛要求，这条点名禁掉那种句法。
    "nb2": "- 短分句也必须有主语。**不许写「动词开头的裸分句」**——像「抹掉碎屑」「擦干净了」「塞进抽屉」「看了一眼」，\n"
           "  一律改写成带主语的：「他把碎屑抹掉」「柜面擦干净了」「他把册子塞进抽屉」。\n"
           "  全篇凡是六个字到十五个字的短分句，前面都要有人或物顶着。\n",
    # R22：dense 让句子变长、分句变多，主语最容易在第三个分句往后丢。直接把分句数量限住。
    "oneclause": "- **一个句子最多两个分句**（用逗号隔开的算一个分句）。要写第三件事，就另起一句。\n"
                 "  每句话都要能一口气读完，不要拖成一个长串。\n",
    # R24：oneclause 把句子都压成中长句，C2（短句罗列）掉到 55（人 128）。补回节奏。
    "short": "- 全篇要有 **5 到 7 个不超过八个字的短句**，单独成句，用来顿一下节奏，比如「他没动。」「很静。」「门轴响了。」\n"
             "  前后各留一句长的，不要连着三句都用短的。\n",
    # R26：r24 的 short 补短句毁了咬合，因为补出来的短句是「很静。」这种裸句。
    # 这条要求短句也带主语 + 带走上一句的一个实字——把短句变成咬合的支点而不是句界洞。
    "short2": "- 全篇要有 **4 到 6 个不超过八个字的短句**，单独成句；每个短句都要有人或物做主语，\n"
              "  并且要带上上一句里的一个实字（比如上一句写了「柜面」，短句就可以是「柜面凉了。」）。\n"
              "  不许写「很静。」「还是没有。」这种没有主语的短句。\n",
    # R51：零形式回指。人锚的分句首代词率 58.3/千分句，N13 只有 39.5（裸小句堆的），
    # 我们修 Bc 修到 92（plans/124）。这条不动 Bc，只压「每句都用他起头」这个语气。
    # 换掉留一法里最弱的 nosim（−2.8）；conn1f 骨架已把比喻限死在 1 处，nosim 本来就在重复。
    "zeroana": "- **同一拍里相邻两句的主语是同一个人时，第二句不要再用「他／她／它」起头**：\n"
               "  直接接动作（「伸手去够杯子。」），或把主语换成身体部位／物件（「他的手停在半空。」）。\n"
               "  全篇以「他／她／它」开头的分句**不超过八个**（写完数一遍）。\n",
    # R53：charhook 与 zeroana 抢的是同一件事——「这一句开头放什么」。
    #   charhook 要求挂上一句的实字（不放在句首三个字里），zeroana 要求别用「他」起头。
    #   合成一条，省出一份预算给别的（r51 九条规则把 charhook 挤掉了：O3c 50.9→40.0）。
    "charhookz": "- **每一句都要挂着上一句的一个实词**（人、物、动作都算），放进这一句的**句中或句末**，不要放在句首。\n"
                 "  所以这一句**不要用「他／她／它」开头**：直接从那个实词或动作接下去——\n"
                 "  「柜面凉了。」「伸手去够杯子。」都比「他伸手去够杯子。」好；主语是同一个人时也不重复写，\n"
                 "  读者顺着那个实词就知道是谁。\n",
    # R58：带内选择挑出来的稿子偏短（中位 566，池要求 ≥600），而短的正是短句密的那批。
    #   不去动 dense（它是载荷规则：拿掉后 O3c 44.7/C2 77/Bc 5.1 全崩，plans/126），
    #   改成直接点名句数下限。
    "long2": "- **全篇不少于二十六句**，每个 beat 至少两句（在 dense「只写 1 到 2 句」之上再加一句），\n"
             "  多出来的那句写这一拍里人物的下一个动作或那件东西的另一个细节，不要写环境、不要加新人物。\n",
    "figquota2": "- **全文最多只允许两处比喻**（「像／好像／似的／仿佛」），其余地方要写状态就写形状、位置、数量、颜色、声音、温度。\n",
    # R49：r48 把「短句」写进骨架 → C2 124.7 达标但 C3 从 0 弹到 13.6（短句制造句界顶针）。
    # 改回填句规则，并把防顶针写进同一条要求里。
    "c2fill": "- **每两个 beat 里要有一次「一句话说完」**：全篇要出现 6 到 8 个**不超过十个字的独立短句**，\n"
              "  每个短句都要有人或物做主语。**这些短句里，任何一句都不许用上一句末尾的那个词开头**，\n"
              "  也不许在句首复述那件实物的名字（写「它凉了。」可以，写「柜面凉了。」要用在别处）。\n",
    # R31：nobare + nb2 + 「了结尾」三条合并成一条，减少规则条数（plans/115 §3 容量饱和）。
    # Bc 最锐利的口径（AUC 0.945）是「以了/满/完/掉收尾、前十字无人称代词、且不含的」——
    # 这正是「看了好一会儿」「胶带翘得更开了」这类句子，所以直接点名两种形态。
    "subj": "- 每个分句都要有人称代词或人名起头（他／她／我／你／老周／林砚）。两种写法一律不许：\n"
            "  ① 动词开头的裸分句（「抹掉碎屑」「擦了柜面」）；\n"
            "  ② 以「了／满／完／掉」收尾、开头却不是人称或人名的短分句（「看了好一会儿」「胶带翘得更开了」）。\n"
            "  要写完成，就把「了」放句中（「他擦柜面擦到发亮」），或者写成「已经……」「还在……」。\n",
    # R32：r31 的规则式要求只把 Bc 从 4.3 压到 4.0（噪声内）。换可数配额——历史上配额制最管用。
    "lema3": "- **全篇以「了」结尾的分句不超过三个**（数一遍）。其余要写完成状态，就把「了」放到分句中间，\n"
             "  或者改用「已经……」「还在……」「正……」这类说法。\n",
    # R38：代词密度是 Bc 的根：人锚 36.25/千字，装置 16.97/千字（不到一半）。
    # 但 repair 的教训是「贴代词」会做坏中文，所以这里要求的是**用代词做主语**（不是往名词前面贴）。
    "pron": "- 全篇人称代词（他／她／它／他们／她们）要出现 **11 到 14 次**，让人物一直是动作的起点：\n"
            "  写「他把柜门推开」，不要写「柜门被推开了」。代词要放在句子或分句的**开头**，\n"
            "  不许贴在名词主语前面（不许写「它柜门」「他林砚」这种）。\n",
    # R40：Bc 的根是代词只有人的 43%（plans/118）。搬进视角约束，而不是再加一条填句规则。
    "pov": "- 全篇只跟一个人物的视角：写**他**看到的、**他**做的、**他**听见的。\n"
           "  他自己做的事，主语一律用「他／她」，不要改用物件当主语（不写「柜门被推开了」，写「他把柜门推开」）。\n"
           "  别人只写动作和声音，不写别人心里怎么想。\n",
    # R41：O3c 还差人锚 17%（46.5 vs 55.9），试「一件实物贯穿全篇」。
    "holdobj": "- 选一件实物（屏幕／柜门／磁带／照片／杯子），让它**贯穿全篇至少四拍**，\n"
               "  每次出现都用**同一个词**指它（不要一会儿「屏幕」一会儿「显示屏」）。\n",
    # R45：holdobj 把比喻压到 0（人 1.4）。「最多两处」被模型读成「不要」，改正向措辞。
    "sim12": "- 全篇要有 **一处、最多两处**比喻（「像／好像／似的／仿佛」），用在最需要看见的那件东西上；\n"
             "  其余地方照旧只写形状、位置、数量、颜色、声音、温度。\n",
}


def prompt_pair(scene: int, skel: str, fill: str) -> tuple[str, str]:
    parts = [f for f in fill.split(",") if f]
    extra = "".join(FILL_EXTRA[f] for f in parts if f != "terms")
    if "terms" in parts:
        extra += TERMS[scene]
    return SKEL[skel] % brief(scene), (FILL_HEAD % (extra, brief(scene)))


def one(tag: str, scene: int, k: int, skel: str, fill: str, skel_cache: Path | None) -> dict:
    out = BASE / tag
    out.mkdir(parents=True, exist_ok=True)
    name = "s%dc%02d" % (scene, k)
    sp, fp = prompt_pair(scene, skel, fill)
    seed = 830000 + scene * 1000 + k
    sk_file = out / (name + ".skel.txt")
    if sk_file.exists():
        skeleton = sk_file.read_text(encoding="utf-8-sig")
        sa = 0.0
    else:
        skeleton, sa = _call(sp, seed)
        sk_file.write_text(skeleton + "\n", encoding="utf-8")
    txt, sb = _call(fp.replace("@@BEATS@@", skeleton), seed + 7)
    (out / (name + ".md")).write_text(txt + "\n", encoding="utf-8")
    meta = {"file": name + ".md", "tag": tag, "skel": skel, "fill": fill,
            "model": MODEL, "temperature": TEMP, "n_cjk": CJK(txt),
            "seconds": round(sa + sb, 1),
            "generated_at": time.strftime("%Y-%m-%dT%H:%M:%S+0800")}
    (out / (name + ".md.meta.json")).write_text(json.dumps(meta, ensure_ascii=False, indent=1),
                                                encoding="utf-8")
    return meta


def gen(tag: str, skel: str, fill: str, scenes: list[int], n: int, workers: int) -> int:
    jobs = [("%s/s%dc%02d.md" % (tag, sc, k), sc, k)
            for sc in scenes for k in range(1, n + 1)
            if not (BASE / tag / ("s%dc%02d.md" % (sc, k))).exists()]
    print("[%s] skel=%s fill=%s 待生成 %d 份，并发 %d" % (tag, skel, fill, len(jobs), workers))
    t0, done = time.time(), 0
    with ThreadPoolExecutor(max_workers=workers) as ex:
        futs = {ex.submit(one, tag, sc, k, skel, fill, None): nm for nm, sc, k in jobs}
        for f in as_completed(futs):
            try:
                m = f.result()
            except Exception as e:                        # noqa: BLE001
                print("[ERR] %-16s %s: %s" % (futs[f], type(e).__name__, e), flush=True)
                continue
            done += 1
            print("  [%2d/%2d] %-18s %4d 汉字 %5.1fs" % (done, len(jobs), m["file"], m["n_cjk"],
                                                        m["seconds"]), flush=True)
    print("[%s] 完成 %d 份（%.1f 分钟）" % (tag, done, (time.time() - t0) / 60.0))
    return 0


# ---------------------------------------------------------------- 打分
KEYS = [("O3c", "O3c 实字咬合 ↑主诊断"), ("O3", "O3 零重叠 ↓"), ("S1", "S1 承接词 ↑"),
        ("C3", "C3 顶针 ↓"), ("C2", "C2 短句罗列 ↓"), ("C6", "C6 形容词裸用 ↓"),
        ("ax_C", "C 比喻 ↓"), ("ax_Bc", "Bc 无主小句 ↓")]


def measure(text: str) -> dict:
    import cohesion as K
    import cue_detect as C
    import defect_axes as D
    r = dict(K.rates(text))
    r["O3c"] = K.char_overlap(text)["O3c"]
    cu = C.score(text) or {}
    for code in ("C2", "C3", "C6"):
        r[code] = float((cu.get(code) or {}).get("rate", 0) or 0)
    for k, v in D.rates(text).items():
        r["ax_" + k] = v
    return r


def table(scenes: list[int]) -> int:
    import statistics as st
    from build_pool_specs import human_anchors

    groups: list[tuple[str, list[str]]] = []
    hum = [t if isinstance(t, str) else t[1] for t in human_anchors()]
    groups.append(("人锚(target)", hum))
    n13 = [f.read_text(encoding="utf-8-sig") for sc in scenes
           for f in sorted((ROOT / "results" / "pool_200").glob("s%dn13_*.md" % sc))]
    groups.append(("N13基线", n13))
    for d in sorted(p for p in BASE.glob("r*") if p.is_dir()):
        files = sorted(d.glob("s*c*.md"))
        if files:
            meta = json.loads((files[0].parent / (files[0].name + ".meta.json")).read_text(encoding="utf-8"))
            groups.append(("%s(%s/%s)" % (d.name, meta.get("skel"), meta.get("fill")),
                           [f.read_text(encoding="utf-8-sig") for f in files]))

    rows = {name: [measure(t) for t in texts] for name, texts in groups}
    head = "  %-22s %4s" + " %10s" * len(KEYS)
    print(head % (("组", "n") + tuple(k for k, _ in KEYS)))
    for name, rs in rows.items():
        cells = [st.median([r[k] for r in rs]) for k, _ in KEYS]
        print(("  %-22s %4d" + " %10.1f" * len(KEYS)) % ((name, len(rs)) + tuple(cells)))
    print("  " + "  ".join("%s=%s" % (k, lab.split(" ")[0]) for k, lab in KEYS))
    out = {name: {k: round(st.median([r[k] for r in rs]), 1) for k, _ in KEYS} | {"n": len(rs)}
           for name, rs in rows.items()}
    (ROOT / "results" / "n19_rounds.json").write_text(json.dumps(out, ensure_ascii=False, indent=1),
                                                      encoding="utf-8")
    print("→ results/n19_rounds.json")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--tag", default="r1")
    ap.add_argument("--skel", default="chain", choices=tuple(SKEL))
    ap.add_argument("--fill", default="base",
                    help="可叠加，逗号分隔，如 dense,nosim；合法项：%s" % ",".join(FILL_EXTRA))
    ap.add_argument("--n", type=int, default=6)
    ap.add_argument("--scenes", default="1,2")
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--score", action="store_true")
    a = ap.parse_args()
    scenes = [int(x) for x in a.scenes.split(",") if x.strip()]
    bad = [f for f in a.fill.split(",") if f not in FILL_EXTRA and f != "terms"]
    if bad:
        raise SystemExit("!! 未知 fill 片段：%s（可选 %s）" % (bad, list(FILL_EXTRA)))
    if a.score:
        return table(scenes)
    return gen(a.tag, a.skel, a.fill, scenes, a.n, a.workers)


if __name__ == "__main__":
    raise SystemExit(main())
