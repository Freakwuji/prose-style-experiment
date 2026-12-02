# -*- coding: utf-8 -*-
import re, sys
p = sys.argv[1]
t = open(p, encoding='utf-8-sig').read()
paras = [s for s in t.split('\n') if s.strip()]
for i, s in enumerate(paras, 1):
    body = re.sub(r'[“”]', '', s)
    sents = [x for x in re.split(r'(?<=[。！？…])', body) if x.strip()]
    lens = [len(re.findall(r'[\u4e00-\u9fff]', x)) for x in sents]
    hits = []
    for ch in ['上', '把', '着', '之', '那', '两', '过']:
        for m in re.finditer(ch, s):
            hits.append(ch + ':' + s[max(0, m.start() - 4):m.start() + 5])
    print(f'P{i} 句 {lens}')
    if hits:
        print('   ' + ' | '.join(hits))
