# -*- coding: utf-8 -*-
"""人评页的「划线点评」引擎（句级标记 + 想法），供两个生成器内联。

设计参考微信读书：
  · 点一下任意句子 = 划线（黄色高亮），再点可写「想法」；
  · 有想法的句子右上角带数字角标；
  · 底部弹出面板：原句 + 已有想法 + 输入框（仅划线 / 写下想法 / 取消划线）；
  · 右下角悬浮「我的划线」抽屉：按组汇总，可一键复制全部点评。

约束：
  · 不依赖任何外部库、不发网络请求（本环境没有可用的浏览器端写库通道）；
  · 数据落在页面自己的 localStorage 里（键由页面决定），并随结果码回传；
  · 引擎只认「一段原文 + 一个 key」，两段页与四选一页共用。

用法（生成器里）：
    from anno_ui import ANNO_CSS, ANNO_JS
    ... HTML.replace("__ANNO_CSS__", ANNO_CSS).replace("__ANNO_JS__", ANNO_JS)
页面侧：
    ANNO.init({st: st, save: function(){save(st);}, tag: D.tag});
    ANNO.mount(el, 'p1|甲', '第1组·甲', rawText);
    ANNO.dump()   // → [{k,i,t,c:[...]}]
"""
from __future__ import annotations

ANNO_CSS = r"""
.an-s{cursor:pointer;border-radius:3px;transition:background .12s}
.an-s:hover{background:#f2f4f7}
.an-s.an-on{background:#fff2a8;box-shadow:inset 0 -2px 0 #e8c547}
.an-s.an-sel{background:#fff7cc;box-shadow:inset 0 -2px 0 #e8c547;outline:1px dashed #e8c547;outline-offset:1px}
.an-s.an-on[data-n]:after{content:attr(data-n);font-size:10px;line-height:1;color:#fff;background:#e8a33d;
 border-radius:999px;padding:2px 4px;margin-left:2px;vertical-align:super;font-family:-apple-system,sans-serif}
.an-root{position:fixed;inset:0;z-index:9000;display:none}
.an-root.an-open{display:block}
.an-mask{position:absolute;inset:0;background:rgba(15,18,25,.38)}
.an-sheet{position:absolute;left:0;right:0;bottom:0;background:#fff;border-radius:16px 16px 0 0;
 padding:12px 16px calc(14px + env(safe-area-inset-bottom));max-height:66vh;overflow:auto;
 box-shadow:0 -8px 34px rgba(0,0,0,.16);animation:anUp .2s ease}
@keyframes anUp{from{transform:translateY(14px);opacity:.6}to{transform:none;opacity:1}}
@media (min-width:760px){
 .an-sheet{left:50%;right:auto;bottom:26px;width:560px;transform:translateX(-50%);border-radius:14px}
 @keyframes anUp{from{transform:translate(-50%,14px);opacity:.6}to{transform:translate(-50%,0);opacity:1}}
}
.an-head{display:flex;align-items:center;justify-content:space-between;gap:8px;margin-bottom:8px}
.an-which{font-size:12px;color:#6b6b73;letter-spacing:.04em}
.an-x{border:0;background:#f2f3f5;border-radius:999px;padding:5px 12px;font-size:13px;cursor:pointer;color:#444}
.an-q{font-size:14px;line-height:1.7;color:#333;background:#fafafa;border-left:3px solid #e8c547;
 border-radius:6px;padding:8px 10px;margin:2px 0 10px;max-height:22vh;overflow:auto;white-space:pre-wrap}
.an-lst{margin:2px 0 4px}
.an-c{background:#fbfbfc;border:1px solid #eee;border-radius:10px;padding:8px 10px;margin:6px 0;font-size:14px;line-height:1.65}
.an-c .an-who{font-size:11px;color:#0f62fe;margin-right:6px}
.an-c .an-rm{float:right;border:0;background:none;color:#b42318;font-size:12px;cursor:pointer}
.an-empty{font-size:13px;color:#9a9aa2;margin:6px 0}
.an-ta{width:100%;min-height:62px;border:1px solid #e3e3e8;border-radius:10px;padding:9px 10px;
 font:14px/1.6 inherit;margin-top:6px;resize:vertical}
.an-acts{display:flex;gap:8px;margin-top:8px}
.an-btn{flex:1;border:1px solid #e3e3e8;background:#fff;border-radius:10px;padding:11px 8px;
 font-size:14px;font-weight:600;cursor:pointer;color:#1b1b1f}
.an-btn.an-primary{background:#0f62fe;border-color:#0f62fe;color:#fff}
.an-btn.an-danger{color:#b42318;flex:0 0 auto;padding-left:14px;padding-right:14px}
.an-fab{position:fixed;right:14px;bottom:16px;z-index:8800;border:1px solid #e3e3e8;background:#fff;
 border-radius:999px;padding:10px 15px;font-size:13px;font-weight:600;color:#1b1b1f;cursor:pointer;
 box-shadow:0 4px 16px rgba(0,0,0,.12)}
.an-fab b{color:#0f62fe;margin-left:4px}
.an-panel{position:fixed;inset:0;z-index:9100;display:none;background:rgba(15,18,25,.38)}
.an-panel.an-open{display:block}
.an-pbox{position:absolute;left:0;right:0;bottom:0;background:#fff;border-radius:16px 16px 0 0;
 max-height:82vh;display:flex;flex-direction:column;padding:12px 16px calc(14px + env(safe-area-inset-bottom))}
@media (min-width:760px){.an-pbox{left:50%;right:auto;bottom:26px;width:600px;transform:translateX(-50%);border-radius:14px}}
.an-pbody{overflow:auto;margin:4px 0 8px}
.an-grp{font-size:12px;color:#6b6b73;margin:12px 0 4px;letter-spacing:.04em}
.an-row{border:1px solid #eee;border-radius:10px;padding:8px 10px;margin:5px 0;cursor:pointer;background:#fcfcfd}
.an-row:active{background:#f6f7f9}
.an-row .an-rt{font-size:13px;color:#333;line-height:1.55}
.an-row .an-rc{font-size:12px;color:#0f62fe;margin-top:2px}
.an-toast{position:fixed;left:50%;bottom:96px;transform:translateX(-50%);background:rgba(25,28,35,.9);
 color:#fff;font-size:13px;border-radius:999px;padding:8px 16px;z-index:9500;opacity:0;
 transition:opacity .18s;pointer-events:none}
.an-toast.an-show{opacity:1}
body.an-lock{overflow:hidden}
"""

ANNO_JS = r"""
(function(){
  'use strict';
  var ST=null, SAVE=function(){}, TAG='', BOX={}, LAB={}, cur=null, curSp=null, sheet=null, fab=null, panel=null, toastEl=null, SYNC=null;

  function esc(s){return String(s).replace(/[&<>"]/g,function(c){
    return {'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c];});}
  function all(){ if(!ST.anno) ST.anno={}; return ST.anno; }
  function peek(key){ return all()[key]||{}; }
  function bk(key){ var a=all(); if(!a[key]) a[key]={}; return a[key]; }
  // 本地先存，再尽力同步给服务端（没有窗口/离线时静默失败）
  function persist(key,i){
    try{ SAVE(); }catch(e){}
    if(SYNC){
      var e = key && i!=null ? peek(key)[i] : null;
      try{ SYNC(key && i!=null ? [{k:key,i:i,t:(e&&e.t)||'',c:((e&&e.c)||[]).map(function(x){return x.t;})}] : []); }catch(e2){}
    }
  }

  // 断句：以 。！？…!? 与换行为界，收尾的引号/括号跟着前一句走
  function sents(t){
    var out=[], n=t.length, start=0, i=0, TAIL='。！？…!?"\u201d\u300d\u300f\u2019\uff09)';
    while(i<n){
      var ch=t.charAt(i);
      if(ch==='\n'){ if(i>start && t.slice(start,i).trim()) out.push([start,i]); start=i+1; i++; continue; }
      if('。！？…!?'.indexOf(ch)>=0){
        var j=i+1;
        while(j<n && TAIL.indexOf(t.charAt(j))>=0) j++;
        if(j>start && t.slice(start,j).trim()) out.push([start,j]);
        start=j; i=j; continue;
      }
      i++;
    }
    if(n>start && t.slice(start,n).trim()) out.push([start,n]);
    return out;
  }

  function render(key){
    var box=BOX[key]; if(!box) return;
    var t=box.getAttribute('data-raw')||'', ss=sents(t), b=peek(key), out='', pos=0, k;
    for(k=0;k<ss.length;k++){
      if(ss[k][0]>pos) out+=esc(t.slice(pos,ss[k][0]));
      var a=b[k], n=(a&&a.c)?a.c.length:0;
      out+='<span class="an-s'+(a?' an-on':'')+'" data-i="'+k+'"'+(n?' data-n="'+n+'"':'')+'>'
         + esc(t.slice(ss[k][0],ss[k][1])) + '</span>';
      pos=ss[k][1];
    }
    if(pos<t.length) out+=esc(t.slice(pos));
    box.innerHTML=out;
    if(cur && cur.key===key){
      curSp=box.querySelector('.an-s[data-i="'+cur.i+'"]');
      if(curSp && curSp.classList) curSp.classList.add('an-sel');
    }
  }

  function paintFab(){
    if(!fab) return;
    var a=all(), n=0, k;
    for(k in a){ if(a.hasOwnProperty(k)) n+=Object.keys(a[k]||{}).length; }
    fab.innerHTML='我的划线<b>'+n+'</b>';
    fab.style.display=n?'block':'none';
  }

  function toast(msg){
    if(!toastEl){ toastEl=document.createElement('div'); toastEl.className='an-toast'; document.body.appendChild(toastEl); }
    toastEl.textContent=msg; toastEl.classList.add('an-show');
    clearTimeout(toastEl._t); toastEl._t=setTimeout(function(){ toastEl.classList.remove('an-show'); },1300);
  }

  function ensureSheet(){
    if(sheet) return sheet;
    sheet=document.createElement('div');
    sheet.className='an-root';
    sheet.innerHTML='<div class="an-mask" data-close="1"></div>'
      +'<div class="an-sheet" role="dialog" aria-modal="true">'
      +'<div class="an-head"><span class="an-which"></span>'
      +'<button class="an-x" data-close="1">关闭</button></div>'
      +'<div class="an-q"></div><div class="an-lst"></div>'
      +'<textarea class="an-ta" rows="3" placeholder="写想法：这句好在哪、哪里别扭、像不像人写的"></textarea>'
      +'<div class="an-acts"><button class="an-btn an-line">仅划线</button>'
      +'<button class="an-btn an-primary an-send">写下想法</button>'
      +'<button class="an-btn an-danger an-del">取消划线</button></div></div>';
    document.body.appendChild(sheet);
    sheet.addEventListener('click',function(e){ if(e.target.getAttribute('data-close')) closeSheet(); });
    sheet.querySelector('.an-send').addEventListener('click',send);
    sheet.querySelector('.an-line').addEventListener('click',lineOnly);
    sheet.querySelector('.an-del').addEventListener('click',delEntry);
    return sheet;
  }

  function open(key,i){
    cur={key:key,i:i};
    ensureSheet();
    var t=BOX[key].getAttribute('data-raw')||'', ss=sents(t);
    curSp=BOX[key].querySelector('.an-s[data-i="'+i+'"]');
    if(curSp) curSp.classList.add('an-sel');
    sheet.querySelector('.an-q').textContent=t.slice(ss[i][0],ss[i][1]);
    sheet.querySelector('.an-which').textContent=(LAB[key]||'')+' · 第'+(i+1)+'句';
    paintList();
    sheet.querySelector('.an-ta').value='';
    sheet.querySelector('.an-del').style.display=peek(key)[i]?'inline-block':'none';
    sheet.classList.add('an-open');
    document.body.classList.add('an-lock');
  }
  function closeSheet(){
    if(sheet) sheet.classList.remove('an-open');
    if(curSp && curSp.classList){ curSp.classList.remove('an-sel'); }
    curSp=null;
    document.body.classList.remove('an-lock');
    cur=null;
  }

  function paintList(){
    if(!cur||!sheet) return;
    var box=sheet.querySelector('.an-lst'), a=peek(cur.key)[cur.i], cs=(a&&a.c)||[];
    if(!cs.length){
      box.innerHTML='<div class="an-empty">这句还没有想法。写一句，或在上面点「仅划线」。</div>'; return;
    }
    box.innerHTML=cs.map(function(c,k){
      return '<div class="an-c"><button class="an-rm" data-rm="'+k+'">删除</button>'
        +'<span class="an-who">我</span>'+esc(c.t||'')+'</div>';
    }).join('');
    box.querySelectorAll('[data-rm]').forEach(function(b){
      b.addEventListener('click',function(){ rmComment(+b.getAttribute('data-rm')); });
    });
  }

  function send(){
    if(!cur) return;
    var ta=sheet.querySelector('.an-ta'), v=(ta.value||'').trim();
    if(!v){ lineOnly(); return; }
    var b=bk(cur.key), t=BOX[cur.key].getAttribute('data-raw'), ss=sents(t);
    if(!b[cur.i]) b[cur.i]={t:t.slice(ss[cur.i][0],ss[cur.i][1]).slice(0,80),c:[]};
    b[cur.i].c.push({t:v.slice(0,300),ts:Date.now()});
    persist(cur.key, cur.i); render(cur.key); paintFab(); paintList(); ta.value='';
    sheet.querySelector('.an-del').style.display='inline-block';
    toast('想法已记下');
  }
  function lineOnly(){
    if(!cur) return;
    var b=bk(cur.key), t=BOX[cur.key].getAttribute('data-raw'), ss=sents(t);
    if(!b[cur.i]){
      b[cur.i]={t:t.slice(ss[cur.i][0],ss[cur.i][1]).slice(0,80),c:[]};
      persist(cur.key, cur.i); render(cur.key); paintFab();
      sheet.querySelector('.an-del').style.display='inline-block';
      toast('已划线');
    } else { toast('这一句已经划过了'); }
  }
  function rmComment(k){
    if(!cur) return;
    var a=bk(cur.key)[cur.i]; if(!a||!a.c[k]) return;
    a.c.splice(k,1); persist(cur.key, cur.i); render(cur.key); paintFab(); paintList(); toast('已删除这条想法');
  }
  function delEntry(){
    if(!cur) return;
    delete bk(cur.key)[cur.i]; persist(); render(cur.key); paintFab(); closeSheet(); toast('已取消这句的划线');
  }

  function ensurePanel(){
    if(panel) return panel;
    panel=document.createElement('div');
    panel.className='an-panel';
    panel.innerHTML='<div class="an-pbox"><div class="an-head"><span class="an-which">我的划线与点评</span>'
      +'<button class="an-x" data-pclose="1">关闭</button></div>'
      +'<div class="an-pbody"></div>'
      +'<div class="an-acts"><button class="an-btn an-primary an-cp">复制全部点评</button></div></div>';
    document.body.appendChild(panel);
    panel.addEventListener('click',function(e){ if(e.target.getAttribute('data-pclose')) closePanel(); });
    panel.querySelector('.an-cp').addEventListener('click',function(){
      copyText(report());
      toast('已复制全部点评');
    });
    return panel;
  }
  function openPanel(){
    ensurePanel();
    var body=panel.querySelector('.an-pbody'), a=all(), html='', any=false;
    var keys=Object.keys(a);
    keys.forEach(function(key){
      var e=a[key], ids=Object.keys(e).map(Number).sort(function(x,y){return x-y;});
      if(!ids.length) return; any=true;
      html+='<div class="an-grp">'+esc(LAB[key]||key)+'</div>';
      ids.forEach(function(i){
        var c=e[i].c||[];
        html+='<div class="an-row" data-k="'+esc(key)+'" data-i="'+i+'">'
          +'<div class="an-rt">第'+(i+1)+'句 '+esc((e[i].t||'').slice(0,42))+'</div>'
          +(c.length?'<div class="an-rc">'+c.length+' 条想法：'+esc(c.map(function(x){return x.t;}).join(' ／ ').slice(0,60))+'</div>'
                    :'<div class="an-rc">仅划线</div>')
          +'</div>';
      });
    });
    body.innerHTML=any?html:'<div class="an-empty">还没有划线。点任意句子就能划线、写想法。</div>';
    body.querySelectorAll('.an-row').forEach(function(r){
      r.addEventListener('click',function(){
        closePanel(); open(r.getAttribute('data-k'), +r.getAttribute('data-i'));
      });
    });
    panel.classList.add('an-open');
    document.body.classList.add('an-lock');
  }
  function closePanel(){
    if(panel) panel.classList.remove('an-open');
    document.body.classList.remove('an-lock');
  }

  // 可读文本：直接粘给别人看
  function report(){
    var a=all(), out=[], keys=Object.keys(a);
    if(!keys.length) return '';
    out.push('【'+(TAG||'人评页')+' 点评】');
    keys.forEach(function(key){
      var e=a[key], ids=Object.keys(e).map(Number).sort(function(x,y){return x-y;});
      if(!ids.length) return;
      out.push('');
      out.push(esc0(LAB[key]||key));
      ids.forEach(function(i){
        out.push('  第'+(i+1)+'句：'+(e[i].t||''));
        (e[i].c||[]).forEach(function(c){ out.push('    · '+c.t); });
      });
    });
    return out.join('\n');
  }
  function esc0(s){ return String(s); }

  async function copyText(t){
    try{ await navigator.clipboard.writeText(t); }
    catch(e){
      var ta=document.createElement('textarea'); ta.value=t; ta.style.position='fixed'; ta.style.opacity='0';
      document.body.appendChild(ta); ta.select();
      try{ document.execCommand('copy'); }catch(e2){}
      ta.remove();
    }
  }

  function dump(){
    var a=all(), out=[];
    Object.keys(a).forEach(function(key){
      var e=a[key];
      Object.keys(e).forEach(function(i){
        out.push({k:key,i:+i,t:e[i].t||'',c:(e[i].c||[]).map(function(x){return x.t;})});
      });
    });
    return out;
  }

  function mount(el,key,label,raw){
    BOX[key]=el; LAB[key]=label||key;
    el.setAttribute('data-raw',raw);
    el.setAttribute('data-key',key);
    if(!el._anBound){
      el._anBound=1;
      el.addEventListener('click',function(ev){
        var sp=ev.target.closest?ev.target.closest('.an-s'):null;
        if(!sp) return;
        open(key, +sp.getAttribute('data-i'));
      });
    }
    render(key);
    if(!fab){
      fab=document.createElement('button');
      fab.className='an-fab'; fab.type='button';
      fab.addEventListener('click',openPanel);
      document.body.appendChild(fab);
    }
    paintFab();
  }

  window.ANNO={
    init:function(o){ ST=o.st; SAVE=o.save||function(){}; TAG=o.tag||''; },
    setSync:function(fn){ SYNC=fn||null; },
    mount:mount, dump:dump, report:report, open:open,
    _sents:sents,
    count:function(){ return dump().length; }
  };
})();
"""
