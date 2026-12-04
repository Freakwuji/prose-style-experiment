import re, sys

def han_only(p):
    t = open(p, encoding='utf-8').read()
    return ''.join(re.findall(r'[\u4e00-\u9fff]', t))

a, b = sys.argv[1], sys.argv[2]
ha, hb = han_only(a), han_only(b)
print('orig han:', len(ha), 'new han:', len(hb), 'identical:', ha == hb)
if ha != hb:
    import difflib
    sm = difflib.SequenceMatcher(None, ha, hb)
    for tag, i1, i2, j1, j2 in sm.get_opcodes():
        if tag != 'equal':
            print(tag, repr(ha[max(0,i1-15):i2+15]), '->', repr(hb[max(0,j1-15):j2+15]))

# quote balance per paragraph
for p in (a, b):
    t = open(p, encoding='utf-8').read()
    paras = [x.strip() for x in re.split(r'\n\s*\n', t.strip()) if x.strip()]
    print(p, 'paras', len(paras))
    for i, para in enumerate(paras, 1):
        if para.count('“') != para.count('”'):
            print('  unbalanced para', i, 'open', para.count('“'), 'close', para.count('”'))

# per-paragraph punctuation deltas
def pcount(t):
    s = set('，。？！；：、“”「」…—')
    return sum(1 for c in t if c in s)
for p in (a, b):
    t = open(p, encoding='utf-8').read()
    paras = [x.strip() for x in re.split(r'\n\s*\n', t.strip()) if x.strip()]
    print(p, 'per-para punct', [pcount(x) for x in paras])
