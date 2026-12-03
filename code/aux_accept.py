# -*- coding: utf-8 -*-
"""辅助侧 R192：把「L 帧分辨率阈值」做成可执行的验收规程（EXPERIMENT → TOOL）。

依据本会话已测结论：
  · L 帧是段落质量排序器，分辨率约 2 分（10 分制，R166 绝对分尺度）；缺口 <2 分时必零翻（§36）。
  · 判读口径：配对结果必须报 @A / @B（翻默认）/ 合计；零翻默认 = 无信息 ≠ 相当（§27.5、§33.3）。
  · H 帧禁止用于「像不像人写」的判断（方向与人评相反，§27.9、§38）。
  · 缺陷闸门 A>2.5、Dc>3 仅作硬异常拦截，不是质量分（§28）。
  · 【R194 新增】绝对分本身在「中间质量」文本上有 ±1 的请求级噪声（s3 六次得 6,7,7,5,5,5，极差 2），
    而「明显好」的文本极稳（s1 六次全 9，极差 0）。因此缺口判定不能只看均值，必须看两篇的分数区间：
    区间重叠 ⇒ 不确定，直接人评。

用法：
  python -X utf8 code/aux_accept.py <文本A> <文本B> [--reps 3] [--gap 2.0]

流程（默认 8 + 6 = 14 次判者调用）：
  1) 绝对 L 打分：每篇 reps 次取均值；
  2) 缺口 = |均分A - 均分B|；若 < gap 阈值 → 直接判「分辨率不足，请人评」，**不花配对调用的钱**；
  3) 否则 L 帧成对比较：2 序 × 3 重复 = 6 次，报 @A / @B / 合计；
  4) 两篇都过缺陷闸门检查，任一触发即输出硬异常提示。
"""
from __future__ import annotations

import argparse
import hashlib
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
import program_r53 as P  # noqa: E402
from aux_defects import detect  # noqa: E402

Q_ABS = "下面是一段中文小说片段。请打分：它有多像刘慈欣已发表作品的文风？0 到 10 分，只回答一个整数。"
L = P.FRAMES["L"]
GATE = {"A": 2.5, "Dc": 3.0}


def parse_int(t: str):
    m = re.search(r"(?:^|[^\d])(10|[0-9])(?![\d])", t or "")
    return int(m.group(1)) if m else None


def abs_vals(doc, key: str, text: str, reps: int) -> list[int]:
    vals = []
    for i in range(reps):
        k = f"{key}|abs|{i}"
        if P.get(doc, "ABS", k) is None:
            raw = P.ask(f"{Q_ABS}\n\n{text}", cap=600, effort="none")
            P.put(doc, "ABS", k, {"raw": raw, "v": parse_int(raw)})
        v = P.get(doc, "ABS", k).get("v")
        if isinstance(v, int):
            vals.append(v)
    return vals


def abs_score(doc, key: str, text: str, reps: int) -> float | None:
    vals = abs_vals(doc, key, text, reps)
    return sum(vals) / len(vals) if vals else None


def gate_of(text: str) -> dict:
    r = detect(text)
    d = {k: r["n"][k] * 1000 / max(r["hanzi"], 1) for k in GATE}
    return {"dens": d, "fired": [k for k in GATE if d[k] > GATE[k]]}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("a")
    ap.add_argument("b")
    ap.add_argument("--reps", type=int, default=4)
    ap.add_argument("--gap", type=float, default=2.0)
    args = ap.parse_args()

    ta = Path(args.a).read_text(encoding="utf-8")
    tb = Path(args.b).read_text(encoding="utf-8")
    tag = hashlib.sha1((args.a + "|" + args.b).encode()).hexdigest()[:8]
    P.STORE = ROOT / "results" / "aux_accept" / f"{tag}.json"
    P.STORE.parent.mkdir(parents=True, exist_ok=True)
    doc = P.load()

    print("=" * 68)
    print("【发现】H 帧禁止用于「像不像人写」的判断（方向与人评相反：§27.9/§38）")
    print("=" * 68)

    va, vb = abs_vals(doc, "A", ta, args.reps), abs_vals(doc, "B", tb, args.reps)
    if not va or not vb:
        print("❌ 绝对打分解析失败，终止。")
        return
    sa, sb = sum(va) / len(va), sum(vb) / len(vb)
    gap = abs(sa - sb)
    ra, rb = max(va) - min(va), max(vb) - min(vb)
    hi_a = sa > sb
    top = (min(va), max(va)) if hi_a else (min(vb), max(vb))
    low = (min(vb), max(vb)) if hi_a else (min(va), max(va))
    print(f"\n① 绝对 L 打分（各 {args.reps} 次）：")
    print(f"   A = {sa:.2f} {sorted(va)} 极差 {ra}")
    print(f"   B = {sb:.2f} {sorted(vb)} 极差 {rb}")
    print(f"   缺口 {gap:.2f}")

    if gap < args.gap:
        print(f"② 缺口 {gap:.2f} < 阈值 {args.gap} ⇒ **分辨率不足**：L 帧在此缺口上必给零翻（§36），")
        print("   不做成对比较（省下配对调用）。结论：**无法用 L 帧判定这两篇，请人评。**")
        return

    overlap = top[0] <= low[1]
    print(f"② 区间检验：高分组 {top} 与低分组 {low} {'**重叠**' if overlap else '不重叠'}")
    if overlap:
        print("   ⇒ **边界不确定**（R194：中间质量文本的绝对分极差可达 2），")
        print("   缺口可能被噪声造出。不做成对比较，结论：**请人评**。")
        return
    print(f"   缺口 {gap:.2f} ≥ 阈值 {args.gap} 且区间不重叠 ⇒ 进入成对比较")

    pairs = [(f"p|r{rep}", ta, tb) for rep in range(3)]
    P.run(doc, "ACC", pairs, {"L": L}, "deepseek-flash", "左臂=A 文本")
    rows = {k: v for k, v in doc["data"].get("ACC", {}).items() if isinstance(v, dict)}
    x = [v for v in rows.values() if v.get("left_is_A") and v.get("pick") in ("A", "B")]
    y = [v for v in rows.values() if not v.get("left_is_A") and v.get("pick") in ("A", "B")]
    wa, wb = sum(1 for v in x if v["pick"] == "A"), sum(1 for v in y if v["pick"] == "B")
    n = len(x) + len(y)
    print(f"\n③ 成对比较（L 帧，{n} 次）：A 文本 @A {wa}/{len(x)}、@B(翻默认) {wb}/{len(y)} ⇒ 合计 {wa + wb}/{n}")

    if wb == 0:
        verdict = "**无信息**（零翻默认 = 默认锁定，不得读作「两者相当」）⇒ 请人评"
    elif wa == 0:
        verdict = "**无信息**（A 文本在 A 位全败 = 位置锁定）⇒ 请人评"
    elif wa + wb >= n - 1:
        verdict = f"**有内容偏好**：{'A' if wa + wb > n / 2 and wa >= wb else 'B'} 文本质量更高（两侧一致）"
    else:
        verdict = f"**有内容偏好但未达一致**（{wa + wb}/{n}），倾向 {'A' if wa >= wb else 'B'}"
    print(f"④ 判定：{verdict}")

    ga, gb = gate_of(ta), gate_of(tb)
    for nm, g in (("A", ga), ("B", gb)):
        s = "、".join(f"{k}={g['dens'][k]:.2f}" for k in GATE)
        flag = f"⛔ 触发 {g['fired']}（硬异常拦截，不是质量分）" if g["fired"] else "✅ 过闸门"
        print(f"⑤ 缺陷闸门 {nm}：{s} → {flag}")
    print(f"\n（结果存于 results/aux_accept/{tag}.json）")


if __name__ == "__main__":
    main()
