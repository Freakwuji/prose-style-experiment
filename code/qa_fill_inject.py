"""P22：在**不改 `gen_pool_n19.py`** 的前提下，运行时注入新 fill 片段并跑同窗多臂。

A 线写范围只有 `code/qa_*.py` / `results/qa_*.json` / `results/pool_n19/a_*` / `plans/250-299`；
而 `FILL_EXTRA` 在 `code/gen_pool_n19.py`（共享文件，pipeline 在调用时才查它）。
本脚本因此把新词条注入到**已导入的模块对象**上，再用现成的 `qa_arm_runner` 跑，
共享文件一个字节都不动；若实验成立，由 pipeline 侧把它正式并入 `FILL_EXTRA`。

用法（与 qa_arm_runner 完全一致，只是多一层注入）：
    python -X utf8 code/qa_fill_inject.py --variant charhook2 --n 120 --scenes 1 \
        --rounds 4 --skel state --workers 2 \
        --arm "a_p22_s1_base=<七元组>" --arm "a_p22_s1_null=<七元组>" \
        --arm "a_p22_s1_ch2=<七元组>,charhook2"

`--variant` 决定注入哪一条文本（都在本文件里写死，便于审计与复现）。
"""

from __future__ import annotations

import sys

# ---------------------------------------------------------------------------
# 候选 fill 片段：每条都写清"它想改什么"（plans/299 §五 的预测对象）
# ---------------------------------------------------------------------------
VARIANTS: dict[str, str] = {
    # 核心假设：把 charhook 的「一个」改成「两个」。
    # 位置与 charhookz 一致（句中/句末），避免"句首三个字"这条另开一份预算。
    "charhook2": (
        "- **每一句都要挂着上一句的两个实字**（人、物、动作都算）：写这一句之前，"
        "先看上一句里出现过的两个实词，把它们放进这一句的**句中或句末**，不要都堆在句首。\n"
    ),
    # 对照写法：只加"至少两个"，不限制位置（用来区分"数词"与"位置"两个因素）。
    "charhook2free": (
        "- **每一句都要挂着上一句的至少两个实字**（人、物、动作都算），放在哪里都行。\n"
    ),
    # 备选机制：原样复用同一件实物的名字（对应 plans/280 §七 的 repeatname）。
    "repeatname": (
        "- **下一个 beat 的第一句，原样再说一次上一个 beat 末句里那件实物的名字**："
        "不要用指代（它/那个/这东西），也不要换说法（同义改写）。\n"
    ),
    # P26：禁顶针的**不同种类**写法。已失败的三条（seam/seam2/nohead）都是
    # "把重复的那个词**挪走**"（模型于是保留重复、只换位置）。这里改为**自检式硬约束**：
    # 要求逐句核对交界处的实际字符，并给出可执行的修正动作（换掉整句开头）。
    "noantiA": (
        "- **写完以后，从头逐句核对一遍交界处**：每一句的**第一个字**，不许是上一句"
        "**最后两个字**里的任何一个字。发现相同，就把这一句开头那一小段**整句换掉**"
        "（换成人或物起头、或者从动作起头），不要为了让一个字不同而改写整句的意思。\n"
    ),
    # 变体：只禁"同一个双字词被拆在交界两侧"（比 noantiA 窄，用来分离"字"与"词"两种粒度）。
    "noantiB": (
        "- **相邻两句之间不许共用同一个双字词**：上一句末尾那个双字词（如「抽屉」「碗沿」），"
        "不许再接在下一句的开头（拆成两个字放也不行）。重复用词本身可以，"
        "把它放到更后面、或者留在上一句内部就行。\n"
    ),
    # P28：把 noantiA 那种"自检 + 修正动作"的形式搬到**字数**上。
    # 现有字数词条全是"计数式"（dense4 的"写到 1100 汉字以上"），按 plans/302/303 计数不被执行；
    # 本条同时给上下限 + 可执行的修正动作 + 只改一处，用来检验"形式"本身是不是决定因素。
    "lenchk": (
        "- **写完以后数字数**：全文要在 700 到 850 个汉字之间。"
        "不足 700，就挑**最长的那一拍**补一句补充说明（不引入新的人、新的地点、新的动作）；"
        "超过 850，就从**最长的那一拍**里删掉一句补充说明；只调这一处，别重写全文。\n"
    ),
    # P28（plans/320）判明：lenchk 的"删"分支被过度触发（d4 对 −60.5 字，CI 排除 0），
    # 而模型对自身长度的估计系统性偏长 ⇒ 本条**只补不删**，直接检验该机制，
    # 并试图把中心推向上带而不是压向下带。预注册见 plans/321。
    "lenchk_only": (
        "- **写完以后数字数**：全文要在 700 到 850 个汉字之间。"
        "**只有不足 700 才动手**：挑**最短的那一拍**补一句补充说明（不引入新的人、新的地点、新的动作）；"
        "已经够 700 就**什么都别改**，尤其不要删句子。\n"
    ),
    # P31（plans/323）判明：任何"成文后修正"都只会往下压（单向阀）。
    # 本条把约束**前移到结构层**：只给句数额度、不出现"字"字、并明令写完不再增删。
    # 依据：汉字/句 在三个臂上稳定 19.9–20.1（极差 1.5%），len ≈ 19.9 × 句数。
    # 38–42 句 ⇒ 预期中位 756–836，落在目标带 [700,850]。预注册见 plans/324。
    "sentq": (
        "- **这一章请写 38 到 42 句**（句号、问号、感叹号、省略号各算一句；逗号分句不算）。"
        "**动笔前先把 38–42 句的结构排好**；写完不再增删句子。\n"
    ),
}


def inject(variants: list[str]) -> None:
    import gen_pool_n19 as G

    for name in variants:
        if name not in VARIANTS:
            raise SystemExit(
                "!! 未知 variant %r；可选 %s" % (name, ", ".join(sorted(VARIANTS)))
            )
        if name in G.FILL_EXTRA:
            raise SystemExit("!! %r 已存在于 FILL_EXTRA，勿用注入覆盖官方词条" % name)
        G.FILL_EXTRA[name] = VARIANTS[name]
        print("[inject] %s ← %d 字（仅本进程内生效）" % (name, len(VARIANTS[name])))
    print("[inject] FILL_EXTRA 现有 %d 项" % len(G.FILL_EXTRA))


def main() -> int:
    args = sys.argv[1:]
    variants: list[str] = []
    rest: list[str] = []
    i = 0
    while i < len(args):
        if args[i] == "--variant":
            variants.append(args[i + 1])
            i += 2
        else:
            rest.append(args[i])
            i += 1
    if not variants:
        raise SystemExit("!! 需要至少一个 --variant")

    inject(variants)

    import qa_arm_runner

    sys.argv = ["qa_arm_runner"] + rest
    return qa_arm_runner.main()


if __name__ == "__main__":
    raise SystemExit(main())
