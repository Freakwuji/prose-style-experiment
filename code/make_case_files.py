# -*- coding: utf-8 -*-
"""生成两根轴的正/负对照用例（零生成，纯自造文本）。

产物：
  evals/cases/sentlen_cv.json     —— 句长 CV 的已知答案用例（等长/交替/渐增/单句/省略号切句）
  evals/cases/anadiplosis.json    —— 顶针的 20 条已知答案对照（真顶针 / 非顶针 / 检测器盲区 / 跨句）

设计纪律（`paper-pipeline` measurement-validation §四⑥）：
  任何验证脚本必须先用**已知答案**的用例跑一遍，并写明「它实际在测什么」。
  因此本文件把「正确检测器应返回什么」写成 `expected`，而不是「当前检测器返回了什么」；
  当前检测器的输出另存 `current` 字段**仅供参考**，不得用来反推期望值。

句长 CV 用例的期望值来自**声明的句长向量**（`declared_lengths`），与检测器无关：
  expected_cv = pstdev(declared_lengths) / mean(declared_lengths)
脚本会断言 `metrics.sentences()` 切出来的长度**恰好等于**声明向量——断言失败立刻报错，
说明用例构造本身错了（不是指标错了）。这是唯一允许的"自证"环节。

用法：python code/make_case_files.py
"""
from __future__ import annotations

import json
import statistics as st
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from metrics import n_chars, sentences                # noqa: E402
from repetition_probe import anadiplosis               # noqa: E402
from batch import wide_anad                            # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "evals" / "cases"

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass


def cv(xs):
    xs = [x for x in xs if x > 0]
    if len(xs) < 2:
        return None
    m = st.mean(xs)
    return st.pstdev(xs) / m if m else None


def sent_text(han_lengths, fill="甲"):
    """按声明造文本：每句 = 指定**汉字数** + 「。」（句号也计入 n_chars，故实际句长 = 汉字数 + 1）。"""
    return "".join(fill * n + "。" for n in han_lengths)


SENT_CASES = [
    {
        "id": "cv-01",
        "name": "等长十句",
        "group": "已知答案",
        "han_lengths": [10] * 10,
        "note": "十句等长（10 汉字 + 句号 = 11 字）→ 总体标准差为 0 → CV 恰为 0。检测器若报非 0，说明它在按段/按行而不是按句统计。",
    },
    {
        "id": "cv-02",
        "name": "长短交替 5/25",
        "group": "已知答案",
        "han_lengths": [5, 25] * 5,
        "note": "半数为短句半数为长句，句长 6/26，均值 16、总体 SD 10 → CV 0.625。这是「等频交替」的参照点。",
    },
    {
        "id": "cv-03",
        "name": "等差渐增 4→28",
        "group": "已知答案",
        "han_lengths": [4, 8, 12, 16, 20, 24, 28],
        "note": "七句等差，句长 5/9/13/17/21/25/29，均值 17、总体 SD 8 → CV 0.4706。用于检验 CV 是否随「趋势」而非「离散」上升。",
    },
    {
        "id": "cv-04",
        "name": "单句",
        "group": "边界",
        "han_lengths": [11],
        "note": "只有一句 → 无离散可言，必须返回 NaN / null，不得返回 0（0 会被读成「完美均匀」）。",
    },
    {
        "id": "cv-05",
        "name": "两句等长",
        "group": "边界",
        "han_lengths": [11, 11],
        "note": "n=2 且相等 → 0。与 cv-04 对照，检验「n<2 返回 NaN」是否被执行。",
    },
    {
        "id": "cv-06",
        "name": "两句悬殊",
        "group": "已知答案",
        "han_lengths": [5, 25],
        "note": "只有两句时的极端离散，CV 与 cv-02 相同——说明 CV 对「句数」不敏感、只对「相对离散」敏感。这是判据的已知弱点：n=2 也能造出 0.625。",
    },
    {
        "id": "cv-07",
        "name": "混杂字符（数字/拉丁/句点）",
        "group": "预处理不变性",
        "text": "第3号舱的读数2.7米没人动过。他点了下头。屏幕上十二个绿点在缓慢地向右漂移然后停住。",
        "expected_lengths": [16, 6, 21],
        "note": "数字、拉丁字母、小数点都计入 n_chars（只去空白）。若检测器先过滤非汉字，切出的句长会与声明不符。",
    },
    {
        "id": "cv-08",
        "name": "省略号切句",
        "group": "预处理不变性",
        "text": "他停下来……",
        "expected_lengths": [5, 1],
        "note": "SENT_SPLIT 在「…」后切句，于是「……」会切出一个只有 1 个字符的句子。这条用例把「省略号算不算句边界」这个隐含约定暴露出来。",
    },
]


def build_sent_cases() -> list:
    out = []
    for c in SENT_CASES:
        if "text" in c:
            text = c["text"]
            want = c["expected_lengths"]
        else:
            text = sent_text(c["han_lengths"])
            want = [n + 1 for n in c["han_lengths"]]   # 每句尾部有一个句号
        got = [n_chars(s) for s in sentences(text)]
        if got != want:
            raise SystemExit(
                f"[构造错误] {c['id']} 切句结果 {got} != 声明 {want}；"
                f"修正文本或声明，不要改期望值。"
            )
        exp = cv(want)
        out.append({
            "id": c["id"],
            "name": c["name"],
            "group": c["group"],
            "text": text,
            "expected_lengths": want,
            "expected_cv": None if exp is None else round(exp, 6),
            "current_cv": None if cv(got) is None else round(cv(got), 6),
            "note": c["note"],
        })
    return out


# ------------------------------------------------------------------ 顶针
# expected_* 是「正确检测器应当返回什么」，按各口径的定义逐条推演：
#   窄（anadiplo）：上一分句末字 ∈ 下一分句**前 2 字**的实字集合
#   宽（wide_anad, span=4）：上一分句末字 ∈ 下一分句**前 4 字**的实字集合
#   实字集合 = 汉字中扣掉 STOP 表（的了是在有和就不都一个上也很到说要去你会着没有看好这那么什么自己因为所以但是如果可是而且然后已经还再又才只最更被把给让对从向）
ANAD_CASES = [
    # ---- G1 真顶针，按定义应命中
    {"id": "an-01", "group": "真顶针", "text": "他推开舱门，门外一片黑。", "expected_narrow": 1, "expected_wide": 1,
     "note": "末字「门」在下句首字。最基础的一例。"},
    {"id": "an-02", "group": "真顶针", "text": "地面裂开一道缝，缝里往外冒白气。", "expected_narrow": 1, "expected_wide": 1,
     "note": "「缝」在首字。"},
    {"id": "an-03", "group": "真顶针", "text": "他把表盘拧到底，底下的齿轮停住。", "expected_narrow": 1, "expected_wide": 1,
     "note": "「底」在首字，后随「下」（下不是实字？在 STOP 表里没有单独的「下」，故算实字）。"},
    {"id": "an-04", "group": "真顶针", "text": "所有人都停下手，手上的活计摊着。", "expected_narrow": 1, "expected_wide": 1,
     "note": "「手」在首字；前句含「所/有/人」多个干扰字。"},
    {"id": "an-05", "group": "真顶针·第2字", "text": "他抱起那台旧仪器，仪器很沉。", "expected_narrow": 1, "expected_wide": 1,
     "note": "「器」落在下句**第 2 字**。窄口径若只数首字会漏，本用例专门卡这个。"},
    {"id": "an-06", "group": "真顶针", "text": "风从窗口灌进来，进来的时候带着沙子。", "expected_narrow": 1, "expected_wide": 1,
     "note": "「来」在首字，且下句第 2 字同为「来」。"},
    {"id": "an-07", "group": "真顶针", "text": "数据流在屏上散开，开成一圈圈波纹。", "expected_narrow": 1, "expected_wide": 1,
     "note": "「开」在首字；前句有「在/上」等 STOP 字干扰。"},
    {"id": "an-08", "group": "真顶针", "text": "信号断了三次，次次都在同一段。", "expected_narrow": 1, "expected_wide": 1,
     "note": "「次」在首字且叠用。"},

    # ---- G2 非顶针，按定义不应命中
    {"id": "an-09", "group": "非顶针", "text": "他推开舱门，远处一片黑。", "expected_narrow": 0, "expected_wide": 0,
     "note": "与 an-01 只差后半句：把「门」换成「远」，用于验证检测器不是在数「有逗号就加一」。"},
    {"id": "an-10", "group": "非顶针", "text": "数据在屏上散开，一圈圈波纹涌出来。", "expected_narrow": 0, "expected_wide": 0,
     "note": "「开」与「一圈」无关。"},
    {"id": "an-11", "group": "非顶针", "text": "他抱起旧仪器，那东西沉得很。", "expected_narrow": 0, "expected_wide": 0,
     "note": "「器」不在下句前 2 字。与 an-05 配对。"},
    {"id": "an-12", "group": "非顶针", "text": "风从窗口灌进来，沙子在窗台上积了一层。", "expected_narrow": 0, "expected_wide": 0,
     "note": "「来」不在下句前 4 字。与 an-06 配对。"},
    {"id": "an-13", "group": "非顶针", "text": "灯是亮的，屋子却冷得像没人住。", "expected_narrow": 0, "expected_wide": 0,
     "note": "末字「的」是 STOP 字，同时下句首字「屋」不同——两条理由都不该命中。"},

    # ---- G3 检测器结构性盲区（我的判断是「应算顶针」，当前实现会漏）
    {"id": "an-14", "group": "盲区·STOP末字", "text": "他来了，来了就不肯走。", "expected_narrow": 1, "expected_wide": 1,
     "note": "「了」在 STOP 表里，`content()` 会把它从两侧都滤掉 → 当前实现必漏。这是**符号层与功能层脱节**的标准案例。"},
    {"id": "an-15", "group": "盲区·STOP末字", "text": "这是他的，他的东西谁也别动。", "expected_narrow": 1, "expected_wide": 1,
     "note": "「的」同上。这类顶针在中文里极为常见，若系统性漏检，「人类全 0」这个对照结论就有偏。"},
    {"id": "an-16", "group": "盲区·超出span", "text": "船靠了岸，远远看见岸边的灯。", "expected_narrow": 0, "expected_wide": 0,
     "note": "「岸」落在下句**第 5 字**，两个口径按定义都不算。但语义上是顶针 → R3 必须决定：是改口径，还是承认漏检。"},
    {"id": "an-17", "group": "窄口径漏/宽口径命中", "text": "他不肯走，那也不走了。", "expected_narrow": 0, "expected_wide": 1,
     "note": "「走」落在下句第 4 字（前 3 字「那也不」全是 STOP）→ 窄漏宽中。这条是两口径差异的**正面证据**，也是「2 字/4 字结论翻转」的微观机制。"},
    {"id": "an-18", "group": "盲区·STOP末字", "text": "他抬头看，看的那一眼很长。", "expected_narrow": 1, "expected_wide": 1,
     "note": "「看」在 STOP 表里（「看好」），且下句前 2 字「看的」被滤成空 → 当前实现必漏。"},
    {"id": "an-19", "group": "盲区·STOP末字", "text": "雪停了，停了以后天更冷。", "expected_narrow": 1, "expected_wide": 1,
     "note": "「了」同上；下句前 4 字里「以/后」也在 STOP 表里，只剩「停」。"},

    # ---- G4 跨句/跨段
    {"id": "an-20", "group": "跨句", "text": "风从窗口灌进来。\n来的时候带着沙子。", "expected_narrow": 0, "expected_wide": 0,
     "note": "两个**句子**之间而不是分句之间的重复。按现行定义不计，但读者会读成顶针（an-12 的跨句版）。"
             "若不把这条单列，跨句重复永远进不了任何口径。"},
]


def build_anad_cases() -> list:
    out = []
    for c in ANAD_CASES:
        n_hit = anadiplosis(c["text"])
        w_rate, w_nb = wide_anad(c["text"])
        out.append({
            "id": c["id"],
            "group": c["group"],
            "text": c["text"],
            "expected_narrow": c["expected_narrow"],
            "expected_wide": c["expected_wide"],
            "current_narrow": n_hit,
            "current_wide": round(w_rate * w_nb, 6) if w_nb else 0,
            "current_wide_rate": round(w_rate, 6),
            "current_boundaries": w_nb,
            "note": c["note"],
        })
    return out


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    sc = build_sent_cases()
    ac = build_anad_cases()

    (OUT / "sentlen_cv.json").write_text(json.dumps({
        "axis": "句长CV",
        "definition": "pstdev(句长)/mean(句长)，句由 metrics.sentences 切分，句长 = n_chars（去空白，含标点）",
        "why": "第 12/32–34 条的核心轴；plans/12 §4.2⑥ 记「无合成用例」——本文件即该用例集",
        "n": len(sc),
        "cases": sc,
    }, ensure_ascii=False, indent=1), encoding="utf-8")

    agree_n = sum(1 for c in ac if c["current_narrow"] == c["expected_narrow"])
    agree_w = sum(1 for c in ac if abs(c["current_wide"] - c["expected_wide"]) < 1e-9)
    (OUT / "anadiplosis.json").write_text(json.dumps({
        "axis": "顶针（窄 anadiplosis / 宽 wide_anad span=4）",
        "why": "plans/12 §4.3⑥ 记「建议人工构造 20 条已知对照」——本文件即该对照集",
        "n": len(ac),
        "agreement": {"narrow": f"{agree_n}/{len(ac)}", "wide": f"{agree_w}/{len(ac)}"},
        "cases": ac,
    }, ensure_ascii=False, indent=1), encoding="utf-8")

    print(f"句长 CV 用例 {len(sc)} 条 → evals/cases/sentlen_cv.json（全部通过构造断言）")
    print(f"顶针用例 {len(ac)} 条 → evals/cases/anadiplosis.json")
    print(f"  当前检测器与我的期望一致率：窄 {agree_n}/{len(ac)}，宽 {agree_w}/{len(ac)}")
    for c in ac:
        mark = "" if (c["current_narrow"] == c["expected_narrow"]
                      and abs(c["current_wide"] - c["expected_wide"]) < 1e-9) else "  <-- 不一致"
        print(f"  {c['id']} {c['group']:<16} 窄 {c['current_narrow']}/{c['expected_narrow']}"
              f"  宽 {c['current_wide']}/{c['expected_wide']}{mark}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
