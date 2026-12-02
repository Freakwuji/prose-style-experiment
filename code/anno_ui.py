# -*- coding: utf-8 -*-
"""人评页的「划线点评」引擎（**选中字句** → 标记 → 想法），供生成器内联/站根外挂。

交互（参考微信读书的划线 + 想法，但粒度是**任意字句**而不是整句）：
  · 选中正文里任意一段字 → 选区上方浮出「划线并点评」→ 点它打开面板；
  · 面板里：原句（选中那截）+ 已有想法 + 输入框 + 「仅划线 / 写下想法 / 取消划线」；
  · 已划线的片段显示黄色底纹，带想法的片段右上角有数字角标；
  · 点已划线片段 → 打开它的想法面板；
  · 右下角「我的划线」抽屉：按组汇总、点条目跳回、一键复制全部点评。

数据形状（每个 key 一份，按字符偏移存，**不依赖断句**）：
    st.anno[key] = { marks: [ {id, s, e, t, c:[{t, ts}]} ] }
  · s/e 是相对该段原文的**字符偏移**（半开区间）；
  · 重叠时按「后建的盖住先建的」渲染与点击归属（不做区间合并）。

约束：
  · 不依赖外部库；网络侧只走 `WFDB`（可选），失败静默；
  · 页面自己的 localStorage 键由页面决定，本模块不碰。
"""
from __future__ import annotations

ANNO_CSS = r"""
.an-hi{background:#fff2a8;box-shadow:inset 0 -2px 0 #e8c547;border-radius:2px;cursor:pointer;position:relative}
.an-hi:hover{background:#ffe97f}
.an-hi[data-n]:after{content:attr(data-n);font-size:10px;line-height:1;color:#fff;background:#e8a33d;
 border-radius:999px;padding:1px 4px;margin-left:2px;vertical-align:super;
 font-family:-apple-system,BlinkMacSystemFont,"PingFang SC",sans-serif;font-weight:400}
.an-pick{position:fixed;z-index:8950;transform:translate(-50%,-100%);background:#1b1b1f;color:#fff;
 border:0;border-radius:999px;padding:8px 14px;font-size:13px;font-weight:600;cursor:pointer;
 box-shadow:0 6px 20px rgba(0,0,0,.22);display:none;white-space:nowrap}
.an-pick:after{content:'';position:absolute;left:50%;bottom:-5px;margin-left:-5px;border:5px solid transparent;
 border-top-color:#1b1b1f}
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
  var ST=null, SAVE=function(){}, TAG='', BOX={}, LAB={}, cur=null, sheet=null, fab=null, panel=null, toastEl=null,
      pick=null, pickKey=null, pickRange=null, SYNC=null, seq=0;

  function esc(s){return String(s).replace(/[&<>"]/g,function(c){
    return {'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c];});}
  function all(){ if(!ST.anno) ST.anno={}; return ST.anno; }
  function marks(key){
    var a=all();
    if(!a[key] || !a[key].marks) a[key]={marks:[]};
    return a[key].marks;
  }
  function peek(key){ var a=all(); return (a[key] && a[key].marks) ? a[key].marks : []; }
  function find(key,id){ var ms=peek(key); for(var i=0;i<ms.length;i++) if(ms[i].id===id) return ms[i]; return null; }
  function newId(){ seq++; return 'm'+Date.now().toString(36)+seq.toString(36); }
  function persist(key,markId){
    try{ SAVE(); }catch(e){}
    if(SYNC){
      var m = key && markId ? find(key, markId) : null;
      try{ SYNC(m ? [{k:key,s:m.s,e:m.e,t:m.t,c:(m.c||[]).map(function(x){return x.t;})}] : []); }catch(e2){}
    }
  }

  // ---------- 渲染：按边界切段，后建的盖住先建的 ----------
  function render(key){
    var box=BOX[key]; if(!box) return;
    var t=box.getAttribute('data-raw')||'', ms=peek(key), out='', pos=0, i, j;
    if(!ms.length){ box.innerHTML=esc(t); return; }
    var pts=[0,t.length];
    for(i=0;i<ms.length;i++){
      var s=Math.max(0,Math.min(ms[i].s,t.length)), e=Math.max(0,Math.min(ms[i].e,t.length));
      pts.push(s,e);
    }
    pts.sort(function(a,b){return a-b;});
    for(i=0;i<pts.length-1;i++){
      var a=pts[i], b=pts[i+1];
      if(b<=a) continue;
      var owner=null;
      for(j=ms.length-1;j>=0;j--){
        if(ms[j].s<=a && ms[j].e>=b){ owner=ms[j]; break; }
      }
      if(owner){
        var n=(owner.c&&owner.c.length)?owner.c.length:0;
        out+='<span class="an-hi" data-id="'+owner.id+'"'+(n?' data-n="'+n+'"':'')+'>'
           + esc(t.slice(a,b)) + '</span>';
      } else {
        out+=esc(t.slice(a,b));
      }
      pos=b;
    }
    box.innerHTML=out;
  }

  function paintFab(){
    if(!fab) return;
    var a=all(), n=0, k;
    for(k in a){ if(a.hasOwnProperty(k) && a[k] && a[k].marks) n+=a[k].marks.length; }
    fab.innerHTML='我的划线<b>'+n+'</b>';
    fab.style.display=n?'block':'none';
  }

  function toast(msg){
    if(!toastEl){ toastEl=document.createElement('div'); toastEl.className='an-toast'; document.body.appendChild(toastEl); }
    toastEl.textContent=msg; toastEl.classList.add('an-show');
    clearTimeout(toastEl._t); toastEl._t=setTimeout(function(){ toastEl.classList.remove('an-show'); },1300);
  }

  // ---------- 面板 ----------
  function ensureSheet(){
    if(sheet) return sheet;
    sheet=document.createElement('div');
    sheet.className='an-root';
    sheet.innerHTML='<div class="an-mask" data-close="1"></div>'
      +'<div class="an-sheet" role="dialog" aria-modal="true">'
      +'<div class="an-head"><span class="an-which"></span>'
      +'<button class="an-x" data-close="1">关闭</button></div>'
      +'<div class="an-q"></div><div class="an-lst"></div>'
      +'<textarea class="an-ta" rows="3" placeholder="写想法：这一段好在哪、哪里别扭、像不像人写的"></textarea>'
      +'<div class="an-acts"><button class="an-btn an-line">仅划线</button>'
      +'<button class="an-btn an-primary an-send">写下想法</button>'
      +'<button class="an-btn an-danger an-del">取消划线</button></div></div>';
    document.body.appendChild(sheet);
    sheet.addEventListener('click',function(e){ if(e.target.getAttribute('data-close')) closeSheet(); });
    sheet.querySelector('.an-send').addEventListener('click',send);
    sheet.querySelector('.an-line').addEventListener('click',lineOnly);
    sheet.querySelector('.an-del').addEventListener('click',delMark);
    return sheet;
  }

  // 打开：已有划线（markId）或新选区（s,e）
  function openMark(key, markId){
    var m=find(key,markId); if(!m) return;
    cur={key:key, s:m.s, e:m.e, t:m.t, id:markId};
    showSheet();
  }
  function openRange(key, s, e){
    var box=BOX[key], t=box.getAttribute('data-raw')||'';
    var txt=t.slice(s,e);
    if(!txt || !txt.replace(/\s/g,'')) { hidePick(); return; }
    // 去掉首尾空白，避免划到段落空白
    var a=s, b=e;
    while(a<b && /\s/.test(t.charAt(a))) a++;
    while(b>a && /\s/.test(t.charAt(b-1))) b--;
    cur={key:key, s:a, e:b, t:t.slice(a,b), id:null};
    showSheet();
  }
  function showSheet(){
    ensureSheet();
    var box=BOX[cur.key], t=box.getAttribute('data-raw')||'';
    sheet.querySelector('.an-q').textContent=cur.t;
    sheet.querySelector('.an-which').textContent=(LAB[cur.key]||'')+' · 第'+(cur.s+1)+'–'+cur.e+' 字';
    paintList();
    sheet.querySelector('.an-ta').value='';
    sheet.querySelector('.an-del').style.display=cur.id?'inline-block':'none';
    sheet.classList.add('an-open');
    document.body.classList.add('an-lock');
    hidePick();
  }
  function closeSheet(){
    if(sheet) sheet.classList.remove('an-open');
    document.body.classList.remove('an-lock');
    cur=null;
  }
  function paintList(){
    if(!cur||!sheet) return;
    var box=sheet.querySelector('.an-lst');
    var m=cur.id?find(cur.key,cur.id):null;
    var cs=(m&&m.c)||[];
    if(!cs.length){
      box.innerHTML='<div class="an-empty">这一段还没有想法。写一句，或点「仅划线」。</div>'; return;
    }
    box.innerHTML=cs.map(function(c,k){
      return '<div class="an-c"><button class="an-rm" data-rm="'+k+'">删除</button>'
        +'<span class="an-who">我</span>'+esc(c.t||'')+'</div>';
    }).join('');
    box.querySelectorAll('[data-rm]').forEach(function(b){
      b.addEventListener('click',function(){ rmComment(+b.getAttribute('data-rm')); });
    });
  }

  function ensureMark(){
    var ms=marks(cur.key);
    if(cur.id){ return find(cur.key,cur.id); }
    // 同一区间已存在（同 s/e）就直接复用，避免重复划
    for(var i=0;i<ms.length;i++){ if(ms[i].s===cur.s && ms[i].e===cur.e){ cur.id=ms[i].id; return ms[i]; } }
    var m={id:newId(), s:cur.s, e:cur.e, t:cur.t, c:[]};
    ms.push(m); cur.id=m.id;
    return m;
  }

  function send(){
    if(!cur) return;
    var ta=sheet.querySelector('.an-ta'), v=(ta.value||'').trim();
    if(!v){ lineOnly(); return; }
    var m=ensureMark();
    m.c.push({t:v.slice(0,300), ts:Date.now()});
    persist(cur.key, m.id); render(cur.key); paintFab(); paintList(); ta.value='';
    sheet.querySelector('.an-del').style.display='inline-block';
    toast('想法已记下');
  }
  function lineOnly(){
    if(!cur) return;
    ensureMark();
    persist(cur.key, cur.id); render(cur.key); paintFab();
    sheet.querySelector('.an-del').style.display='inline-block';
    toast('已划线');
  }
  function rmComment(k){
    if(!cur||!cur.id) return;
    var m=find(cur.key,cur.id); if(!m||!m.c[k]) return;
    m.c.splice(k,1); persist(cur.key,cur.id); render(cur.key); paintFab(); paintList();
    toast('已删除这条想法');
  }
  function delMark(){
    if(!cur||!cur.id) return;
    var ms=marks(cur.key);
    for(var i=0;i<ms.length;i++){ if(ms[i].id===cur.id){ ms.splice(i,1); break; } }
    persist(cur.key); render(cur.key); paintFab(); closeSheet(); toast('已取消划线');
  }

  // ---------- 选区 ----------
  function trimRange(box, r){
    if(!r || r.collapsed) return null;
    if(!box || !box.contains(r.startContainer) || !box.contains(r.endContainer)) return null;
    var pre=document.createRange();
    pre.selectNodeContents(box);
    pre.setEnd(r.startContainer, r.startOffset);
    var s=pre.toString().length;
    pre.setEnd(r.endContainer, r.endOffset);
    var e=pre.toString().length;
    if(e<=s) return null;
    return [s,e];
  }
  function ensurePick(){
    if(pick) return pick;
    pick=document.createElement('button');
    pick.type='button';
    pick.className='an-pick';
    pick.textContent='划线并点评';
    pick.addEventListener('mousedown',function(e){ e.preventDefault(); });
    pick.addEventListener('touchstart',function(e){ e.preventDefault(); },{passive:false});
    pick.addEventListener('click',function(){
      if(!pickKey||!pickRange) return;
      openRange(pickKey, pickRange[0], pickRange[1]);
    });
    document.body.appendChild(pick);
    return pick;
  }
  function hidePick(){ if(pick) pick.style.display='none'; }
  function syncPick(){
    var sel=window.getSelection();
    if(!sel || sel.rangeCount===0 || sel.isCollapsed) return hidePick();
    var r=sel.getRangeAt(0), key=null;
    for(var k in BOX){
      if(BOX.hasOwnProperty(k) && BOX[k].contains(r.startContainer) && BOX[k].contains(r.endContainer)){ key=k; break; }
    }
    if(!key) return hidePick();
    var off=trimRange(BOX[key], r);
    if(!off) return hidePick();
    pickKey=key; pickRange=off;
    var rect=r.getBoundingClientRect();
    if(!rect || (!rect.width && !rect.height)) return hidePick();
    var el=ensurePick();
    el.style.display='block';
    var left=rect.left+rect.width/2;
    var top=rect.top-8;
    if(top<44) top=rect.bottom+38;
    left=Math.max(70, Math.min(window.innerWidth-70, left));
    el.style.left=left+'px';
    el.style.top=top+'px';
  }

  // ---------- 抽屉 ----------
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
      copyText(report()); toast('已复制全部点评');
    });
    return panel;
  }
  function openPanel(){
    ensurePanel();
    var body=panel.querySelector('.an-pbody'), a=all(), html='', any=false;
    Object.keys(a).forEach(function(key){
      var ms=(a[key]&&a[key].marks)||[];
      if(!ms.length) return;
      any=true;
      html+='<div class="an-grp">'+esc(LAB[key]||key)+'</div>';
      ms.forEach(function(m){
        var c=m.c||[];
        html+='<div class="an-row" data-k="'+esc(key)+'" data-id="'+m.id+'">'
          +'<div class="an-rt">'+(m.t||'').slice(0,42)+(m.t&&m.t.length>42?'…':'')+'</div>'
          +(c.length?'<div class="an-rc">'+c.length+' 条想法：'+esc(c.map(function(x){return x.t;}).join(' ／ ').slice(0,60))+'</div>'
                    :'<div class="an-rc">仅划线</div>')
          +'</div>';
      });
    });
    body.innerHTML=any?html:'<div class="an-empty">还没有划线。选中任意一段字，点「划线并点评」。</div>';
    body.querySelectorAll('.an-row').forEach(function(r){
      r.addEventListener('click',function(){
        closePanel(); openMark(r.getAttribute('data-k'), r.getAttribute('data-id'));
      });
    });
    panel.classList.add('an-open');
    document.body.classList.add('an-lock');
  }
  function closePanel(){
    if(panel) panel.classList.remove('an-open');
    document.body.classList.remove('an-lock');
  }

  function report(){
    var a=all(), out=[], any=false;
    Object.keys(a).forEach(function(key){
      var ms=(a[key]&&a[key].marks)||[];
      if(!ms.length) return;
      any=true;
      out.push('');
      out.push(LAB[key]||key);
      ms.slice().sort(function(x,y){return x.s-y.s;}).forEach(function(m){
        out.push('  第'+(m.s+1)+'–'+m.e+'字：'+(m.t||''));
        (m.c||[]).forEach(function(c){ out.push('    · '+c.t); });
      });
    });
    if(!any) return '';
    return '【'+(TAG||'人评页')+' 点评】\n'+out.join('\n');
  }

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
      ((a[key]&&a[key].marks)||[]).forEach(function(m){
        out.push({k:key,s:m.s,e:m.e,t:m.t||'',c:(m.c||[]).map(function(x){return x.t;})});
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
        var hi=ev.target.closest?ev.target.closest('.an-hi'):null;
        if(hi && hi.getAttribute('data-id')) openMark(key, hi.getAttribute('data-id'));
      });
      el.addEventListener('scroll',hidePick,true);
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

  function init(o){
    ST=o.st; SAVE=o.save||function(){}; TAG=o.tag||'';
    if(!ST.anno) ST.anno={};
    document.addEventListener('selectionchange',function(){ setTimeout(syncPick,10); });
    document.addEventListener('mouseup',function(e){ if(pick && e.target===pick) return; setTimeout(syncPick,10); });
    document.addEventListener('touchend',function(){ setTimeout(syncPick,120); });
    window.addEventListener('scroll',hidePick,true);
    document.addEventListener('mousedown',function(e){ if(pick && e.target!==pick) hidePick(); });
  }

  window.ANNO={
    init:init,
    mount:mount,
    dump:dump,
    report:report,
    openMark:openMark,
    openRange:openRange,
    setSync:function(fn){ SYNC=fn||null; },
    count:function(){ return dump().length; },
    _marks:peek,
    _newId:newId
  };
})();
"""
