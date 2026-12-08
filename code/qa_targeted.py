# -*- coding: utf-8 -*-
"""`plans/620`：**按篇强制重写**（`dose` 旋钮）——把 `weave3` 的"剂量"变成显式输入。

`plans/619` 的 `A182`：`qa_weave3.py` 的 `--deficit-max`/`--min-pair` 都只是门槛，
实际改稿篇数由"恰好有缺口且过 min-pair"的稿子自然决定 ⇒ 无法操纵剂量。
本脚本绕过筛选：**给一份篇名清单，就只改这些篇**（不管缺口、不管 min-pair），
其余原样复制 ⇒ 剂量 = 清单长度，可精确设定。

模板与 `qa_weave3` 一致（中等咬合 → 显式承接）；若该篇没有 `0<J<=0.30` 的句对，
退化为"列出最弱的 12 对（任意 Jaccard）"并要求显式承接。

用法：
  python -X utf8 code/qa_targeted.py --src-tag a_s1_w3c --dst-tag a_s1_dose5 \
      --picks "s1c03,s1c07,s1c12,s1c19,s1c28" --window "680,830" --model qwen-flash --dry
"""
from __future__ import annotations

import json
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import band_twoside as BS          # noqa: E402
import cohesion as CO              # noqa: E402
import qa_gen_activity as A        # noqa: E402
import qa_rewrite_gen as R         # noqa: E402
import qa_weave3 as W3             # noqa: E402

BASE = ROOT / "results" / "pool_n19"
LO, HI = 39.13, 78.26


def opt(name: str, default: str) -> str:
    if name in sys.argv:
        return sys.argv[sys.argv.index(name) + 1]
    for a in sys.argv:
        if a.startswith(name + "="):
            return a.split("=", 1)[1]
    return default


def numkey(p: Path) -> tuple[str, int]:
    stem = p.stem
    head = stem.rstrip("0123456789")
    return head, int(stem[len(head):] or 0)


def weak_block(src: str, cap: int = 12) -> tuple[str, int]:
    """退化块：任意 Jaccard 的最弱相邻句对（`mid_block` 为空时用）。"""
    ss = CO.split_sents(src)
    rows = []
    for i in range(1, len(ss)):
        a, b = ss[i - 1].strip(), ss[i].strip()
        if len(a) < 10 or len(b) < 10:
            continue
        ca, cb = set(CO.content(a)), set(CO.content(b))
        if not ca or not cb:
            continue
        j = len(ca & cb) / len(ca | cb)
        rows.append((j, a, b))
    rows.sort(key=lambda r: r[0])
    out = []
    for k, (j, a, b) in enumerate(rows[:cap], 1):
        out.append("  %2d) 咬合%.2f｜前句「%s」 → 后句「%s」" % (k, j, a[-14:], b[:14]))
    return "\n".join(out), len(rows[:cap])


def valid_out(src: str, out: str) -> tuple[bool, str]:
    """`plans/625` 的**输出合法性门**（`A189`/`A192`）：长度窗 ∧ 首句一致 ∧ `O3c ≤ 90`。"""
    n = R.CJK(out)
    if not (600 <= n <= 900):
        return False, "长度 %d 出窗" % n
    a, b = src.strip()[:12], out.strip()[:12]
    same = sum(1 for x, y in zip(a, b) if x == y)
    if same < max(4, len(a) - 4):
        return False, "首句被改（首12字仅 %d 同）" % same
    o = BS.feat(out)["O3c"]
    if o > 90:
        return False, "O3c %.1f > 90" % o
    return True, ""


def main() -> int:
    src_tag = opt("--src-tag", "")
    dst_tag = opt("--dst-tag", "")
    picks_raw = opt("--picks", "")
    if not src_tag or not dst_tag or not picks_raw:
        raise SystemExit("需要 --src-tag / --dst-tag / --picks")
    picks = {p.strip() for p in picks_raw.replace(" ", ",").split(",") if p.strip()}
    window = opt("--window", "680,830")
    lo_soft, hi_soft = [int(x) for x in window.split(",")]
    model = opt("--model", "qwen-flash")
    dry = "--dry" in sys.argv

    src_dir, dst_dir = BASE / src_tag, BASE / dst_tag
    files = sorted(src_dir.glob("s*c*.md"), key=numkey)
    if not files:
        raise SystemExit("源臂没有稿子：%s" % src_dir)
    names = {f.stem for f in files}
    missing = sorted(picks - names)
    if missing:
        raise SystemExit("清单里有源臂不存在的篇：%s" % " ".join(missing))

    print("源臂 %s：%d 篇；剂量清单 %d 篇（%s）" % (src_tag, len(files), len(picks), " ".join(sorted(picks))))
    if dry:
        return 0

    A._lock_activity()                       # noqa: SLF001
    R.MODEL_NAME = model
    print("路由检查：%s；模型：%s" % (R.P.route(), model))
    dst_dir.mkdir(parents=True, exist_ok=True)

    done, calls, bad = 0, 0, 0
    for f in files:
        dst = dst_dir / f.name
        if f.stem not in picks:
            if not dst.exists():
                shutil.copyfile(f, dst)
            continue
        if dst.exists() and (dst_dir / (f.name + ".meta.json")).exists():
            continue
        t = f.read_text(encoding="utf-8-sig").strip()
        v = BS.feat(t)["O3c"]
        pairs, npair = W3.mid_block(t)
        mode = "mid"
        if npair == 0:
            pairs, npair = weak_block(t)
            mode = "weak"
        try:
            out, _ = R.call(W3.TPL_WEAVE3.format(lo_soft=lo_soft, hi_soft=hi_soft, src=t,
                                                pairs=pairs, n_pair=npair))
            calls += 1
        except SystemExit as e:
            print("  失败 %s：%s" % (f.name, e))
            bad += 1
            if dst.exists():
                dst.unlink()
            continue
        ok, why = valid_out(t, out)
        if not ok:
            out2, why2 = None, "调用失败"
            try:
                out2, _ = R.call(W3.TPL_WEAVE3.format(lo_soft=lo_soft, hi_soft=hi_soft, src=t,
                                                     pairs=pairs, n_pair=npair)
                                 + "\n注意：上次输出被判为不合格（%s）。请严格保持开头不变、"
                                   "总字数在 %d–%d 汉字之间，只改需要承接的句对。\n" % (why, lo_soft, hi_soft))
                calls += 1
                ok2, why2 = valid_out(t, out2)
            except SystemExit:
                ok2 = False
            if ok2:
                out = out2
            else:
                shutil.copyfile(f, dst)            # 两发都不过门 ⇒ 保留原稿
                (dst_dir / (f.name + ".meta.json")).write_text(
                    json.dumps({"targeted": True, "mode": mode, "model": model,
                                "reject": why, "reject2": why2}, ensure_ascii=False, indent=1),
                    encoding="utf-8")
                print("  拒收 %s：%s ／ %s" % (f.name, why, why2))
                bad += 1
                continue
        dst.write_text(out, encoding="utf-8")
        v2 = BS.feat(out)["O3c"]
        print("  %-11s %-4s O3c %5.1f → %5.1f ｜字 %4d → %4d"
              % (f.name, mode, v, v2, R.CJK(t), R.CJK(out)))
        (dst_dir / (f.name + ".meta.json")).write_text(json.dumps(
            {"targeted": True, "mode": mode, "model": model,
             "o3c_before": round(v, 2), "o3c_after": round(v2, 2)}, ensure_ascii=False, indent=1),
            encoding="utf-8")
        done += 1
    print("完成：强制重写 %d 篇，失败 %d 篇，共 %d calls" % (done, bad, calls))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
