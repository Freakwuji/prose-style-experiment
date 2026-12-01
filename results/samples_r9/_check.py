import sys, io, re
sys.path.insert(0, r"D:\My World\Study\项目\文风\code")
from metrics import sentences, n_chars

p = sys.argv[1]
t = open(p, encoding="utf-8").read()
S = sentences(t)
lens = [n_chars(s) for s in S]
n = len(lens)
mean = sum(lens) / n
short = sum(1 for x in lens if x <= 12)
long_ = sum(1 for x in lens if x >= 36)
print(f"chars={n_chars(t)} sents={n} mean={mean:.2f} short<=12={short}({100*short/n:.1f}%) long>=36={long_}({100*long_/n:.1f}%)")
for s in S:
    print(f"{n_chars(s):3d} | {s}")
