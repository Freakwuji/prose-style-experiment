# -*- coding: utf-8 -*-
"""辅助侧 R196：验收规程 v2——直接跑配对，跳过噪声大的绝对分前置筛。

依据（本会话已测）：
  · 配对判定**零方差**：有信号案例 4/4 区块全 6/6（R195）；零翻案例 2/2 区块全零翻（R195b）。
  · 绝对分在中间质量文本上**极不稳**：s3 六次 6,7,7,5,5,5（极差 2），跨会话覆盖 5.0–7.0（R194）。
  · ⇒ 用绝对分估缺口会给规程引入它本来没有的误差；而配对本身会通过「零翻」自报无信息。

v2 流程（默认 8 次调用，2 序 × 4 重复）：
  ① 直接 L 帧成对比较，左臂 A 文本、右臂 B 文本，正反各 4 次；
  ② 报 @A / @B(翻默认) / 合计；
  ③ 判定：@B==0 或 @A==0 ⇒ 无信息（默认锁定，≠ 相当）；两侧>0 且 ≥7/8 ⇒ 有内容偏好；
  ④ 缺陷闸门拦截（A>2.5 / Dc>3），只作硬异常提示。
可选 --gate：额外做绝对分（各 4 次）并打印缺口估计，仅供研究/解释，不参与判定。

与 v1 的成本对比：v1 = 8 次绝对分 + 6 次配对 = 14 次；v2 = 8 次配对。**更便宜且更稳。**

禁令（运行即打印）：H 帧禁判「像不像人写」；L 帧禁作「像不像刘慈欣」的验收；零翻 ≠ 相当；过闸门 ≠ 写得好。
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


def gate_of(text: str) -> dict:
    r = detect(text)
    d = {k: r["n"][k] * 1000 / max(r["hanzi"], 1) for k in GATE}
    return {"dens": d, "fired": [k for k in GATE if d[k] > GATE[k]]}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("a")
    ap.add_argument("b")
    ap.add_argument("--reps", type=int, default=4, help="每序重复次数（默认 4 ⇒ 共 8 次）")
    ap.add_argument("--gate", action="store_true", help="额外做绝对分估计缺口（仅研究用，不参与判定）")
    args = ap.parse_args()

    ta = Path(args.a).read_text(encoding="utf-8")
    tb = Path(args.b).read_text(encoding="utf-8")
    tag = hashlib.sha1((args.a + "|" + args.b).encode()).hexdigest()[:8]
    P.STORE = ROOT / "results" / "aux_accept" / f"{tag}.json"
    P.STORE.parent.mkdir(parents=True, exist_ok=True)
    doc = P.load()

    print("=" * 70)
    print("【禁令】H 帧禁判「像不像人写」｜L 帧禁作「像不像刘慈欣」验收")
    print("        零翻 ≠ 两者相当｜过缺陷闸门 ≠ 写得好")
    print("=" * 70)

    pairs = [(f"p|r{rep}", ta, tb) for rep in range(args.reps)]
    P.run(doc, "ACC2", pairs, {"L": L}, "deepseek-flash", "左臂=A 文本")
    rows = {k: v for k, v in doc["data"].get("ACC2", {}).items() if isinstance(v, dict)}
    x = [v for v in rows.values() if v.get("left_is_A") and v.get("pick") in ("A", "B")]
    y = [v for v in rows.values() if not v.get("left_is_A") and v.get("pick") in ("A", "B")]
    wa, wb = sum(1 for v in x if v["pick"] == "A"), sum(1 for v in y if v["pick"] == "B")
    n = len(x) + len(y)

    print(f"\n① 配对比较（L 帧，{n} 次 = 2 序 × {args.reps}）：")
    print(f"    A 文本胜：@A {wa}/{len(x)}（A 位）；@B {wb}/{len(y)}（B 位，即翻默认胜）")
    print(f"    合计 A 文本胜 {wa + wb}/{n}")

    if wb == 0 or wa == 0:
        verdict = ("**无信息**：出现默认锁定（一侧全胜/全败），L 帧未能克服位置默认 ⇒ 请人评"
                   "（注意：这不是「两者相当」）")
    elif wa + wb >= n - 1:
        verdict = f"**有内容偏好**：{'A' if wa + wb > n / 2 else 'B'} 文本质量更高（两侧一致，{wa + wb}/{n}）"
    elif wa + wb >= round(n * 0.67):
        verdict = f"**倾向有偏好但未达一致**（{wa + wb}/{n}），倾向 {'A' if wa + wb > n / 2 else 'B'}"
    else:
        verdict = f"**证据不足**（{wa + wb}/{n}）⇒ 请人评"
    print(f"\n② 判定：{verdict}")

    for nm, t in (("A", ta), ("B", tb)):
        g = gate_of(t)
        s = "、".join(f"{k}={g['dens'][k]:.2f}" for k in GATE)
        flag = f"⛔ 触发 {g['fired']}（硬异常拦截，不是质量分）" if g["fired"] else "✅ 过闸门"
        print(f"③ 缺陷闸门 {nm}：{s} → {flag}")

    if args.gate:
        va, vb = abs_vals(doc, "A", ta, 4), abs_vals(doc, "B", tb, 4)
        if va and vb:
            print(f"\n④ 附：绝对分估计（不参与判定）A {sorted(va)}、B {sorted(vb)}"
                  f"，均值 {sum(va) / len(va):.2f} vs {sum(vb) / len(vb):.2f}"
                  f"，缺口 {abs(sum(va) / len(va) - sum(vb) / len(vb)):.2f}")

    print(f"\n（结果存于 results/aux_accept/{tag}.json）")


if __name__ == "__main__":
    main()
