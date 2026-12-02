# -*- coding: utf-8 -*-
"""r26 N4 样本的**可机检约束**清单（人评前先过一遍，省得把违规样本送进去）。

只检查 N4 prompt 里能机检的那几条；文风好坏不在这里判。
用法：python code/check_r26.py            # 检查 results/samples_r26/*.txt
      python code/check_r26.py s1n4.txt   # 只查某份
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SAMPLES = ROOT / "results" / "samples_r26"
# 臂：默认 N4（每段收口）；R26_ARM=n4c 走「约三分之一段收口」的口径。
import os as _os
ARM = (_os.environ.get("R26_ARM") or "").strip().lower()

CJK = re.compile(r"[\u4e00-\u9fff]")
BANNED = ["灯光", "光柱", "灯光", "影子", "灰尘", "嗡鸣", "风扇", "闪烁", "忽明忽暗",
          "灯", "光", "影", "尘", "灰"]
CALQUE = re.compile(r"得(?:像|跟|仿佛)")
DE_OK = re.compile(r"(觉得|记得|值得|得到|得意)")
NOTX = re.compile(r"不是[^。！？]{0,12}[，,][^。！？]{0,8}是")
BA = re.compile(r"把")
NUMVAL = re.compile(r"[0-9０-９一二三四五六七八九十百千万亿]+(?:米|厘米|毫米|年|天|小时|分钟|秒|度|吨|公斤|升|倍|%|％)")
SCENE = re.compile(r"(灯|光|影|尘|声|响|静|暗|亮)")


def n_cjk(t: str) -> int:
    return len(CJK.findall(t))


def sentences(t: str) -> list[str]:
    """断句口径（2026-12-02 修订）：
    1. 一句引语的内部标点不断句（“两句话。第二句。”算一句）；
    2. 引语以句末标点收尾时，收尾引号之后**是**句界——「“四篇。”曹工摇头。」是两句，
       不是一句。这条很关键：不这么切，段末的引号会把下一句叙述吞进来，段末必然超 8 字。
    """
    spans: list[str] = []

    def _hide(m: re.Match) -> str:
        raw = m.group(0)
        inner_punct = (raw[:-1].replace("。", "\x01").replace("！", "\x02")
                                 .replace("？", "\x03").replace("…", "\x04"))
        spans.append(inner_punct + raw[-1])
        ends = raw[-2] in "。！？…" if len(raw) > 1 else False
        return f"\x00{len(spans) - 1}\x00" + ("\x05" if ends else "")

    masked = re.sub(r"[“「][^”」]*[”」]", _hide, t).replace("\n", "")
    out: list[str] = []
    for chunk in masked.split("\x05"):
        buf = ""
        i = 0
        while i < len(chunk):
            ch = chunk[i]
            buf += ch
            if ch in "。！？…":
                j = i + 1
                while j < len(chunk) and chunk[j] in "”」":
                    buf += chunk[j]
                    j += 1
                out.append(buf)
                buf = ""
                i = j
                continue
            i += 1
        if buf:
            out.append(buf)
    res = []
    for s in out:
        for i, sp in enumerate(spans):
            s = s.replace(f"\x00{i}\x00", sp)
        s = (s.replace("\x01", "。").replace("\x02", "！")
              .replace("\x03", "？").replace("\x04", "…")).strip()
        if s:
            res.append(s)
    return res


def check(path: Path) -> list[str]:
    raw = path.read_text(encoding="utf-8-sig")
    body = raw.strip()
    paras = [p.strip() for p in re.split(r"\n\s*\n", body) if p.strip()]
    # 逐段断句再拼起来：整篇断句会让「段末的引号」与「下段开头的叙述」粘成一句
    sents = [s for p in paras for s in sentences(p)]
    bad: list[str] = []

    n = n_cjk(body)
    if not 800 <= n <= 1400:
        bad.append(f"汉字数 {n}（要 800–1400）")
    if not 9 <= len(paras) <= 11:
        bad.append(f"自然段 {len(paras)}（要 9–11）")
    if not 25 <= len(sents) <= 30:
        bad.append(f"句数 {len(sents)}（要 25–30）")

    pf = [sentences(p)[-1] for p in paras if sentences(p)]
    if ARM == "n4c":
        # N4c 臂：段末 ≤8 字的才算「收口句」，不占普通短句名额；
        # 其余段落的末句是普通句，照常计入短句统计（这是该臂与 N4 的唯一差别）。
        closings = [i + 1 for i, s in enumerate(pf) if n_cjk(s) <= 8]
        finals = [s for s in pf if n_cjk(s) <= 8]
    else:
        closings = []
        finals = pf
    body_sents = [s for s in sents if s not in finals]
    short6 = [s for s in body_sents if n_cjk(s) <= 6]
    short9 = [s for s in body_sents if n_cjk(s) <= 9]
    long40 = [s for s in sents if n_cjk(s) >= 40]
    long60 = [s for s in sents if n_cjk(s) >= 60]
    # 注意：N4 prompt 自相矛盾——「每段末句 ≤8 字」必然产出 9–11 个短句，
    # 与「≤9 字短句 4 个左右」冲突。段末句单独算，不占「短句」名额。
    fin_short6 = [s for s in finals if n_cjk(s) <= 6]
    if len(short6) > 5:
        bad.append(f"≤6 字短句 {len(short6)} 个（段末句不计，要 ≤5）")
    if not 3 <= len(short9) <= 6:
        bad.append(f"≤9 字短句 {len(short9)} 个（段末句不计，要 4 左右）：{short9}")
    if len(fin_short6) > 5:
        bad.append(f"段末句里 ≤6 字的 {len(fin_short6)} 个（要 ≤5，否则总短句超限）")
    if not 4 <= len(long40) <= 8:
        bad.append(f"≥40 字长句 {len(long40)} 个（要 5 左右）")
    if len(long60) < 4:
        bad.append(f"≥60 字长句 {len(long60)} 个（要 ~6）")

    q = sum(n_cjk(m) for m in re.findall(r"[「“][^」”]*[」”]", body))
    ratio = q / max(1, n)
    if not 0.10 <= ratio <= 0.20:
        bad.append(f"引号内汉字占比 {ratio:.1%}（要 12–18%）")

    for w in BANNED:
        if w in body:
            bad.append(f"禁用词「{w}」出现 {body.count(w)} 次")

    de = [m for m in re.finditer(r".{0,4}得.{0,4}", body)]
    bad_de = [m.group(0) for m in de if not DE_OK.search(m.group(0))]
    if bad_de:
        bad.append(f"「得」字用法 {len(bad_de)} 处可疑：{bad_de[:4]}")

    if CALQUE.search(body):
        bad.append("出现「得(像/跟/仿佛)」翻译腔")
    if NOTX.search(body):
        bad.append("出现「不是……，是……」句式")
    if BA.search(body) and len(BA.findall(body)) > 3:
        bad.append(f"「把」字句 {len(BA.findall(body))} 处（要 ≤3）")
    if re.search(r"的(?:那|这)", body):
        bad.append("出现「的+那/这」结构")

    vals = NUMVAL.findall(body)
    if len(vals) > 4:
        bad.append(f"量值 {len(vals)} 处（{vals}，要集中在一处）")

    for i, p in enumerate(paras, 1):
        ps = sentences(p)
        if not ps:
            continue
        last = ps[-1]
        if ARM == "n4c":
            # N4c 臂：只有约三分之一的段落要求收口（≤8 字且是动作/对白），
            # 其余段落随意收尾（可景物、可意象、可判断句）——这是该臂与 N4 的唯一差别。
            if i in closings:
                if SCENE.search(last) and not last.endswith(("」", "”")):
                    bad.append(f"第 {i} 段是收口段，末句不许像景物/判断：{last}")
        else:
            if n_cjk(last) > 8:
                bad.append(f"第 {i} 段末句 {n_cjk(last)} 字（要 ≤8）：{last}")
            if SCENE.search(last) and not last.endswith(("」", "”")):
                bad.append(f"第 {i} 段末句像景物/判断：{last}")
        if n_cjk(p) > 220:
            bad.append(f"第 {i} 段 {n_cjk(p)} 字（要 ≤220）")

    if ARM == "n4c":
        n = len([p for p in paras if sentences(p)])
        lo, hi = max(2, round(n * 0.2)), max(3, round(n * 0.55))
        if not lo <= len(closings) <= hi:
            bad.append(f"收口段 {len(closings)} 个（{closings}，约三分之一，要 {lo}–{hi}）")

    # 顶针：上句末二字是否出现在下句前四字里
    for a, b in zip(sents, sents[1:]):
        tail = a[-2:]
        if len(tail) == 2 and tail in b[:4]:
            bad.append(f"顶针：「…{tail}」→「{b[:6]}…」")
    return bad


def main() -> int:
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:                                    # noqa: BLE001
        pass
    # 目录可用环境变量 R26_DIR 覆盖（r31 N4L 臂等独立臂各自一批）；
    # 参数可以是文件名，也可以是相对该目录的路径。
    import os
    base = Path(os.environ["R26_DIR"]) if os.environ.get("R26_DIR") else SAMPLES
    files = ([base / sys.argv[1]] if len(sys.argv) > 1
             else sorted(list(base.glob("*.txt")) + list(base.glob("*.md"))))
    npass = 0
    for f in files:
        if not f.exists():
            print(f"!! 缺 {f.name}")
            continue
        bad = check(f)
        body = f.read_text(encoding="utf-8-sig")
        head = (f"{f.name}: {n_cjk(body)} 汉字 / {len(sentences(body))} 句 / "
                f"{len([p for p in re.split(chr(10) + chr(10), body.strip()) if p.strip()])} 段")
        if bad:
            print(f"✗ {head}")
            for b in bad:
                print(f"    - {b}")
        else:
            npass += 1
            print(f"✓ {head}")
    print(f"\n通过 {npass}/{len(files)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
