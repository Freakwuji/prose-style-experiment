# -*- coding: utf-8 -*-
"""`plans/448`：**给高剂量臂加一条"禁止顶针"指令**（题面 + 剂量 + C3 抑制句，`gen_pool_n19.py` 不改）。

用法：
  python -X utf8 code/qa_c3_guard_gen.py --scene 1 --brief-file "plans/446-题面-s1-第二题.txt" \
      --target 2400 --n 120 --tag a_q2_s1_2400_c3
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import gen_pool_n19 as G          # noqa: E402
import qa_gen_activity as A       # noqa: E402

EIGHT = "dense,charhook,nobare,nb2,holdobj,zeroana,lema3,seam2"
SENT = "全文约 1200 汉字"
# 注意：FILL_HEAD 是 %-格式串 ⇒ 这一行里**不能出现 %**
C3LINE = ("- 每一句的开头不要重复上一句结尾的字或词：不要用「……的」「……着」「……了」「……就」"
          "这类同字顶针把两句缝起来，上一句的尾巴不要当下一句的开头。\n")


def main() -> int:
    argv = sys.argv[1:]

    def opt(name, default):
        return argv[argv.index(name) + 1] if name in argv else default

    scene = int(opt("--scene", "1"))
    bf = Path(opt("--brief-file", "plans/446-题面-s1-第二题.txt"))
    if not bf.is_absolute():
        bf = ROOT / bf
    target = opt("--target", "2400")
    n = opt("--n", "120")
    tag = opt("--tag", "a_q2_s1_%s_c3" % target)
    head = opt("--head", "v1")
    skel = opt("--skel", "state")
    guard = opt("--guard", C3LINE)

    text = bf.read_text(encoding="utf-8").strip()

    # 1) 长度指令
    if SENT not in G.FILL_HEAD:
        raise SystemExit("找不到长度句：%r" % SENT)
    new = "全文约 %s 汉字" % target
    G.FILL_HEAD = G.FILL_HEAD.replace(SENT, new)
    G.FILL_HEAD2 = G.FILL_HEAD2.replace(SENT, new)
    if new not in G.FILL_HEAD:
        raise SystemExit("长度句替换失败")

    # 2) 顶针抑制句：插到【形式要求】第一条之前
    anchor = "【形式要求】\n"
    if anchor not in G.FILL_HEAD:
        raise SystemExit("找不到锚点：%r" % anchor)
    if "%" in guard:
        raise SystemExit("guard 不能含 %%（FILL_HEAD 是格式串）")
    if not guard.endswith("\n"):
        guard = guard + "\n"
    G.FILL_HEAD = G.FILL_HEAD.replace(anchor, anchor + guard, 1)
    if guard.strip() not in G.FILL_HEAD:
        raise SystemExit("抑制句插入失败")

    # 3) 题干（先重绑 HEAD：`HEAD = FILL_HEAD` 在 import 时已绑定，不打补丁前检查会看不到抑制句）
    G.set_head(head)
    base_b = G.prompt_pair(scene, skel, EIGHT)[1]
    G.brief = lambda sc: text
    b = G.prompt_pair(scene, skel, EIGHT)[1]
    if b == base_b:
        raise SystemExit("题干注入后 prompt 没变")
    if guard.strip() not in b:
        raise SystemExit("抑制句没进 prompt")

    A._lock_activity()                       # noqa: SLF001
    sys.argv = ["gen_pool_n19.py", "--tag", tag, "--skel", skel, "--fill", EIGHT,
                "--n", str(n), "--scenes", str(scene), "--head", head, "--workers", "2"]
    print("长度=%s；已插抑制句 %d 字：%s" % (new, len(guard), guard.strip()[:40]))
    print("tag=%s n=%s scenes=%d head=%s" % (tag, n, scene, head))
    print("路由检查：%s" % __import__("program_r53").route())
    return G.main()


if __name__ == "__main__":
    raise SystemExit(main())
