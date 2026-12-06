# -*- coding: utf-8 -*-
"""`plans/475`：把 `conn1g` 的**收尾句规则**与**零形式回指规则**分别拆掉（运行期造骨架）。

`conn1g` 里相关的两处：
  L4-6  (c) 这个 beat 的**收尾句**：句子里要出现那件实物的名字，但**放在句子中间**，
        **句末落在动作或结果上**……**下一拍的开头不要用这个实物的名字起头。**
  L8    **同一拍相邻两句主语是同一个人时，第二句直接接动词、不重复「他」（零形式回指）。**

两个变体（其余各行逐字不动）：
  `conn1g_c1`：**(c) 退回纯状态描述**（去掉"收尾句要有实物名 / 句末落动作"这条）
  `conn1g_c2`：**去掉零形式回指那条**（收尾句规则保留）

用法：
  python -X utf8 code/qa_c3_skel_gen.py --variant c1 --scene 3 \
      --brief-file "plans/471-题面-s3-第三题.txt" --target 3600 --n 120 --tag a_q5_s3_cg36_c1
"""
from __future__ import annotations

import hashlib
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import gen_pool_n19 as G          # noqa: E402
import qa_gen_activity as A       # noqa: E402

EIGHT = "dense,charhook,nobare,nb2,holdobj,zeroana,lema3,seam2"
LEN_OLD = "全文约 1200 汉字"

C_ORIG = ("(c) 这个 beat 的**收尾句**：句子里要出现那件实物的名字，但**放在句子中间**，\n"
          "      **句末落在动作或结果上**（例：「他把那页纸压在铁柜的边沿，听它轻轻响」"
          "而不是「……落在那只铁柜上」）。\n"
          "      **下一拍的开头不要用这个实物的名字起头。**")
C_NEW = "(c) 这个 beat 之后，那件实物变成了什么样（状态/位置/归属的变化）。"

FMT_ORIG = "输出格式：1. 谁做什么 → 复用：某物 → 收尾：句中有那件实物、句末是动作"
FMT_NEW = "输出格式：1. 谁做什么 → 复用：某物 → 之后：某物变成……"

ZERO = "**同一拍相邻两句主语是同一个人时，第二句直接接动词、不重复「他」（零形式回指）。**\n"

# `plans/476`："加强式"顶针禁令（追加到 conn1g 末尾，收尾句规则原样保留）
BAN = ("**顶针禁令（最重要）**：相邻两句不许共用同一个词。上一句里出现过的名词或动词，"
       "**下一句的开头四个字里不许再出现**，也不许用「它／它们／那／这」去指代它——"
       "要回指就把那个词放到下一句的**句中或句末**，句首直接落动作。\n")
BAN_ANCHOR = "其余六个 beat 不写开头词。只写这七行，不要写正文。\n"

NAME = {"c1": "conn1g_c1", "c2": "conn1g_c2", "tk": "conn1g_tk"}


def build(variant: str) -> str:
    base = G.SKEL["conn1g"]
    if variant == "c1":
        for frag in (C_ORIG, FMT_ORIG):
            if frag not in base:
                raise SystemExit("conn1g 里找不到片段，模板已变：%r" % frag[:24])
        out = base.replace(C_ORIG, C_NEW).replace(FMT_ORIG, FMT_NEW)
        if C_NEW not in out or "收尾句" in out:
            raise SystemExit("c1 替换不干净")
    elif variant == "c2":
        if ZERO not in base:
            raise SystemExit("conn1g 里找不到零形式回指那条，模板已变")
        out = base.replace(ZERO, "")
        if "零形式回指" in out:
            raise SystemExit("c2 替换不干净")
    elif variant == "tk":
        if BAN_ANCHOR not in base:
            raise SystemExit("conn1g 里找不到追加锚点，模板已变")
        out = base.replace(BAN_ANCHOR, BAN + BAN_ANCHOR)
        if "顶针禁令" not in out:
            raise SystemExit("tk 追加失败")
    else:
        raise SystemExit("--variant 只能是 c1 / c2 / tk")
    assert out != base
    return out


def main() -> int:
    argv = sys.argv[1:]

    def opt(name, default):
        return argv[argv.index(name) + 1] if name in argv else default

    variant = opt("--variant", "c1")
    scene = int(opt("--scene", "3"))
    bf = Path(opt("--brief-file", "plans/471-题面-s3-第三题.txt"))
    if not bf.is_absolute():
        bf = ROOT / bf
    target = opt("--target", "3600")
    n = opt("--n", "120")
    tag = opt("--tag", "a_q5_s3_cg36_%s" % variant)
    head = opt("--head", "v1")
    fill = opt("--fill", EIGHT)

    skel = NAME[variant]
    G.SKEL[skel] = build(variant)

    text = bf.read_text(encoding="utf-8").strip()
    print("题干 md5 = %s，%d 字" % (hashlib.md5(text.encode()).hexdigest()[:10], len(text)))

    if target != "1200":
        if LEN_OLD not in G.FILL_HEAD:
            raise SystemExit("找不到字数句：%r" % LEN_OLD)
        for attr in ("FILL_HEAD", "FILL_HEAD2"):
            setattr(G, attr, getattr(G, attr).replace(LEN_OLD, "全文约 %s 汉字" % target))
        G.HEAD = G.FILL_HEAD2 if head == "v2" else G.FILL_HEAD
        assert "全文约 %s 汉字" % target in G.HEAD

    G.brief = lambda sc: text
    a, b = G.prompt_pair(scene, skel, fill)
    print("骨架 %s：prompt %d 字；正文 prompt %d 字（含 @@BEATS@@：%s）"
          % (skel, len(a), len(b), "@@BEATS@@" in b))
    if template_guard(variant, a):
        raise SystemExit("变体没生效（prompt 里还留着被删的那条）")

    if "--dry-run" in argv:
        return 0

    A._lock_activity()                       # noqa: SLF001
    sys.argv = ["gen_pool_n19.py", "--tag", tag, "--skel", skel, "--fill", fill,
                "--n", str(n), "--scenes", str(scene), "--head", head, "--workers", "2"]
    print("tag=%s n=%s scenes=%d skel=%s target=%s fill=%s" % (tag, n, scene, skel, target, fill))
    return G.main()


def template_guard(variant: str, prompt: str) -> bool:
    if variant == "c1":
        return "收尾句" in prompt or C_ORIG[:20] in prompt
    if variant == "tk":
        return "顶针禁令" not in prompt
    return "零形式回指" in prompt


if __name__ == "__main__":
    raise SystemExit(main())
