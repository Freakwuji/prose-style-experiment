/* 点评同步：CloudBase JS SDK v3 → 匿名登录 → 逐条写入 public.eval_annotations。
 *
 * 三条规矩（2026-12-03 修复「4 条点评只进 1 条」之后定的）：
 *   1. **先入发件箱，再发网络**：每条点评先落到 localStorage 的 outbox，成功后从 outbox 删除；
 *      刷新、关页、断网都不丢，下次打开继续发（幂等由 done 集合保证，不重复入库）。
 *   2. **串行发**：一次只 POST 一条，成功再发下一条。之前并发 4 条被网关吞掉 3 条。
 *   3. **失败静默**：页面照常用结果码；网络/登录/权限任何一步坏了都只是「库里少一份」。
 *
 * 表结构见 results/db/eval_annotations.sql；RLS 只允许 anon INSERT。
 */
(function () {
  'use strict';
  var SDK = '/sdk/cloudbase3.js';
  var ENV = 'uniform-porpoise-d3eeynv71aaeb6f';
  var REGION = 'ap-shanghai';
  var LS = 'wf_anno_sync_v1';

  var meta = { tag: '', uid: '' };
  var app = null, db = null, ready = false, starting = false, failed = false, busy = false;
  var out = [], done = {}, doneOrder = [];
  var stats = { sent: 0, fail: 0, pending: 0 };

  // ---- 发件箱持久化 ----
  function load() {
    try {
      var s = JSON.parse(localStorage.getItem(LS) || 'null');
      if (s && s.out) out = s.out;
      if (s && s.done) done = s.done;
      if (s && s.doneOrder) doneOrder = s.doneOrder;
    } catch (e) { out = []; done = {}; doneOrder = []; }
  }
  function save() {
    // 控制体积：done 只留最近 2000 条，out 最多 300 条
    while (doneOrder.length > 2000) { var k = doneOrder.shift(); delete done[k]; }
    if (out.length > 300) out = out.slice(-300);
    stats.pending = out.length;
    try { localStorage.setItem(LS, JSON.stringify({ out: out, done: done, doneOrder: doneOrder })); } catch (e) {}
  }
  function hash(s) {
    var h = 2166136261;
    for (var i = 0; i < s.length; i++) { h ^= s.charCodeAt(i); h = Math.imul(h, 16777619); }
    return (h >>> 0).toString(36);
  }
  function itemId(e, c) { return e.k + '|' + e.s + '|' + e.e + '|' + hash(String(c || '')); }

  // ---- SDK ----
  function ensure() {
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
      Promise.resolve(app.auth.signInAnonymously()).then(function (r) {
        if (r && r.error) throw r.error;
        ready = true; starting = false; flush();
      }).catch(function () { starting = false; failed = true; });
    } catch (e) { starting = false; failed = true; }
  }

  // ---- 发送（串行） ----
  function row(it) {
    var k = String(it.k || '').split('|');
    return {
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
  }
  function flush() {
    if (!ready || busy) return;
    if (!out.length) { save(); return; }
    busy = true;
    var it = out[0];
    var p;
    try { p = db.from('eval_annotations').insert(row(it)); }
    catch (e) { p = Promise.reject(e); }
    Promise.resolve(p).then(function (r) {
      if (r && r.error) throw r.error;
      // 成功：移出发件箱，记入 done
      out.shift();
      if (!done[it.id]) { done[it.id] = 1; doneOrder.push(it.id); }
      stats.sent++;
      save();
    }).catch(function () {
      stats.fail++;
      it.tries = (it.tries || 0) + 1;
      if (it.tries >= 3) { out.shift(); }   // 三次不成，放弃这条，别堵住后面的
      save();
    }).then(function () {
      busy = false;
      setTimeout(flush, 120);
    });
  }

  function push(entries) {
    if (!entries || !entries.length) return;
    var added = 0;
    entries.forEach(function (e) {
      var cs = (e.c && e.c.length) ? e.c : [''];
      cs.forEach(function (c) {
        var id = itemId(e, c);
        if (done[id]) return;
        for (var i = 0; i < out.length; i++) if (out[i].id === id) return;
        out.push({ id: id, k: e.k, s: e.s | 0, e: e.e | 0, t: e.t || '', c: c, tries: 0 });
        added++;
      });
    });
    if (!added) return;
    save();
    ensure();
    if (ready) flush();
  }

  load();
  window.WFDB = {
    bind: function (o) {
      meta.tag = (o && o.tag) || '';
      meta.uid = (o && o.uid) || '';
      ensure();
    },
    push: push,
    stats: stats,
    state: function () {
      return ready ? 'ready' : (failed ? 'unavailable' : (starting ? 'loading' : 'idle'));
    },
    pending: function () { return out.length; }
  };
  // 关页前尽力再发一条
  document.addEventListener('visibilitychange', function () {
    if (document.visibilityState === 'hidden') flush();
  });
  window.addEventListener('pagehide', function () { flush(); });
})();
