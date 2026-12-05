# -*- coding: utf-8 -*-
"""qa_gen_activity —— **只允许活动 key** 的生成包装器（A 线纪律补丁，0 次额外依赖）。

为什么需要它（2026-12-05 12:00 的事故）：
  `code/program_r53.py` 的 `chat()`（第 178-180 行）在**活动路由抛错**且 `_official_ok()` 为真时
  （非峰时即真），会 `_set_route("official")` 并**永久**用 `DEEPSEEK_API_KEY` 重试。
  当日 12:00:13，`a_p9_v2_inword` 的第 26 份触发了一次该回退，**后 175 份走了官方 key**。
  `code/qq_keyguard.py` 当时报"官方分支不可达 ✅"——该断言**不成立**（它只看环境变量，不看这条运行时回退）。

本包装器做三件事，都不改别人的文件：
  1. import 后**立刻把 `ROUTES["official"]` 的 key 清空** ⇒ `_have("official")` 变 False
     ⇒ `chat()` 的回退分支 `_official_ok()` 恒 False ⇒ 活动路由失败时**直接抛错**，不再换 key；
  2. `P.route()` 若不等于 `activity`，立刻 `SystemExit`；
  3. 包一层 `P.chat`，每次调用前再断言一次路由。

已知限制（必须写进报告）：
  · `program_r53` 在 **import 时**就把 `DEEPSEEK_API_KEY` 读进了 `ROUTES`（第 50 行），
    本包装器只能**立刻清空、使其不可用**，无法阻止那次读取（那需要改 `program_r53.py`，不在 A 线权限）。

用法（与 gen_pool_n19 同参）：
  python -X utf8 code/qa_gen_activity.py --tag a_p9_v2_inword_clean --skel state \
      --fill dense,charhook,...,inword --n 200 --scenes 1 --head v2 --workers 2
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import program_r53 as P          # noqa: E402
import gen_pool_n19 as G         # noqa: E402


def _lock_activity() -> None:
    """清空官方路由的 key，并断言当前路由是活动路由。"""
    base, _key, model = P.ROUTES.get("official", ("", "", "deepseek-flash"))
    P.ROUTES["official"] = (base, "", model)          # ⇒ _have('official') == False
    if not P._have("activity"):                        # noqa: SLF001
        raise SystemExit("!! 活动 key 缺失，拒绝运行（不得改用官方 key）")
    P._set_route("activity", "qa_gen_activity 强制锁定")   # noqa: SLF001
    if P.route() != "activity":
        raise SystemExit("!! 路由不是 activity，拒绝运行")

    real_chat = P.chat

    def guarded(payload: dict, timeout: float = 300) -> dict:
        if P.route() != "activity" or P.ROUTES["official"][1]:
            raise SystemExit("!! 路由被改动，已中止（防止换 key）")
        return real_chat(payload, timeout=timeout)

    P.chat = guarded          # gen_pool_n19 通过 P.chat 调用，故生效


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--tag", required=True)
    ap.add_argument("--skel", default="state")
    ap.add_argument("--fill", required=True)
    ap.add_argument("--n", type=int, default=40)
    ap.add_argument("--scenes", default="1")
    ap.add_argument("--head", default="v1", choices=["v1", "v2"])
    ap.add_argument("--seed0", type=int, default=0)
    ap.add_argument("--workers", type=int, default=2)
    a = ap.parse_args()

    _lock_activity()
    G.set_head(a.head)            # 与 gen_pool_n19.main 完全一致的入口
    print("[guard] 路由=%s  官方 key 可用=%s  待生成=%d"
          % (P.route(), P._have("official"), a.n))   # noqa: SLF001
    bad = [f for f in a.fill.split(",") if f not in G.FILL_EXTRA and f != "terms"]
    if bad:
        raise SystemExit("!! 未知 fill 片段：%s" % bad)
    scenes = [int(s) for s in a.scenes.split(",") if s.strip()]
    return G.gen(a.tag, a.skel, a.fill, scenes, a.n, a.workers, a.seed0)


if __name__ == "__main__":
    raise SystemExit(main())
