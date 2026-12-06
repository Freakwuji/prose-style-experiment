# -*- coding: utf-8 -*-
"""`plans/464`：**题面注入 + 句数指令**（`plans/434` 的句数替换 × `plans/444` 的题面替换）。

**不改** `gen_pool_n19.py`：运行期替换 `FILL_HEAD`/`FILL_HEAD2` 的句数句，并注入 `--brief-file`。
用法：
  python -X utf8 code/qa_qvar_sent_gen.py --scene 3 --brief-file "plans/458-题面-s3-第二题.txt" \
      --sent "40 到 45 句" --skel conn1h --n 120 --tag a_q4_s3_ch_s40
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
SENT_OLD = "25 到 30 句"
LEN_OLD = "全文约 1200 汉字"


def main() -> int:
    argv = sys.argv[1:]

    def opt(name, default):
        return argv[argv.index(name) + 1] if name in argv else default

    scene = int(opt("--scene", "3"))
    bf = Path(opt("--brief-file", "plans/458-题面-s3-第二题.txt"))
    if not bf.is_absolute():
        bf = ROOT / bf
    sent_new = opt("--sent", "40 到 45 句")
    target = opt("--target", "1200")
    n = opt("--n", "120")
    tag = opt("--tag", "a_q4_s3_ch_s40")
    head = opt("--head", "v1")
    skel = opt("--skel", "conn1h")

    text = bf.read_text(encoding="utf-8").strip()
    if not text.startswith("写一段"):
        raise SystemExit("题干文件必须以「写一段」开头（它是 FILL 模式的 head+场景 全文）")
    print("题干 md5 = %s，%d 字" % (hashlib.md5(text.encode()).hexdigest()[:10], len(text)))

    if SENT_OLD not in G.FILL_HEAD:
        raise SystemExit("找不到句数句：%r" % SENT_OLD)
    if sent_new in G.FILL_HEAD:
        raise SystemExit("句数句已经是目标值，prompt 不会变")
    for attr in ("FILL_HEAD", "FILL_HEAD2"):
        setattr(G, attr, getattr(G, attr).replace(SENT_OLD, sent_new))
    if target != "1200":
        if LEN_OLD not in G.FILL_HEAD:
            raise SystemExit("找不到字数句：%r" % LEN_OLD)
        for attr in ("FILL_HEAD", "FILL_HEAD2"):
            setattr(G, attr, getattr(G, attr).replace(LEN_OLD, "全文约 %s 汉字" % target))
    # HEAD 是 import 时的别名，必段同步，否则 prompt_pair 用的还是旧 HEAD
    G.HEAD = G.FILL_HEAD2 if head == "v2" else G.FILL_HEAD
    assert sent_new in G.FILL_HEAD and sent_new in G.HEAD
    if target != "1200":
        assert ("全文约 %s 汉字" % target) in G.HEAD

    base_a, base_b = G.prompt_pair(scene, skel, EIGHT)
    if sent_new not in base_b:
        raise SystemExit("句数句没进到 prompt 里")
    G.brief = lambda sc: text
    a, b = G.prompt_pair(scene, skel, EIGHT)
    if a == base_a or b == base_b:
        raise SystemExit("题干注入后 prompt 没变")
    if sent_new not in b:
        raise SystemExit("题干注入后句数句丢了")
    print("prompt 已变（%d → %d 字），句数句 = %r" % (len(base_b), len(b), sent_new))

    if "--dry-run" in argv:
        print("【dry-run】骨架 prompt %d 字；正文 prompt %d 字，含 @@BEATS@@：%s"
              % (len(a), len(b), "@@BEATS@@" in b))
        print("句数片段：%r" % b[b.find("句", b.find(sent_new) - 60):b.find(sent_new) + 20])
        return 0

    A._lock_activity()                       # noqa: SLF001
    sys.argv = ["gen_pool_n19.py", "--tag", tag, "--skel", skel, "--fill", EIGHT,
                "--n", str(n), "--scenes", str(scene), "--head", head, "--workers", "2"]
    print("tag=%s n=%s scenes=%d skel=%s head=%s" % (tag, n, scene, skel, head))
    print("路由检查：%s" % __import__("program_r53").route())
    return G.main()


if __name__ == "__main__":
    raise SystemExit(main())
