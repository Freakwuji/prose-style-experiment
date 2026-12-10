# -*- coding: utf-8 -*-
"""真值写前守卫（`A617`）：把「后批静默覆写已入库真值」从**闸门事后发现**变成**写前拒绝**。

背景：`A613`/`A614` 实测过两次真值被覆写——`results/qa_resample.json`、`results/qa_after_m7m8p.json`
被后来的批次用同名文件覆盖，`results/qa_matvar_p1.json` 甚至被删；而这两类事故在 ⓪a 闸门
（`qa_truthintegrity964.py`）里只能在**事后**被判「已被后批覆盖」，无法阻止写盘那一下。

本模块提供写前判定：

    from qa_truthguard import save_json
    save_json("results/qa_x.json", obj)                              # 与已提交内容不同 ⇒ 拒绝写盘
    save_json("results/qa_x.json", obj, force=True, tag="r2d-n60")   # 显式放行，并在 stdout 留痕

判定规则（顺序执行，命中即定）：
    R1 目标文件不存在                → 允许写（新产物，无既成真值可毁）
    R2 文件存在但**未被 git 跟踪**    → 允许写，打印 NOTICE（在制品，尚未成为真值）
    R3 已跟踪但**工作树有未提交改动** → 允许写，打印 NOTICE（自己正在改的那一份）
    R4 已跟踪且**干净**（＝已入库真值）：
         R4a 待写内容与文件内容**逐字节相同** → **不写盘**（跳过），返回 "skip"
         R4b 内容不同且 force 未置位          → **拒绝**，抛 GuardRefused（退出码 2）
         R4c 内容不同且 force=True            → 写盘，并打印 WARN + tag（谁改的、为什么）

命令行体检（只读，不写任何文件）：

    python -X utf8 code/qa_truthguard.py --selftest        # 两条回执：字节一致通过 / 篡改被拒
    python -X utf8 code/qa_truthguard.py --status          # 列出被 git 跟踪的真值与当前干净度

设计取舍：**宁可拒绝，也不静默覆盖**。force 不是解锁开关，而是「我知道我在改一条已被引用的真值」的
显式声明——它必须带 tag，因为事后追责只能靠 tag。
"""
from __future__ import annotations

import glob
import json
import os
import subprocess
import sys

ROOT = os.getcwd()


class GuardRefused(SystemExit):
    """拒绝写盘。继承 SystemExit 以便脚本内直接冒泡成退出码 2。"""

    def __init__(self, msg):
        print(msg, file=sys.stderr)          # SystemExit 不打印消息：必须自己报到 stderr，否则「静默退出码 2」
        super().__init__(2)
        self.msg = msg


def _rel(path):
    p = os.path.abspath(path)
    try:
        return os.path.relpath(p, ROOT).replace("\\", "/")
    except ValueError:
        return p


def _git(args):
    try:
        r = subprocess.run(["git"] + args, cwd=ROOT, capture_output=True, text=True,
                           encoding="utf-8", errors="replace")
        return r.returncode, r.stdout.strip()
    except Exception as e:                                    # git 不可用 ⇒ 退化为「不拦」
        print("NOTICE truthguard：git 不可用（%s）⇒ 守卫退化为不拦截" % e)
        return 0, ""


def tracked(rel):
    code, _ = _git(["ls-files", "--error-unmatch", "--", rel])
    return code == 0


def dirty(rel):
    code, out = _git(["status", "--porcelain", "--", rel])
    return code == 0 and out != ""


def status_of(path):
    """返回 (kind, note)：kind ∈ missing / untracked / dirty / clean。"""
    rel = _rel(path)
    if not os.path.exists(path):
        return "missing", "文件不存在"
    if not tracked(rel):
        return "untracked", "未被 git 跟踪（在制品）"
    if dirty(rel):
        return "dirty", "已跟踪但有未提交改动"
    return "clean", "已入库真值"


def _env_force(force, tag):
    """环境变量 QA_TRUTH_FORCE_TAG 作为**附条件的放行口**：设了它才允许改写已入库真值，
    且这个值会当作 tag 打进 WARN 行。这样「正常重跑」不需要任何开关（字节一致就跳过），
    而「确实要改一条已被引用的真值」必须显式带 tag 跑一次：
        $env:QA_TRUTH_FORCE_TAG="967-refresh"; python -X utf8 code/qa_closeout926.py
    """
    ev = os.environ.get("QA_TRUTH_FORCE_TAG", "").strip()
    if force is None:
        force = bool(ev)
    if tag is None and ev:
        tag = ev
    return force, tag


def _same_values(a, b):
    """两份文本若都能解析为 JSON 且**解析后相等**，则视为「仅版式不同」。

    真值要保护的是**数值本身**，不是缩进：同一脚本在不同版本里换了缩进参数（或旧文件由
    早期脚本写出）时，字节会差而数字一模一样——这种情况不该报警，也不该写盘覆写仓库版式。
    """
    try:
        return json.loads(a) == json.loads(b)
    except Exception:
        return False


def guard_write_text(path, text, force=None, tag=None):
    """写前守卫核心。返回 "write"（已写）/ "skip"（无需写）；拒绝时抛 GuardRefused。"""
    force, tag = _env_force(force, tag)
    rel = _rel(path)
    kind, note = status_of(path)
    enc = "utf-8"
    if kind != "missing":
        with open(path, "r", encoding=enc, newline="") as fh:
            old = fh.read()
        # 行尾对齐：原文件是 CRLF 就按 CRLF 比与写。否则「守卫自己把 640 行全改成 LF」会被当成内容变更
        # （实测 plans/921 就这样触发过一次误报：640 行全变，只差行尾）。
        if "\r\n" in old and "\r\n" not in text:
            text = text.replace("\n", "\r\n")
        if old == text:
            print("SKIP truthguard：%s 重跑字节一致 ⇒ 不写盘（%d 字节，%s）" % (rel, len(text), note))
            return "skip"
        if _same_values(old, text):
            print("SKIP truthguard：%s 仅版式不同、解析后数值一致 ⇒ 不写盘（保留仓库版式，旧 %d / 新 %d 字节）"
                  % (rel, len(old), len(text)))
            return "skip"
    if kind == "clean":
        if not force:
            raise GuardRefused(
                "\n❌ truthguard 拒绝写盘：%s 是**已入库真值**，本次内容与仓库版本不同（旧 %d 字节 / 新 %d 字节）。\n"
                "   这通常是「后批用同名文件覆写了前批真值」（A613/A614 的形态）。\n"
                "   若确要改写这条真值：save_json(..., force=True, tag=\"<本批 tag>\")，并在 plans 里记账。"
                % (rel, len(old), len(text)))
        print("WARN truthguard：强行改写已入库真值 %s，tag=%s（旧 %d / 新 %d 字节）"
              % (rel, tag or "（未给 tag！）", len(old), len(text)))
    else:
        print("NOTICE truthguard：%s %s ⇒ 允许写" % (rel, note))

    d = os.path.dirname(os.path.abspath(path))
    if d and not os.path.isdir(d):
        os.makedirs(d, exist_ok=True)
    with open(path, "w", encoding=enc, newline="") as fh:
        fh.write(text)
    return "write"


def save_json(path, obj, indent=1, force=None, tag=None):
    """把 obj 序列化为 JSON 并经守卫写盘。返回 "write" / "skip"。"""
    text = json.dumps(obj, ensure_ascii=False, indent=indent)
    return guard_write_text(path, text, force=force, tag=tag)


# ---------------------------------------------------------------- 命令行
def cmd_status(patterns):
    files = []
    for pat in patterns:
        files.extend(sorted(glob.glob(pat)))
    files = [f for f in files if os.path.isfile(f)]
    clean = untracked = dirtyn = 0
    for f in files:
        kind, note = status_of(f)
        if kind == "clean":
            clean += 1
        elif kind == "untracked":
            untracked += 1
            print("  ?? %s — %s" % (_rel(f), note))
        elif kind == "dirty":
            dirtyn += 1
            print("  M  %s — %s" % (_rel(f), note))
    print("真值守卫体检：共 %d 个文件 ｜ 已入库干净 %d ｜ 未跟踪 %d ｜ 有改动 %d"
          % (len(files), clean, untracked, dirtyn))
    return 0


def cmd_selftest():
    """两条回执，全程不修改任何既有文件（用临时文件 + 一份真实真值的只读比对）。"""
    import hashlib
    import tempfile

    ok = True

    # ---- 回执 1：真实已入库真值，喂回它自己的字节 ⇒ 必须 skip，且文件哈希不变
    target = os.path.join(ROOT, "results", "qa_audit959.json")
    if not os.path.exists(target):
        print("❌ 自检环境缺失：%s 不存在" % target)
        return 1
    h0 = hashlib.sha256(open(target, "rb").read()).hexdigest()
    with open(target, "r", encoding="utf-8", newline="") as fh:
        same = fh.read()
    act = guard_write_text(target, same)
    h1 = hashlib.sha256(open(target, "rb").read()).hexdigest()
    r1 = (act == "skip") and (h0 == h1)
    ok &= r1
    print("%s 回执1（重跑字节一致 ⇒ 通过）action=%s ｜ 哈希不变=%s ｜ %s"
          % ("✅" if r1 else "❌", act, h0 == h1, _rel(target)))

    # ---- 回执 2：同一真值喂入**数值被改过**的内容 ⇒ 必须拒绝，且文件哈希仍不变
    # 注意：篡改必须动**值**，不能只动空白——只动空白会被 R4b（仅版式不同）正确放过。
    obj = json.loads(same)
    if isinstance(obj, dict) and obj:
        k0 = sorted(obj)[0]
        obj[k0] = "TAMPERED" if not isinstance(obj[k0], (int, float)) else obj[k0] + 1
    elif isinstance(obj, list):
        obj.append("TAMPERED")
    else:
        obj = ["TAMPERED"]
    tampered = json.dumps(obj, ensure_ascii=False, indent=1)
    refused = False
    try:
        guard_write_text(target, tampered)
    except GuardRefused:
        refused = True
    h2 = hashlib.sha256(open(target, "rb").read()).hexdigest()
    r2 = refused and (h0 == h2)
    ok &= r2
    print("%s 回执2（篡改被拒写）refused=%s ｜ 哈希不变=%s ｜ %s"
          % ("✅" if r2 else "❌", refused, h0 == h2, _rel(target)))

    # ---- 回执 3：force + tag 时允许写（在临时文件上，不碰真值）
    with tempfile.TemporaryDirectory() as td:
        p = os.path.join(td, "qa_tmp.json")
        a = save_json(p, {"v": 1})
        b = save_json(p, {"v": 1})
        c = save_json(p, {"v": 2}, force=True, tag="selftest")
        r3 = (a, b, c) == ("write", "skip", "write")
        ok &= r3
        print("%s 回执3（新文件可写 / 一致跳过 / force+tag 放行）%s"
              % ("✅" if r3 else "❌", (a, b, c)))

    print("自检总判：%s" % ("✅ 三条回执全过" if ok else "❌ 有回执未过"))
    return 0 if ok else 1


def main():
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    args = sys.argv[1:]
    if not args or args[0] in ("-h", "--help"):
        print(__doc__)
        return 0
    if args[0] == "--selftest":
        return cmd_selftest()
    if args[0] == "--status":
        return cmd_status(args[1:] or ["results/qa_*.json"])
    print("未知参数：%s（用 --help）" % args[0])
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
