# -*- coding: utf-8 -*-
"""辅助侧 R197：验收规程 v3——加 --strict（两次同向才采信）。

依据：
  · 配对判定零方差（有信号 4/4 区块 6/6；无信息 2/2 区块零翻，R195/R195b）；
  · 绝对分在中间档 ±2 不可信，v2 已删掉绝对分前置筛（§45.4）。
v3 新增 --strict：跑两个区块（各 8 次 = 2 序 × 4），**两次同向才采信**，堵住 §45.6 的已知弱点。

默认（非 strict）：单区块 8 次，成本 8。
--strict：双区块 16 次，规则：
  两次都「无信息」            ⇒ 无信息
  两次都「有偏好」且方向相同    ⇒ 有偏好（采信）
  一次无信息 + 一次有偏好      ⇒ 不确定（请人评）
  两次有偏好但方向相反          ⇒ 冲突（请人评）

禁令：H 帧禁判「像不像人写」；L 帧禁作「像不像刘慈欣」验收；零翻 ≠ 相当；过闸门 ≠ 写得好。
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


def classify(doc, blk: int) -> dict:
    pre = f"b{blk}|"
    rows = {k: v for k, v in doc["data"].get("ACC3", {}).items() if isinstance(v, dict) and k.startswith(pre)}
    x = [v for v in rows.values() if v.get("left_is_A") and v.get("pick") in ("A", "B")]
    y = [v for v in rows.values() if not v.get("left_is_A") and v.get("pick") in ("A", "B")]
    wa, wb = sum(1 for v in x if v["pick"] == "A"), sum(1 for v in y if v["pick"] == "B")
    n = len(x) + len(y)
    if wb == 0 or wa == 0:
        kind, winner = "无信息", None
    elif wa + wb >= n - 1:
        kind, winner = "有偏好", ("A" if wa + wb > n / 2 else "B")
    elif wa + wb >= round(n * 0.67):
        kind, winner = "倾向", ("A" if wa + wb > n / 2 else "B")
    else:
        kind, winner = "证据不足", None
    return {"kind": kind, "winner": winner, "wa": wa, "nx": len(x), "wb": wb, "ny": len(y), "n": n}


def show(blk: int, r: dict) -> None:
    print(f"  区块{blk}: @A {r['wa']}/{r['nx']}、@B {r['wb']}/{r['ny']} ⇒ {r['wa'] + r['wb']}/{r['n']}"
          f"  判定 {r['kind']}" + (f"（{r['winner']} 更好）" if r["winner"] else ""))


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("a")
    ap.add_argument("b")
    ap.add_argument("--reps", type=int, default=4, help="每序重复次数（每区块 2 倍于它）")
    ap.add_argument("--strict", action="store_true", help="跑两个区块，两次同向才采信")
    ap.add_argument("--gate", action="store_true", help="额外做绝对分（仅研究，不参与判定）")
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

    blocks = 2 if args.strict else 1
    for blk in range(blocks):
        pairs = [(f"b{blk}|r{rep}", ta, tb) for rep in range(args.reps)]
        P.run(doc, "ACC3", pairs, {"L": L}, "deepseek-flash", "左臂=A 文本")
    res = [classify(doc, b) for b in range(blocks)]
    print(f"\n① 配对比较（L 帧，每区块 2 序 × {args.reps}）：")
    for i, r in enumerate(res):
        show(i, r)

    if blocks == 1:
        r = res[0]
        verdict = {"无信息": "**无信息**：出现默认锁定 ⇒ 请人评（≠ 两者相当）",
                   "有偏好": f"**有内容偏好**：{r['winner']} 文本质量更高（{r['wa'] + r['wb']}/{r['n']}）",
                   "倾向": f"**倾向有偏好但未达一致**：{r['winner']}（{r['wa'] + r['wb']}/{r['n']}）",
                   "证据不足": "**证据不足** ⇒ 请人评"}[r["kind"]]
    else:
        k0, k1 = res[0]["kind"], res[1]["kind"]
        w0, w1 = res[0]["winner"], res[1]["winner"]
        if k0 == "无信息" and k1 == "无信息":
            verdict = "**无信息**（两区块一致零翻）⇒ 请人评（≠ 两者相当）"
        elif k0 in ("有偏好", "倾向") and k1 in ("有偏好", "倾向") and w0 == w1:
            verdict = f"**采信：{w0} 文本质量更高**（两区块同向：{res[0]['kind']}/{res[1]['kind']}）"
        elif k0 == "无信息" or k1 == "无信息":
            verdict = "**不确定**（一区块无信息、另一区块有信号）⇒ 请人评"
        elif w0 != w1:
            verdict = "**结论冲突**（两区块方向相反）⇒ 请人评"
        else:
            verdict = "**证据不足** ⇒ 请人评"
    print(f"\n② 判定：{verdict}")

    for nm, t in (("A", ta), ("B", tb)):
        g = gate_of(t)
        s = "、".join(f"{k}={g['dens'][k]:.2f}" for k in GATE)
        flag = f"⛔ 触发 {g['fired']}（硬异常拦截，不是质量分）" if g["fired"] else "✅ 过闸门"
        print(f"③ 缺陷闸门 {nm}：{s} → {flag}")

    if args.gate:
        va, vb = abs_vals(doc, "A", ta, 4), abs_vals(doc, "B", tb, 4)
        if va and vb:
            print(f"\n④ 附：绝对分（不参与判定）A {sorted(va)}、B {sorted(vb)}，"
                  f"均值 {sum(va) / len(va):.2f} vs {sum(vb) / len(vb):.2f}")
    print(f"\n（结果存于 results/aux_accept/{tag}.json）")


if __name__ == "__main__":
    main()
