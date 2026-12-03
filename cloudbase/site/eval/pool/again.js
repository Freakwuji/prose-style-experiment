/* 池页「再来一套」按钮：让同一个评者可以连续做多套（实际找不到很多人时靠这个攒数据）。
 *
 * 为什么不是一个链接了事：完成页是 JS 动态渲染的，且评者不知道还有别的套题。
 * 这里监听 DOM，一旦出现「已完成」，就挂上按钮 → 回入口页（?again=1 换下一套，uid 不变）。
 * uid 不变的目的是**同人重复可被统计识别**（报表里会给出票数 / 独立评者数），
 * 而不是伪装成不同的人。
 */
(function () {
  'use strict';
  var NV = 20;
  function current() {
    try { return parseInt(localStorage.getItem('wf_pool_round') || '0', 10) || 0; } catch (e) { return 0; }
  }
  function mount() {
    var app = document.getElementById('app') || document.body;
    if (!app || document.getElementById('againWrap')) return;
    var txt = app.textContent || '';
    if (txt.indexOf('已完成') < 0 && txt.indexOf('已经完成了') < 0) return;
    var done = current() + 1;
    var wrap = document.createElement('div');
    wrap.id = 'againWrap';
    wrap.className = 'btns';
    wrap.style.cssText = 'margin:18px 0 0';
    if (done < NV) {
      var a = document.createElement('a');
      a.className = 'btn primary';
      a.href = '../?again=1';
      a.textContent = '再来一套（第 ' + (done + 1) + ' / ' + NV + ' 套）';
      a.style.cssText = 'display:inline-block;padding:12px 18px;border-radius:10px;text-decoration:none';
      wrap.appendChild(a);
    } else {
      var b = document.createElement('a');
      b.className = 'btn';
      b.href = '../?new=1&reset=1';
      b.textContent = '全部 ' + NV + ' 套已完成，换新身份再来一轮';
      b.style.cssText = 'display:inline-block;padding:12px 18px;border-radius:10px;text-decoration:none';
      wrap.appendChild(b);
    }
    app.appendChild(wrap);
  }
  setInterval(mount, 700);
  document.addEventListener('DOMContentLoaded', mount);
})();
