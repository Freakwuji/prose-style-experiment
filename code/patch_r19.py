import sys
p = sys.argv[1]
pat = sys.argv[2]
t = open(p, encoding="utf-8").read()
lines = [l for l in open(pat, encoding="utf-8").read().split("\n") if "|||" in l]
for l in lines:
    a, b = l.split("|||", 1)
    if a not in t:
        print("MISS:", a[:30])
        continue
    t = t.replace(a, b)
open(p, "w", encoding="utf-8").write(t)
print("applied", len(lines))
