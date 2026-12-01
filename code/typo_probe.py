# -*- coding: utf-8 -*-
"""OCR 讹误探针：用参照语料当作语言模型，量每段文字的「不通顺度」。

上一版盲测包被打穿的一大原因是：真品段来自纸质书扫描，带 OCR 讹误；
AI 段干净。于是「哪段有错字」就等于答案，与文风无关。

要修这个漏，先得有一把客观的尺子，否则改完不知道有没有修好。

方法：用参照池 20 篇（约 108 万字）统计**汉字二元组**的词表与频次。
对任意文本，算「不在参照词表里的二元组」占比 = 未登录二元组率（UBR）。
OCR 讹误会造出大量语料中从未出现的搭配（「院土」「观侧数据」「不不约而同」），
所以 UBR 高 = 更像有讹误。这是一个代理，不是判据，但它能比较两组的相对清洁度。

用法：
  python typo_probe.py probe <文件或目录>     # 逐段 UBR
  python typo_probe.py balance <目录A> <目录B>  # 两组 UBR 分布对照
"""
import json
import re
import statistics as st
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(r"D:\My World\Study\项目\文风")
sys.path.insert(0, str(ROOT / "code"))

import corpus_pools as cp                                   # noqa: E402
from split_liucixin import SRC, split_works                  # noqa: E402
from metrics import n_chars, paragraphs                      # noqa: E402

RES = ROOT / "results"
CACHE = RES / "bigram_model.json"
HAN = re.compile(r"[\u4e00-\u9fff]")


def build_model(min_count: int = 2):
    """从参照池建汉字二元组词表。缓存到 results/，避免每次重算。"""
    if CACHE.exists():
        d = json.loads(CACHE.read_text(encoding="utf-8"))
        return set(d["attested"]), d["n_chars"]
    pools = json.loads((RES / "corpus_pools.json").read_text(encoding="utf-8"))["pools"]
    _, works, _ = split_works(SRC.read_text(encoding="utf-8-sig", errors="replace"))
    by = {w["num"]: w for w in works}
    c = Counter()
    total = 0
    for n in pools["reference"]["nums"]:
        body, _ = cp.clean(by[n]["body"], n)
        s = "".join(HAN.findall(body))
        total += len(s)
        c.update(s[i:i + 2] for i in range(len(s) - 1))
    attested = {k for k, v in c.items() if v >= min_count}
    CACHE.write_text(json.dumps({"attested": sorted(attested), "n_chars": total},
                                ensure_ascii=False), encoding="utf-8")
    return attested, total


def ubr(text: str, attested: set) -> tuple:
    """未登录二元组率 + 段内汉字数。"""
    s = "".join(HAN.findall(text))
    if len(s) < 3:
        return 0.0, len(s)
    grams = [s[i:i + 2] for i in range(len(s) - 1)]
    miss = sum(1 for g in grams if g not in attested)
    return miss / len(grams), len(s)


def files_of(p) -> list:
    p = Path(p)
    if p.is_dir():
        return sorted(x for x in p.glob("*.md") if not x.name.startswith("_"))
    return [p]


def main() -> int:
    attested, total = build_model()
    print(f"参照词表：{len(attested)} 个汉字二元组（出现 ≥2 次），基于 {total} 字\n")

    mode = sys.argv[1] if len(sys.argv) > 1 else "probe"
    if mode == "probe":
        targets = sys.argv[2:] or [str(RES / "samples_bon")]
        for t in targets:
            fs = files_of(t)
            if not fs:
                print(f"{t}: 无文件")
                continue
            vals = []
            for f in fs:
                txt = f.read_text(encoding="utf-8", errors="replace")
                u, n = ubr(txt, attested)
                vals.append(u)
            print(f"{t}: n={len(fs)}  UBR 均值 {sum(vals)/len(vals):.4f}  "
                  f"中位 {st.median(vals):.4f}  范围 {min(vals):.4f}–{max(vals):.4f}")
        return 0

    if mode == "balance":
        a, b = sys.argv[2], sys.argv[3]
        for name, p in (("组A", a), ("组B", b)):
            fs = files_of(p)
            vals = [ubr(f.read_text(encoding="utf-8", errors="replace"), attested)[0] for f in fs]
            print(f"{name} ({Path(p).name}): n={len(fs)}  UBR 均值 {sum(vals)/len(vals):.4f}  "
                  f"中位 {st.median(vals):.4f}")
        return 0

    print(__doc__)
    return 1


if __name__ == "__main__":
    sys.exit(main())
