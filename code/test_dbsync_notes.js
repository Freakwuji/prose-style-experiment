/**
 * dbsync.js 的单测：段评（note_a/note_b）到底有没有进发件箱。
 *
 * 为什么需要它：h6 那一轮「段评 0 条」，根因是页面 `done()` 兜底没带 notes。
 * 当时只修了页面、验了数据库字段，**页面到发件箱这一段没有测试**——于是同类 bug 修了两次。
 * 本文件用 node 的 vm 造一个假浏览器（localStorage / document / window），
 * 直接执行 `cloudbase/site/dbsync.js` 的**真实源码**，再检查它写进发件箱的内容。
 *
 * 跑法：node code/test_dbsync_notes.js
 */
const fs = require('fs');
const path = require('path');
const vm = require('vm');

const SRC = path.join(__dirname, '..', 'cloudbase', 'site', 'dbsync.js');
const src = fs.readFileSync(SRC, 'utf8');

function makeSandbox() {
  const store = {};
  const el = () => ({
    src: '', async: false, onload: null, onerror: null,
    setAttribute() {}, addEventListener() {}, appendChild() {},
  });
  const document = {
    head: { appendChild() {} },
    createElement: el,
    addEventListener() {},
    visibilityState: 'visible',
  };
  const window = {
    addEventListener() {},
    // 故意不给 cloudbase：让 SDK 加载停在「待发」状态，方便读发件箱
  };
  const sandbox = {
    window, document,
    localStorage: {
      getItem: (k) => (k in store ? store[k] : null),
      setItem: (k, v) => { store[k] = String(v); },
    },
    setTimeout: () => 0,
    Promise, JSON, Math, String, console,
    __store: store,
  };
  sandbox.window.localStorage = sandbox.localStorage;
  sandbox.window.document = document;
  vm.createContext(sandbox);
  vm.runInContext(src, sandbox, { filename: 'dbsync.js' });
  return sandbox;
}

function outbox(sandbox) {
  const raw = sandbox.__store['wf_anno_sync_v1'];
  if (!raw) return [];
  return JSON.parse(raw).out || [];
}

let pass = 0, fail = 0;
function check(name, cond, extra) {
  if (cond) { pass++; console.log('  ✓ ' + name); }
  else { fail++; console.log('  ✗ ' + name + (extra === undefined ? '' : '  → ' + JSON.stringify(extra))); }
}

console.log('dbsync.js 段评单测（真源码 + 假浏览器）\n');

// 1 段评原样进发件箱
{
  const sb = makeSandbox();
  sb.window.WFDB.bind({ tag: 't1', uid: 'u1' });
  sb.window.WFDB.pushAnswers([{
    item: 'p1', pick: '甲', ord: 0, ms: 1234,
    note: '', note_a: '甲段太整齐了，像模板', note_b: '乙段有口语感',
  }]);
  const out = outbox(sb);
  console.log('① 段评进发件箱');
  check('发件箱有 1 条', out.length === 1, out.length);
  const row = (out[0] || {}).row || {};
  check('note_a 原样保留', row.note_a === '甲段太整齐了，像模板', row.note_a);
  check('note_b 原样保留', row.note_b === '乙段有口语感', row.note_b);
  check('ord=0 存成 0 而不是 null', row.ord === 0, row.ord);
  check('表名是 eval_answers', out[0].tbl === 'eval_answers', out[0].tbl);
}

// 2 超长截断（后端列宽 300）
{
  const sb = makeSandbox();
  sb.window.WFDB.bind({ tag: 't2', uid: 'u2' });
  sb.window.WFDB.pushAnswers([{ item: 'p1', pick: '乙', ord: 1, ms: 1, note_a: '字'.repeat(400) }]);
  const row = outbox(sb)[0].row;
  console.log('\n② 超长截断');
  check('note_a 截到 300 字', row.note_a.length === 300, row.note_a.length);
  check('缺省 note_b 存空串而不是 undefined', row.note_b === '', row.note_b);
}

// 3 幂等：同一份答案推两次只入一条
{
  const sb = makeSandbox();
  sb.window.WFDB.bind({ tag: 't3', uid: 'u3' });
  const one = { item: 'p1', pick: '甲', ord: 0, ms: 10, note_a: 'A', note_b: 'B' };
  sb.window.WFDB.pushAnswers([one]);
  sb.window.WFDB.pushAnswers([one]);
  console.log('\n③ 幂等');
  check('重复推送只留 1 条', outbox(sb).length === 1, outbox(sb).length);
}

// 4 交卷兜底：四题一次性重推（h6 就是死在这一步上）
{
  const sb = makeSandbox();
  sb.window.WFDB.bind({ tag: 't4', uid: 'u4' });
  const ans = [
    { pid: 'p1', pick: '甲', order: 0, ms: 900, notes: { '甲': '甲一', '乙': '乙一' } },
    { pid: 'p2', pick: '乙', order: 1, ms: 800, notes: { '甲': '甲二' } },
    { pid: 'p3', pick: '甲', order: 2, ms: 700, notes: {} },
  ];
  // 复刻页面 done() 里的映射（与 eval/h6、make_eval_page.py 中的写法一致）
  sb.window.WFDB.pushAnswers(ans.map(a => ({
    item: a.pid, pick: a.pick, ord: a.order, ms: a.ms, note: a.note,
    note_a: ((a.notes || {})['甲'] || ''), note_b: ((a.notes || {})['乙'] || ''),
  })));
  const out = outbox(sb);
  console.log('\n④ 交卷兜底映射（四题重推）');
  check('三条都在', out.length === 3, out.length);
  check('p1 两个段评都在', out[0].row.note_a === '甲一' && out[0].row.note_b === '乙一',
    [out[0].row.note_a, out[0].row.note_b]);
  check('p2 只有甲侧，乙侧为空串', out[1].row.note_a === '甲二' && out[1].row.note_b === '',
    [out[1].row.note_a, out[1].row.note_b]);
  check('p3 没写段评也入一条（判断本身要留）', out[2].row.note_a === '' && out[2].row.note_b === '',
    [out[2].row.note_a, out[2].row.note_b]);
}

// ⑤ 旧版单栏 note 仍兼容
{
  const sb = makeSandbox();
  sb.window.WFDB.bind({ tag: 't5', uid: 'u5' });
  sb.window.WFDB.pushAnswers([{ item: 'p1', pick: '甲', ord: 0, ms: 5, note: '整体印象'.repeat(60) }]);
  const row = outbox(sb)[0].row;
  console.log('\n⑤ 旧单栏 note 兼容');
  check('note 截到 200 字', row.note.length === 200, row.note.length);
}

// ⑥ 直接执行**页面里的**那段映射（不是手抄一份）
//    上一项用的是我手写的映射；页面若哪天又被改回去，只有这一项拦得住。
{
  console.log('\n⑥ 页面 done() 的真实映射（从生成物里抽表达式执行）');
  const pages = ['cloudbase/site/eval/h7/index.html', 'cloudbase/site/eval/h6/index.html'];
  for (const rel of pages) {
    const f = path.join(__dirname, '..', rel);
    if (!fs.existsSync(f)) { console.log('  - ' + rel + ' 不存在，跳过'); continue; }
    const html = fs.readFileSync(f, 'utf8');
    const at = html.indexOf('WFDB.pushAnswers(st.ans.map');
    if (at < 0) { check(rel + ' 找到 done() 映射', false); continue; }
    const end = html.indexOf(';', at);
    const expr = html.slice(at, end).replace('WFDB.pushAnswers', '__capture');
    const captured = [];
    const sandbox = {
      st: {
        ans: [
          { pid: 'p1', pick: '甲', order: 0, ms: 900, note: '', notes: { '甲': '甲一', '乙': '乙一' } },
          { pid: 'p2', pick: '乙', order: 1, ms: 800, note: '整段像机器', notes: { '甲': '甲二' } },
        ],
      },
      __capture: (rows) => captured.push(...rows),
      String, Array, Object, Math,
    };
    vm.createContext(sandbox);
    try {
      vm.runInContext(expr, sandbox, { filename: rel });
    } catch (e) {
      check(rel + ' 表达式可执行', false, String(e.message));
      continue;
    }
    const ok = captured.length === 2
      && captured[0].note_a === '甲一' && captured[0].note_b === '乙一'
      && captured[1].note_a === '甲二' && captured[1].note_b === ''
      && captured[1].note === '整段像机器';
    check(path.basename(path.dirname(rel)) + ' 的 done() 带 note_a/note_b', ok, captured);
  }
}

console.log('\n结果：通过 %d，失败 %d', pass, fail);
process.exit(fail ? 1 : 0);
