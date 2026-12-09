# -*- coding: utf-8 -*-
"""`plans/682`：**生成侧三门联锁**——篇幅 700–850 + 不顶针 + 咬合换说法一起写进提示词。

复用 `plans/676` 的 30 个骨架（`results/pool_n19/_qa_skel_len/`）⇒ 骨架 0 calls，每篇 1 次填充调用。
不改 `code/gen_pool_n19.py`（只读导入，内存里替换 prompt 字符串）。

用法：python -X utf8 code/qa_gen_lockin.py --n 30 --scenes 1 --workers 4
"""
import argparse
import json
import os
import sys
import time
from concurrent.futures import ThreadPoolExecutor, as_completed

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import gen_pool_n19 as G          # noqa: E402
import qa_gen_len as GL           # noqa: E402

OLD = "全文约 1200 汉字，一次成稿。"
NEW = "全文 700 到 850 汉字，一次成稿。"
OLD2 = "写一段约 1200 字的中文科幻小说片段"
NEW2 = "写一段约 700 到 850 字的中文科幻小说片段"
EXTRA = """【三条硬约束】
一，**不要顶针**：上一句结尾的词不要出现在下一句开头；宁可加「那／这／它／其」把两句隔开。
二，**要咬合**：每个 beat 里至少两处，把前一句的实物换个说法在后一句里再提一次。
三，**篇幅优先**：写到 850 汉字左右就收尾，不要超过 900。

场景："""


def build_prompt(sc: int, skel: str, fill: str, skeleton: str) -> str:
    _, fp = G.prompt_pair(sc, skel, fill)
    assert OLD in fp, "prompt 里没找到长度行"
    fp = fp.replace(OLD, NEW)
    fp = fp.replace(OLD2, NEW2)          # 场景材料自己写着「约 1200 字」，不改会与形式要求打架
    assert "场景：" in fp, "prompt 里没找到场景行"
    fp = fp.replace("场景：", EXTRA, 1)
    return fp.replace("@@BEATS@@", skeleton)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--tag", default="a_lockin")
    ap.add_argument("--n", type=int, default=30)
    ap.add_argument("--scenes", default="1")
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--skel", default="chain")
    ap.add_argument("--fill", default="base")
    a = ap.parse_args()
    scenes = [int(x) for x in a.scenes.split(",") if x.strip()]
    out = os.path.join(ROOT, "results", "pool_n19", a.tag)
    os.makedirs(out, exist_ok=True)
    jobs = []
    for sc in scenes:
        for k in range(1, a.n + 1):
            sp = GL._skel_path(sc, k)
            if not os.path.exists(sp):
                print("!! 缺骨架 %s（先跑 qa_gen_len.py）" % sp)
                return 2
            jobs.append((sc, k, open(sp, encoding="utf-8-sig").read().strip()))
    print("[%s] 待生成 %d 份（骨架复用），并发 %d" % (a.tag, len(jobs), a.workers), flush=True)
    t0 = time.time()

    def one(sc, k, skeleton):
        name = "s%dc%02d" % (sc, k)
        md = os.path.join(out, name + ".md")
        if os.path.exists(md):
            return dict(file=name, n_cjk=G.CJK(open(md, encoding="utf-8-sig").read()), skipped=True)
        fp = build_prompt(sc, a.skel, a.fill, skeleton)
        seed = 830000 + sc * 1000 + k + 9500 + 7
        txt = None
        for attempt in range(5):
            try:
                txt, _ = G._call(fp, seed)
                break
            except SystemExit:
                print("  [retry] %s 第 %d 次" % (name, attempt + 1), flush=True)
                time.sleep(65)
        if txt is None:
            raise RuntimeError("生成失败 %s" % name)
        with open(md, "w", encoding="utf-8") as fh:
            fh.write(txt + "\n")
        meta = {"file": name + ".md", "tag": a.tag, "skel": a.skel, "fill": a.fill,
                "len_instr": NEW, "lockin": True, "n_cjk": G.CJK(txt),
                "generated_at": time.strftime("%Y-%m-%dT%H:%M:%S+0800")}
        with open(md + ".meta.json", "w", encoding="utf-8") as fh:
            json.dump(meta, fh, ensure_ascii=False, indent=1)
        return meta

    done = 0
    with ThreadPoolExecutor(max_workers=a.workers) as ex:
        futs = {ex.submit(one, sc, k, sk): (sc, k) for sc, k, sk in jobs}
        for f in as_completed(futs):
            sc, k = futs[f]
            try:
                m = f.result()
            except Exception as e:                  # noqa: BLE001
                print("[ERR] s%dc%02d %s: %s" % (sc, k, type(e).__name__, e), flush=True)
                continue
            done += 1
            print("  [%2d/%2d] %-10s %4d 汉字" % (done, len(jobs), m["file"], m["n_cjk"]), flush=True)
    print("完成 %d 份（%.1f 分钟）" % (done, (time.time() - t0) / 60.0))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
