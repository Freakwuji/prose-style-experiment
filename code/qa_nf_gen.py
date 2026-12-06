# -*- coding: utf-8 -*-
"""`plans/404`：让机器写**同语域**文本（技术解答体），只走活动 key。

用法：python -X utf8 code/qa_nf_gen.py --n 40 --workers 2
落盘：results/pool_n19/a_nf_textbook/nf01.md…  + results/qa_nf_meta.json
"""
from __future__ import annotations

import argparse
import json
import sys
import threading
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import program_r53 as P            # noqa: E402
from gen_r102 import MODEL, TEMP   # noqa: E402

OUT = ROOT / "results" / "pool_n19" / "a_nf_textbook"
META = ROOT / "results" / "qa_nf_meta.json"

STEM = ("请以教材习题解答的口气，完整解答下面这道计算机网络习题。"
        "要求：分步骤、给出计算过程与结论，600–900 个汉字；"
        "不要写导语、不要出现人物、情节、对话或比喻，只写解答。\n\n题目：")

QS = [
    "在以太网中，若数据传输速率为 100 Mb/s、争用期为 51.2 μs，求 CSMA/CD 的最小帧长，"
    "并说明该限制的物理意义。若速率提高到 1 Gb/s，最小帧长应如何调整？",
    "给定网络前缀 192.168.10.0/24，需要划分出至少 6 个子网且每个子网不少于 25 台主机，"
    "给出子网掩码、每个子网的网络地址与可用主机地址范围，并说明划分依据。",
    "某 TCP 连接的最大段长 MSS 为 1460 字节，拥塞窗口初值 1 MSS、慢启动门限 16 MSS，"
    "在无丢包情况下画出前 10 个 RTT 的拥塞窗口变化，并说明何时进入拥塞避免。",
    "路由表使用距离向量算法。已知 R1 的路由表与相邻路由器 R2 发来的更新报文，"
    "按距离向量算法给出 R1 更新后的路由表，并写出对每条目的网络的更新判断过程。",
]


def lock_activity() -> None:
    """复用 qa_gen_activity 的三重锁：清空官方 key、断言路由、每次调用前复检。"""
    base, _key, model = P.ROUTES.get("official", ("", "", "deepseek-flash"))
    P.ROUTES["official"] = (base, "", model)
    if not P._have("activity"):                      # noqa: SLF001
        raise SystemExit("!! 活动 key 缺失，拒绝运行（不得改用官方 key）")
    P._set_route("activity", "qa_nf_gen 强制锁定")    # noqa: SLF001
    if P.route() != "activity":
        raise SystemExit("!! 路由不是 activity，拒绝运行")
    real = P.chat

    def guarded(payload, timeout=600):
        if P.route() != "activity" or P.ROUTES["official"][1]:
            raise SystemExit("!! 路由被改动，已中止（防止换 key）")
        return real(payload, timeout=timeout)

    P.chat = guarded


def one(i: int, retries: int = 4) -> tuple[int, str, float]:
    prompt = STEM + QS[i % len(QS)]
    body = {"model": MODEL, "temperature": TEMP, "max_tokens": 3500,
            "reasoning_effort": "none",
            "messages": [{"role": "user", "content": prompt}]}
    last = ""
    for k in range(retries):
        t0 = time.time()
        try:
            d = P.chat(body, timeout=600)
            txt = (d["choices"][0]["message"]["content"] or "").strip()
            if len(txt) < 200:
                raise RuntimeError("过短（%d）" % len(txt))
            return i, txt, time.time() - t0
        except Exception as e:                        # noqa: BLE001
            last = "%s: %s" % (type(e).__name__, e)
            time.sleep(2.0 * (k + 1))
    raise RuntimeError("第 %d 份失败：%s" % (i, last))


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--n", type=int, default=40)
    ap.add_argument("--workers", type=int, default=2)
    a = ap.parse_args()
    OUT.mkdir(parents=True, exist_ok=True)
    lock_activity()
    print("路由 %s ／ 模型 %s ／ 温度 %s ／ 目标 %d 份" % (P.route(), MODEL, TEMP, a.n))

    todo = [i for i in range(1, a.n + 1) if not (OUT / ("nf%02d.md" % i)).exists()]
    print("已有 %d 份，待跑 %d 份" % (a.n - len(todo), len(todo)))
    lock = threading.Lock()
    times = []

    def work(i: int):
        idx, txt, dt = one(i)
        with lock:
            (OUT / ("nf%02d.md" % idx)).write_text(txt, encoding="utf-8")
            times.append(dt)
            print("  nf%02d 完成 %d 字 %.1fs" % (idx, len(txt), dt))

    i = 0
    while i < len(todo):
        batch = todo[i:i + a.workers]
        ths = [threading.Thread(target=work, args=(b,)) for b in batch]
        for t in ths:
            t.start()
        for t in ths:
            t.join()
        i += len(batch)

    files = sorted(OUT.glob("nf*.md"))
    META.write_text(json.dumps({"n": len(files), "model": MODEL, "temp": TEMP,
                                "route": P.route(), "mean_s": sum(times) / len(times) if times else 0,
                                "files": [f.name for f in files]},
                               ensure_ascii=False, indent=1), encoding="utf-8")
    print("完成 %d 份 → %s" % (len(files), OUT))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
