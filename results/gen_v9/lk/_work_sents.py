# -*- coding: utf-8 -*-
import re, sys, io
sys.path.insert(0, r'D:\My World\Study\项目\文风\code')
sys.stdout.reconfigure(encoding='utf-8', errors='replace')
import apply_plan as A
import path_check as P
import json

base = r'D:\My World\Study\项目\文风\results\gen_v9\a34a\sc2.md'
t = open(base, encoding='utf-8-sig').read()
paras = [x for x in t.split('\n') if x.strip()]
tot = 0
for pi, p in enumerate(paras):
    sents = A.split_keep(p)
    for s in sents:
        tot += 1
        c = s.count('，')
        flag = ' <<' if c > 6 else ''
        print('%2d.%02d [%2d] %s%s' % (pi+1, tot, c, s, flag))
print('sentences(split_keep)=', tot, 'paras=', len(paras))
print('comma per sentence counts:', [sum(1 for _ in re.finditer('，', s)) for p in paras for s in A.split_keep(p)])
