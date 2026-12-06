# -*- coding: utf-8 -*-
"""`plans/466`：把 `conn1h` 的形式约束**拆成两条子句**（运行期造中间骨架，不改 `gen_pool_n19.py`）。

`conn1h` 的那一行是：
  **下一拍的开头**：直接用**动作**起头（「伸手去够」这种），不要用实物名，**也不要用「他／她／它」**。

拆成两个变体（其余各行逐字不动）：
  `conn1hA`：**保留"动作起头"，只去掉"禁代词"**
  `conn1hB`：**去掉"动作起头"，保留"禁代词"**（连"不要用实物名"一起保留）

用法：
  python -X utf8 code/qa_skel_synth_gen.py --variant A --scene 3 \
      --brief-file "plans/458-题面-s3-第二题.txt" --target 2400 --n 120 --tag a_q4_s3_chA24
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

ORIG = ("**下一拍的开头**：直接用**动作**起头（「伸手去够」这种），不要用实物名，"
        "**也不要用「他／她／它」**。")
VAR = {
    # 保留动作起头，去掉禁代词
    "A": "**下一拍的开头**：直接用**动作**起头（「伸手去够」这种），不要用实物名。",
    # 去掉动作起头，保留禁代词
    "B": "**下一拍的开头**：不要用实物名，**也不要用「他／她／它」**。",
}
NAME = {"A": "conn1hA", "B": "conn1hB", "g": "conn1g", "h": "conn1h", "s": "state"}


def main() -> int:
    argv = sys.argv[1:]

    def opt(name, default):
        return argv[argv.index(name) + 1] if name in argv else default

    variant = opt("--variant", "A")
    if variant not in NAME:
        raise SystemExit("--variant 只能是 A / B / g / h / s")
    scene = int(opt("--scene", "3"))
    bf = Path(opt("--brief-file", "plans/458-题面-s3-第二题.txt"))
    if not bf.is_absolute():
        bf = ROOT / bf
    target = opt("--target", "2400")
    n = opt("--n", "120")
    tag = opt("--tag", "a_q4_s3_ch%s" % variant)
    head = opt("--head", "v1")
    fill = opt("--fill", EIGHT)

    if variant in VAR:
        if ORIG not in G.SKEL["conn1h"]:
            raise SystemExit("conn1h 里找不到那一行，模板已变")
        G.SKEL[NAME[variant]] = G.SKEL["conn1h"].replace(ORIG, VAR[variant])
        assert G.SKEL[NAME[variant]] != G.SKEL["conn1h"]
    skel = NAME[variant]

    text = bf.read_text(encoding="utf-8").strip()
    print("题干 md5 = %s，%d 字" % (hashlib.md5(text.encode()).hexdigest()[:10], len(text)))

    if target != "1200":
        if LEN_OLD not in G.FILL_HEAD:
            raise SystemExit("找不到字数句：%r" % LEN_OLD)
        for attr in ("FILL_HEAD", "FILL_HEAD2"):
            setattr(G, attr, getattr(G, attr).replace(LEN_OLD, "全文约 %s 汉字" % target))
        G.HEAD = G.FILL_HEAD2 if head == "v2" else G.FILL_HEAD
        assert "全文约 %s 汉字" % target in G.HEAD

    base_a, base_b = G.prompt_pair(scene, skel, fill)
    if target != "1200" and ("全文约 %s 汉字" % target) not in base_b:
        raise SystemExit("字数没进到 prompt 里")
    G.brief = lambda sc: text
    a, b = G.prompt_pair(scene, skel, fill)
    if b == base_b and target == "1200" and variant != "s":
        raise SystemExit("prompt 没变（题干注入失败？）")
    print("骨架 %s：prompt %d 字；正文 prompt %d 字（含 @@BEATS@@：%s）"
          % (skel, len(a), len(b), "@@BEATS@@" in b))
    if variant in VAR and ORIG in a:
        raise SystemExit("变体骨架里还留着原句")

    if "--dry-run" in argv:
        return 0

    A._lock_activity()                       # noqa: SLF001
    sys.argv = ["gen_pool_n19.py", "--tag", tag, "--skel", skel, "--fill", fill,
                "--n", str(n), "--scenes", str(scene), "--head", head, "--workers", "2"]
    print("tag=%s n=%s scenes=%d skel=%s target=%s" % (tag, n, scene, skel, target))
    print("路由检查：%s" % __import__("program_r53").route())
    return G.main()


if __name__ == "__main__":
    raise SystemExit(main())
