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
