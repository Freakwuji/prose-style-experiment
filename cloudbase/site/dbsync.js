/* 点评同步：懒加载 CloudBase JS SDK v3 → 匿名登录 → 逐条写入 public.eval_annotations。
 *
 * 设计原则（与人评页一致）：
 *   · **结果码仍是权威通道**；这里只做「顺手存一份到库里」，任何失败都静默，
 *     页面绝不因为网络或登录问题卡住评者；
 *   · SDK 体积 ~1MB，只在第一次划线的**那一刻**才加载，首屏不受影响；
 *   · 同一句同一条想法在一个会话里只写一次（按 k|i|comment 去重）。
 *
 * 表结构见 results/db/eval_annotations.sql；RLS 只允许 anon INSERT。
 */
(function () {
  'use strict';
  var SDK = '/sdk/cloudbase3.js';
  var ENV = 'uniform-porpoise-d3eeynv71aaeb6f';
  var REGION = 'ap-shanghai';

  var meta = { tag: '', uid: '' };
  var app = null, db = null, ready = false, starting = false, failed = false;
  var pending = [], seen = {}, stats = { sent: 0, fail: 0 };

  function start() {
    if (ready || starting || failed) return;
    starting = true;
    if (window.cloudbase) return init();
    var s = document.createElement('script');
    s.src = SDK; s.async = true;
    s.onload = init;
    s.onerror = function () { starting = false; failed = true; };
    document.head.appendChild(s);
  }

  function init() {
    try {
      app = window.cloudbase.init({ env: ENV, region: REGION });
      db = app.rdb();
      var p = app.auth.signInAnonymously();
      Promise.resolve(p).then(function (r) {
        if (r && r.error) throw r.error;
        ready = true;
        flush();
      }).catch(function () { starting = false; failed = true; });
    } catch (e) { starting = false; failed = true; }
  }

  function flush() {
    if (!ready) return;
    while (pending.length) insert(pending.shift());
  }

  function insert(it) {
    var k = String(it.k || '').split('|');
    var row = {
      tag: meta.tag || '?',
      uid: meta.uid || 'anon',
      item: k[0] || '',
      side: k[1] || '',
      start_off: it.s | 0,
      end_off: it.e | 0,
      sent_text: String(it.t || '').slice(0, 300),
      comment: it.c === '' ? null : String(it.c).slice(0, 300),
      kind: it.c === '' ? 'mark' : 'comment'
    };
    try {
      var p = db.from('eval_annotations').insert(row);
      Promise.resolve(p).then(function (r) {
        if (r && r.error) stats.fail++; else stats.sent++;
      }).catch(function () { stats.fail++; });
    } catch (e) { stats.fail++; }
  }

  function push(entries) {
    if (!entries || !entries.length) return;
    entries.forEach(function (e) {
      var cs = (e.c && e.c.length) ? e.c : [''];
      cs.forEach(function (c) {
        var key = e.k + '|' + e.s + '|' + e.e + '|' + c;
        if (seen[key]) return;
        seen[key] = 1;
        pending.push({ k: e.k, s: e.s, e: e.e, t: e.t, c: c });
      });
    });
    start();
  }

  window.WFDB = {
    bind: function (o) { meta.tag = (o && o.tag) || ''; meta.uid = (o && o.uid) || ''; },
    push: push,
    stats: stats,
    state: function () { return ready ? 'ready' : (failed ? 'unavailable' : (starting ? 'loading' : 'idle')); }
  };
})();
