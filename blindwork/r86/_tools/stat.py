# -*- coding: utf-8 -*-
import re, sys
p = sys.argv[1]
t = open(p, encoding='utf-8-sig').read()
n = len(re.findall(r'[\u4e00-\u9fff]', t))
ks = ['的','是','不','了','这','那','中','就','过','上','之','两','着','里','得','把','她','以','，','。','：']
print('汉字', n)
print(' '.join(f'{k}{t.count(k)}' for k in ks))
paras = [s for s in t.split('\n') if s.strip()]
for i, s in enumerate(paras, 1):
    body = re.sub(r'[“”]', '', s)
    sents = [x for x in re.split(r'(?<=[。！？…])', body) if x.strip()]
    lens = [len(re.findall(r'[\u4e00-\u9fff]', x)) for x in sents]
    print(f'P{i} 汉字{len(re.findall(r"[\u4e00-\u9fff]", s))} 句 {lens}')
sp = re.findall(r'“([^”]*)”', t)
print('引语字数', sum(len(re.findall(r'[\u4e00-\u9fff]', x)) for x in sp), '占比 %.1f%%' % (100.0 * sum(len(re.findall(r'[\u4e00-\u9fff]', x)) for x in sp) / n))
