import re
import sys
from pathlib import Path

ROOT = Path(r"D:\My World\Study\项目\文风")
SAMPLES = ROOT / "results" / "samples_reg19"

CONJ = ("他", "她", "它", "这", "那", "其", "但", "而", "于是", "所以", "不过",
        "我", "你", "我们", "他们", "她们", "它们", "这些", "那些", "其中",
        "然而", "因此", "可是", "同时", "接着", "然后", "随后", "另外")
STRICT = ("他", "她", "它", "这", "那", "其", "但", "而", "于是", "所以", "不过",
          "因为", "可是", "如果", "虽然", "然而", "而且", "并且", "接着", "然后", "只是")

NUM_DIGIT = re.compile(r"[0-9０-９]")
NUM_CJK = re.compile(r"[一二三四五六七八九十百千万亿两零壹贰叁肆伍陆柒捌玖拾佰仟]")
UNIT = re.compile(r"(?:%s)\s*[米公里年天度倍吨秒分光年万亿]" % NUM_CJK.pattern)


def clauses_of(text):
    paras = [p.strip() for p in text.split("\n") if p.strip()]
    stream = "\n".join(paras)
    sents = re.split(r"(?<=[。！？])", stream)
    out = []
    for s in sents:
        s = s.strip()
        if not s:
            continue
        cl = [c for c in re.split(r"[，；：。！？]", s.strip("。！？")) if c.strip()]
        if cl:
            out.append(cl)
    return out


def analyze(path):
    raw = Path(path).read_text(encoding="utf-8")
    text = raw.replace("\r\n", "\n")
    sents = clauses_of(text)
    flat = [c for s in sents for c in s]
    print("=" * 70)
    print(Path(path).name, "  chars:", len(re.sub(r"\s", "", text)))
    print("sentences:", len(sents), "clauses:", len(flat),
          "avg cl/sent: %.2f" % (len(flat) / max(1, len(sents))),
          "avg cl len: %.1f" % (sum(len(c) for c in flat) / max(1, len(flat))))

    strict = sum(1 for i, c in enumerate(flat) if i and c.startswith(STRICT))
    loose = sum(1 for i, c in enumerate(flat) if i and c.startswith(CONJ))
    tot = len(flat) - 1
    print("conj/pron start: strict %.1f%%  loose %.1f%%" % (100 * strict / tot, 100 * loose / tot))

    bad1, bad2 = [], []
    for i in range(1, len(flat)):
        prev, nxt = flat[i - 1], flat[i]
        if prev[-1] in nxt[:2]:
            bad1.append((flat[i - 1], flat[i]))
        if len(prev) >= 2 and nxt.startswith(prev[-2:]):
            bad2.append((flat[i - 1], flat[i]))
    print("overlap(viol):", len(bad1))
    for a, b in bad1:
        print("   X  ...%s || %s..." % (a[-6:], b[:8]))
    if bad2:
        print("overlap(word):", len(bad2))
        for a, b in bad2:
            print("   W  ...%s || %s..." % (a[-6:], b[:8]))

    for m in re.finditer(r"不是[^，。；！？]{0,12}[，,]?\s*是", text):
        print("   BAN 不是…是:", m.group(0))

    # numerals
    hits = []
    for m in NUM_DIGIT.finditer(text):
        hits.append(("digit", m.group(0), text[max(0, m.start() - 8):m.start() + 8]))
    for s_i, sent in enumerate(sents):
        pass
    plain = text.replace("\n", "")
    print("digit count:", len(NUM_DIGIT.findall(text)))
    print("cjk-numeral count:", len(NUM_CJK.findall(text)))
    for m in NUM_CJK.finditer(plain):
        ctx = plain[max(0, m.start() - 6):m.start() + 6]
        print("   N  ", m.group(0), "|", ctx)

    # clause lengths short flags
    shorts = [c for c in flat if len(c) < 8]
    print("short clauses(<8):", len(shorts), shorts[:10])

    # nested attributive candidates
    cands = []
    for c in flat:
        for m in re.finditer(r"的[^，。；：！？]{1,12}的", c):
            cands.append(m.group(0))
    print("attr candidates:", len(cands))
    for c in cands:
        print("   A  ", c)


if __name__ == "__main__":
    for p in sys.argv[1:]:
        analyze(p)
