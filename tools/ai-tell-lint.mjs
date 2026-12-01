import fs from 'node:fs';
import path from 'node:path';

const BOOK = 'D:/My World/Fictions/无机神皇/novels/无机神皇';
const SAMPLE = 'D:/My World/Study/项目/文风/tools/data/llm-sample.txt';

const stripHash = (t) => t.replace(/^#.*$/gm, '');
const chars = (s) => s.replace(/\s/g, '').length;
const per1k = (n, t) => +(1000 * n / Math.max(1, chars(t))).toFixed(2);

// ---------- 词表（中西两套，取公开 tells 目录的交集） ----------
const AI_WORDS = [
  '首先', '其次', '最后', '总之', '总的来说', '综上所述', '由此可见', '不难看出',
  '值得注意的是', '值得一提的是', '与此同时', '此外', '更重要的是', '换言之',
  '深刻地', '至关重要', '不可或缺', '举足轻重', '不仅仅是', '更是', '不再是',
  '仿佛', '宛如', '如同一幅', '无声地', '不由自主', '不禁', '不由得',
  '空气凝固', '死一般的寂静', '五味杂陈', '不寒而栗', '心头一紧', '瞳孔一缩',
  '嘴角勾起', '微微一笑', '深吸一口气', '沉声道', '淡淡道',
];
const ABSTRACT = ['意义', '价值', '本质', '深层', '维度', '层面', '体系', '生态', '赋能', '范式', '格局', '底蕴'];
const SENSE = ['看', '听', '闻', '冷', '热', '疼', '痛', '味道', '声音', '光', '腥', '痒', '烫', '湿', '黏'];

const lines = (t) => stripHash(t).split(/\r?\n/);

function sentences(t) {
  return stripHash(t).split(/\r?\n/)
    .flatMap(p => p.split(/(?<=[。！？…])/))
    .map(s => s.trim())
    .filter(s => chars(s) > 0);
}

function paragraphs(t) {
  return stripHash(t).split(/\r?\n/).map(s => s.trim()).filter(s => chars(s) > 0 && !/^\[/.test(s));
}

function std(a) {
  const m = a.reduce((x, y) => x + y, 0) / a.length;
  return Math.sqrt(a.reduce((s, x) => s + (x - m) ** 2, 0) / a.length);
}

function lint(name, text) {
  const S = sentences(text);
  const P = paragraphs(text);
  const lens = S.map(chars);
  const mean = lens.reduce((a, b) => a + b, 0) / lens.length;
  const sd = std(lens);
  const uniq = new Set();
  for (const line of lines(text)) for (const w of AI_WORDS) if (line.includes(w)) uniq.add(w);

  const triad = (text.match(/[^，。；\n]{1,8}、[^，。；\n]{1,8}、[^，。；\n]{1,8}/g) || []).length;
  const negAss = (text.match(/不是[^。！？\n]{1,25}(——|，|；)是/g) || []).length;
  const notOnly = (text.match(/不仅[^。！？\n]{1,30}(而且|更是|还)/g) || []).length;
  const abstractHits = ABSTRACT.reduce((n, w) => n + (text.split(w).length - 1), 0);
  const senseHits = SENSE.reduce((n, w) => n + (text.split(w).length - 1), 0);

  const headJudge = P.filter(p => /^(这|那|它|正是|所谓|或许)/.test(p) || p.slice(0, 12).includes('是') ).length;
  const tailSum = P.filter(p => /(这正是|这就是|也正是|毕竟|终究|某种意义上|说到底|无论如何)[^。！？]{0,20}。?$/.test(p)).length;
  const md = (text.match(/\*\*|^#{1,6}\s|^\s*[-*]\s/mg) || []).length;

  return {
    name,
    chars: chars(text),
    句数: S.length,
    均句长: +mean.toFixed(1),
    句长CV: +(sd / mean).toFixed(2),
    '≤8字%': +(100 * lens.filter(x => x <= 8).length / S.length).toFixed(1),
    '≥40字%': +(100 * lens.filter(x => x >= 40).length / S.length).toFixed(1),
    '独立成段%': +(100 * P.filter(p => S.includes(p) && chars(p) <= 20).length / P.length).toFixed(1),
    破折号: per1k((text.match(/——/g) || []).length, text),
    省略号: per1k((text.match(/……/g) || []).length, text),
    引号: per1k((text.match(/[“「]/g) || []).length, text),
    '不是…是': negAss,
    '不仅…更': notOnly,
    三连枚举: triad,
    AI词种类: uniq.size,
    AI词密度: per1k(AI_WORDS.reduce((n, w) => n + (text.split(w).length - 1), 0), text),
    抽象词密度: per1k(abstractHits, text),
    感官词密度: per1k(senseHits, text),
    '段首判断句%': +(100 * headJudge / P.length).toFixed(1),
    '段尾总结腔%': +(100 * tailSum / P.length).toFixed(1),
    markdown残留: md,
  };
}

// ---------- 定位命中行（只对译文/样例用） ----------
function hits(name, text) {
  const out = [];
  lines(text).forEach((l, i) => {
    const w = AI_WORDS.filter(x => l.includes(x));
    const bad = [];
    if (/不是[^。！？]{1,25}(——|，|；)是/.test(l)) bad.push('不是…是');
    if (/……|——/.test(l)) bad.push('长停顿标点');
    if (w.length) bad.push('AI词:' + w.join('/'));
    if (bad.length) out.push(`${name} L${i + 1} [${bad.join(' ')}] ${l.slice(0, 46)}`);
  });
  return out;
}

const bookText = fs.readdirSync(BOOK).filter(f => f.endsWith('.md')).sort()
  .map(f => fs.readFileSync(path.join(BOOK, f), 'utf8')).join('\n\n');

const sampleText = fs.readFileSync(SAMPLE, 'utf8');
console.table([lint('LLM样例', sampleText), lint('本书正文8章', bookText)]);
console.log('\n--- 样例逐行命中 ---');
console.log(hits('样例', sampleText).join('\n'));
console.log('\n--- 正文逐行命中（前15条）---');
console.log(hits('正文', bookText).slice(0, 15).join('\n'));
