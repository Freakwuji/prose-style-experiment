# -*- coding: utf-8 -*-
import re, sys
p = sys.argv[1]
t = open(p, encoding='utf-8-sig').read()
paras = [x for x in t.split('\n') if x.strip()]
print('paras', len(paras), [len(re.findall(r'[\u4e00-\u9fff]', x)) for x in paras])
han = len(re.findall(r'[\u4e00-\u9fff]', t))
print('han', han)
body = re.sub(r'([。！？!?…]+[\u201d]?)', r'\1\n', t)
sents = [s.strip() for s in body.split('\n') if s.strip()]
lens = [len(re.findall(r'[\u4e00-\u9fff]', s)) for s in sents]
print('nsent', len(lens), 'avg', round(sum(lens)/len(lens), 2), 'min', min(lens), 'max', max(lens))
print(lens)
quotes = re.findall('\u201c(.*?)\u201d', t)
qh = sum(len(re.findall(r'[\u4e00-\u9fff]', q)) for q in quotes)
print('dialogue han', qh, 'ratio', round(qh/han*100, 2))
print('comma per sent', round(t.count('\uff0c')/len(sents), 2))
print('ellipsis', t.count('\u2026\u2026'), 'q', t.count('\uff1f'), 'excl', t.count('\uff01'))
print('ascii', len(re.findall(r'[A-Za-z0-9]', t)))
