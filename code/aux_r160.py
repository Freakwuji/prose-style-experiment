# -*- coding: utf-8 -*-
"""辅助侧 R160：细节「嵌入性」假设的真人内部检验。

R159 读判者理由：它反复说 A 段「细节被人物动作带出来、彼此咬合」，B 段「像在填设定表 / 设定说明」。
这与细节**密度**（§15）是不同的轴：密度问「有多少具体物」，嵌入性问「具体物是不是从动作与对话里长出来」。

指标（零成本）：把文本切成句，取含细节词（数字/单位/器械名）的句子，
其中「同时含动作动词」或「位于引号对话内」的占比 = embeddedness。
在刘慈欣语料内部按 embeddedness 取最高与最低各 3 个窗口（都是真人、同一作者），互相对打：
  - 嵌入性假设成立 ⇒ 高嵌入窗口在 B 位翻默认；
  - 不成立 ⇒ 打平或反向。
判者调用：AA 基线 6 段 × 1 = 6；配对 3 组 × 2 序 × 2 重复 = 12。
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
import program_r53 as P  # noqa: E402
from aux_detail_density import NUM, UNIT, INSTR, CJK  # noqa: E402

P.STORE = ROOT / "results" / "aux_r160.json"
H = P.FRAMES["H"]
CACHE = ROOT / "results" / "aux_r160_windows.json"
DETAIL = re.compile(NUM.pattern + "|" + UNIT.pattern + "|" + INSTR.pattern)
ACTION = re.compile(r"拧|拿|递|走|按|推|拉|抬|蹲|伸手|看|盯|喊|问|说|回|放|抓|摸|站|坐|转身|挥手|打开|关上|戴|脱")
QUOTE = re.compile(r"[“”「」\"]")


def embed_score(t: str) -> tuple[float, int]:
    sents = [s for s in re.split(r"[。！？\n]+", t) if s.strip()]
    tot = emb = 0
    for s in sents:
        if not DETAIL.search(s):
            continue
        tot += 1
        if ACTION.search(s) or QUOTE.search(s):
            emb += 1
    return (emb / tot if tot else float("nan")), tot


def pool() -> list[dict]:
    if CACHE.exists():
        return json.loads(CACHE.read_text(encoding="utf-8"))
    src = ROOT / "作品" / "刘慈欣小说全合集-50篇短中长.txt"
    text = src.read_text(encoding="utf-8", errors="replace")
    rows = []
    for para in re.split(r"\n+", text):
        if len(CJK.findall(para)) < 800:
            continue
        for i in range(0, len(para) - 800, 400):
            seg = para[i:i + 800]
            if len(CJK.findall(seg)) < 680:
                continue
            e, tot = embed_score(seg)
            if tot >= 6 and e == e:
                rows.append({"text": seg, "embed": e, "det_sents": tot})
    rows.sort(key=lambda x: -x["embed"])
    CACHE.write_text(json.dumps(rows, ensure_ascii=False, indent=1), encoding="utf-8")
    return rows


def main() -> None:
    rows = pool()
    hi, lo = rows[:3], rows[-3:][::-1]
    print(f"候选窗口 {len(rows)} 个。嵌入性最高 3 个：")
    for r in hi:
        print(f"  embed={r['embed']:.2f}（{r['det_sents']} 个含细节句）{r['text'][:30]}…")
    print("嵌入性最低 3 个：")
    for r in lo:
        print(f"  embed={r['embed']:.2f}（{r['det_sents']} 个）{r['text'][:30]}…")

    doc = P.load()
    for i in range(3):
        for side, t in (("hi", hi[i]["text"]), ("lo", lo[i]["text"])):
            k = f"w{i}|{side}"
            if P.get(doc, "AA_H160", k) is None:
                P.put(doc, "AA_H160", k, {"pick": P.letter(P.ask(f"{H}\n\n【A】\n{t}\n\n【B】\n{t}",
                                                                cap=512, effort="none"))})
    ps = [v["pick"] for v in doc["data"].get("AA_H160", {}).values() if isinstance(v, dict)]
    print(f"\nAA 基线：A={ps.count('A')}/{len(ps)} = {ps.count('A') / max(len(ps), 1):.0%}")

    pairs = []
    for i in range(3):
        for rep in range(2):
            pairs.append((f"w{i}|r{rep}", hi[i]["text"], lo[i]["text"]))   # 左臂=高嵌入
    P.run(doc, "R160C", pairs, {"H": H}, "deepseek-flash", "左臂=高嵌入窗口")
    rows2 = {k: v for k, v in doc["data"].get("R160C", {}).items() if isinstance(v, dict)}
    ab = [v for v in rows2.values() if v.get("left_is_A") and v.get("pick") in ("A", "B")]
    ba = [v for v in rows2.values() if not v.get("left_is_A") and v.get("pick") in ("A", "B")]
    fh = sum(1 for v in ba if v["pick"] == "B")
    fl = sum(1 for v in ab if v["pick"] == "B")
    print(f"\n【关键读数】高嵌入在 B 位翻默认 {fh}/{len(ba)}；低嵌入在 B 位翻默认 {fl}/{len(ab)}")


if __name__ == "__main__":
    main()
