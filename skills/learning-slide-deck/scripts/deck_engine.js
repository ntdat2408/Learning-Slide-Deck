/* Learning slide deck runtime: navigation, overview, teaching script, quizzes, calculators
   and the interactive chart engine. No external dependencies. */
const S=[...document.querySelectorAll('section.slide')],$=i=>document.getElementById(i);let cur=0;
const LOC=document.documentElement.dataset.locale||'en-US';
const GUIDE=S.findIndex(s=>s.dataset.type==='guide');
S.forEach(s=>{const u=[];[...s.children].forEach(c=>{if(c.classList.contains('cols')||c.classList.contains('panels')||c.classList.contains('qwrap'))u.push(...c.children);else if(!c.classList.contains('say'))u.push(c)});
 u.forEach((e,k)=>{e.classList.add('rv');e.style.setProperty('--i',Math.min(k,6))})});
function more(){S[cur].querySelectorAll('.col,.qs,.panel').forEach(p=>p.classList.toggle('more',p.scrollHeight-p.clientHeight-p.scrollTop>6))}
function goToSlide(i){if(i<0||i>=S.length)return;const D=$('deck'),jump=Math.abs(i-cur)>1;if(jump)D.classList.add('jump');cur=i;
 S.forEach((s,k)=>{s.classList.toggle('on',k===cur);s.classList.toggle('past',k<cur);s.inert=k!==cur});
 $('pos').textContent=String(cur+1).padStart(2,'0')+' / '+S.length;$('prog').firstChild.style.width=(100*(cur+1)/S.length)+'%';
 $('ttl').textContent=S[cur].dataset.title;const say=S[cur].querySelector('.say');$('notes').innerHTML=say?say.innerHTML:'';
 more();S[cur].querySelectorAll('.chart').forEach(draw);
 if(jump){void D.offsetWidth;requestAnimationFrame(()=>requestAnimationFrame(()=>D.classList.remove('jump')))}}
const bk=document.createElement('div');bk.id='bk';document.body.appendChild(bk);bk.onclick=()=>bk.classList.remove('on');
addEventListener('scroll',more,true);
function fit(){$('deck').style.transform='translate(-50%,-50%) scale('+Math.min(innerWidth/1300,(innerHeight-44)/740)+')'}
function ovw(){$('ovw').classList.toggle('on')}
function notes(){$('notes').classList.toggle('on')}
document.addEventListener('click',e=>{const g=e.target.closest('[data-goto]');if(g){$('ovw').classList.remove('on');goToSlide(+g.dataset.goto)}});
addEventListener('keydown',e=>{const t=e.target.tagName;if(/INPUT|TEXTAREA|SELECT/.test(t))return;if(t==='BUTTON'&&(e.key===' '||e.key==='Enter'))return;
 if(bk.classList.contains('on')&&!/^[bB.]$/.test(e.key)){e.preventDefault();bk.classList.remove('on');return}
 const k=e.key;if(k==='ArrowRight'||k==='PageDown'||k===' '){e.preventDefault();goToSlide(cur+1)}else if(k==='ArrowLeft'||k==='PageUp'){e.preventDefault();goToSlide(cur-1)}
 else if(k==='Home')goToSlide(0);else if(k==='End')goToSlide(S.length-1);else if((k==='g'||k==='G')&&GUIDE>=0)goToSlide(GUIDE);
 else if(k==='o'||k==='O')ovw();else if(k==='n'||k==='N')notes();else if(k==='Escape')$('ovw').classList.remove('on');else if(/^[bB.]$/.test(k))bk.classList.toggle('on')});
/* quizzes */
function pick(b){const q=b.closest('.mcq');if(q.classList.contains('done'))return;q.classList.add('done');const ok=b.dataset.l===q.dataset.ans;
 b.classList.add(ok?'ok':'no');if(!ok)q.querySelector('[data-l="'+q.dataset.ans+'"]').classList.add('ok');q.dataset.ok=ok?'1':'0';
 const s=q.closest('section'),sc=s.querySelector('.score');if(sc)sc.textContent=s.querySelectorAll('.mcq[data-ok="1"]').length}
function reveal(b){b.closest('.mcq').classList.toggle('done')}
function resetQ(b){const s=b.closest('section');s.querySelectorAll('.mcq').forEach(q=>{q.classList.remove('done');delete q.dataset.ok;q.querySelectorAll('.opt').forEach(o=>o.classList.remove('ok','no'))});const sc=s.querySelector('.score');if(sc)sc.textContent='0'}
function gsel(b){const s=b.closest('section');s.querySelectorAll('.gtabs button').forEach(x=>x.classList.toggle('on',x===b));s.querySelectorAll('.gf').forEach((f,k)=>f.classList.toggle('on',k===+b.dataset.k))}
/* the shared expression language (scripts/expr.py) */
const FN=['max','min','abs','sqrt','exp','log','pow','iff'],FV=[Math.max,Math.min,Math.abs,Math.sqrt,Math.exp,Math.log,Math.pow,(c,a,b)=>c?a:b];
function cf(expr,names){let f;try{f=Function(...FN,...names,'"use strict";return ('+expr+');')}catch(e){console.error('bad expression: '+expr);return()=>NaN}
 return vals=>{try{const r=+f(...FV,...vals);return r}catch(e){return NaN}}}
const fm=(v,dp)=>{if(!isFinite(v))return'—';if(Math.abs(v)<0.5*Math.pow(10,-dp))v=0;return Number(v).toLocaleString(LOC,{minimumFractionDigits:dp,maximumFractionDigits:dp})};
/* legacy calculators */
function calc(c){const v={};c.querySelectorAll('input').forEach(i=>v[i.name]=parseFloat(i.value));let r;try{r=Function(...Object.keys(v),'return ('+c.dataset.expr+')')(...Object.values(v))}catch(e){r=NaN}
 c.querySelector('.out').textContent=isFinite(r)?r.toLocaleString(LOC,{maximumFractionDigits:+c.dataset.dp}):'—'}
document.querySelectorAll('.calc').forEach(c=>{c.addEventListener('input',()=>calc(c));calc(c)});
/* chart engine: kinds fn (curves y = f(x; params)), bars (one value per bar), flows (cash-flow timeline) */
const PAL={a:'#1B365D',b:'#00704A',c:'#B45309',d:'#dc2626',e:'#6D28D9',f:'#10201C',g:'#C89B3C'};
const col=c=>PAL[c]||c||PAL.a;
const nice=v=>{if(!(v>0))return 1;const p=Math.pow(10,Math.floor(Math.log10(v)));const n=v/p;return(n<=1?1:n<=2?2:n<=5?5:10)*p};
function ticks(lo,hi,n){const st=nice((hi-lo)/n);const a=[];for(let v=Math.ceil(lo/st-1e-9)*st;v<=hi+1e-9;v+=st)a.push(Math.abs(v)<1e-9?0:Math.round(v/st)*st);return a}
const esc=s=>String(s).replace(/[&<>"]/g,ch=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[ch]));
function prep(el){if(el._c)return el._c;const c=JSON.parse(el.dataset.chart),P=c.params||[],pn=P.map(p=>p.name);
 c._in=P.map(p=>el.querySelector('input[name="'+p.name+'"]'));c._pn=pn;
 const xn=c.x&&c.x.name?[c.x.name]:[];
 c._s=(c.series||[]).map(s=>cf(s.expr,[...pn,...xn]));c._b=(c.bars||[]).map(b=>cf(b.expr,pn));
 c._m=(c.markers||[]).map(m=>({x:m.x!=null?cf(m.x,pn):null,y:m.y!=null?cf(m.y,pn):null}));
 c._r=(c.readout||[]).map(r=>cf(r.expr,pn));c._cur=c.cursor?pn.indexOf(c.cursor):-1;
 if(c.flows){c._fn=cf(c.flows.n,pn);c._fv=cf(c.flows.value,[...pn,'t']);c._f0=c.flows.t0!=null?cf(c.flows.t0,pn):null}
 c._x0=c.x&&c.x.min!=null?cf(String(c.x.min),pn):null;c._x1=c.x&&c.x.max!=null?cf(String(c.x.max),pn):null;
 el._c=c;el.addEventListener('input',()=>{el.querySelectorAll('.pre button').forEach(b=>b.classList.remove('on'));draw(el)});
 el.querySelectorAll('.pre button').forEach((b,k)=>b.addEventListener('click',()=>{const pv=c.presets[k].values;c._in.forEach((i,j)=>{if(pv[pn[j]]!=null)i.value=pv[pn[j]]});draw(el);b.classList.add('on')}));
 return c}
function draw(el){const c=prep(el),v=c._in.map(i=>parseFloat(i.value));
 c._in.forEach((i,j)=>{const o=i.parentElement.querySelector('output');if(o)o.textContent=fm(v[j],+(c.params[j].dp??2))+(c.params[j].suffix||'')});
 const W=560,H=c.height||240,m={l:58,r:18,t:24,b:32};let pts=[],body='',lo=Infinity,hi=-Infinity;const yd=c.y&&c.y.dp!=null?+c.y.dp:2,ys=(c.y&&c.y.suffix)||'';
 const upd=y=>{if(isFinite(y)){lo=Math.min(lo,y);hi=Math.max(hi,y)}};
 let x0,x1,X;
 if(c.kind==='fn'){x0=c._x0(v);x1=c._x1(v);const N=160;pts=c._s.map(f=>{const a=[];for(let k=0;k<=N;k++){const x=x0+(x1-x0)*k/N,y=f([...v,x]);a.push([x,y]);upd(y)}return a})}
 else{let items=[];if(c.kind==='bars')items=c._b.map((f,k)=>[c.bars[k].label,f(v),c.bars[k].color]);
  else{const n=Math.max(0,Math.min(60,Math.round(c._fn(v))));if(c._f0)items.push([c.flows.t0_label||'0',c._f0(v)]);for(let t=1;t<=n;t++)items.push([String(t),c._fv([...v,t])])}
  pts=items;items.forEach(it=>upd(it[1]))}
 c._m.forEach(mk=>{if(mk.y)upd(mk.y(v))});
 if(c.y&&c.y.min!=null)lo=+c.y.min;if(c.y&&c.y.max!=null)hi=+c.y.max;if(!isFinite(lo)){lo=0;hi=1}
 const z=c.kind!=='fn'||(c.y&&c.y.zero);if(z&&!(c.y&&c.y.min!=null))lo=Math.min(lo,0);if(z&&!(c.y&&c.y.max!=null))hi=Math.max(hi,0);if(hi-lo<1e-9)hi=lo+1;const pad=(hi-lo)*.1;if(!(c.y&&c.y.min!=null)&&(lo<0||!z))lo-=pad;if(!(c.y&&c.y.max!=null))hi+=pad;
 const Y=y=>H-m.b-(y-lo)/(hi-lo)*(H-m.t-m.b);
 ticks(lo,hi,5).forEach(t=>{body+=`<line x1="${m.l}" x2="${W-m.r}" y1="${Y(t)}" y2="${Y(t)}" stroke="#e2e8f0"/><text x="${m.l-6}" y="${Y(t)+4}" text-anchor="end" font-size="12" fill="#64748b">${fm(t,yd>2?2:yd)}${ys}</text>`});
 if(lo<0&&hi>0)body+=`<line x1="${m.l}" x2="${W-m.r}" y1="${Y(0)}" y2="${Y(0)}" stroke="#334155" stroke-width="1.2"/>`;
 if(c.kind==='fn'){X=x=>m.l+(x-x0)/(x1-x0)*(W-m.l-m.r);const xd=c.x.dp!=null?+c.x.dp:0;
  ticks(x0,x1,6).forEach(t=>{body+=`<text x="${X(t)}" y="${H-m.b+16}" text-anchor="middle" font-size="12" fill="#64748b">${fm(t,xd)}</text>`});
  body+=`<text x="${W-m.r}" y="${H-2}" text-anchor="end" font-size="12" fill="#334155" font-weight="700">${esc(c.x.label||c.x.name)} →</text>`;
  pts.forEach((a,k)=>{const s=c.series[k];let d='',pen=false;a.forEach(([x,y])=>{if(!isFinite(y)){pen=false;return}const yy=Math.max(m.t-4,Math.min(H-m.b+4,Y(y)));d+=(pen?'L':'M')+X(x).toFixed(1)+','+yy.toFixed(1);pen=true});
   body+=`<path d="${d}" fill="none" stroke="${col(s.color)}" stroke-width="${s.width||2.4}" ${s.dash?'stroke-dasharray="6 4"':''}/>`});
  c._m.forEach((mk,k)=>{const M=c.markers[k],cl=col(M.color||'g');if(mk.x){const x=mk.x(v);if(isFinite(x)&&x>=x0&&x<=x1)body+=`<line x1="${X(x)}" x2="${X(x)}" y1="${m.t}" y2="${H-m.b}" stroke="${cl}" stroke-width="1.3" stroke-dasharray="4 3"/><text x="${X(x)+4}" y="${m.t+12+14*(k%3)}" font-size="12" font-weight="700" fill="${cl}">${esc(M.label||'')}${M.show?' = '+fm(x,M.dp??2):''}</text>`}
   if(mk.y){const y=mk.y(v);if(isFinite(y))body+=`<line x1="${m.l}" x2="${W-m.r}" y1="${Y(y)}" y2="${Y(y)}" stroke="${cl}" stroke-width="1.3" stroke-dasharray="4 3"/><text x="${m.l+6}" y="${Y(y)-5}" font-size="12" font-weight="700" fill="${cl}">${esc(M.label||'')}${M.show?' = '+fm(y,M.dp??2):''}</text>`}});
  if(c._cur>=0){const x=v[c._cur];c._s.forEach((f,k)=>{const y=f([...v,x]);if(isFinite(y)&&x>=x0&&x<=x1)body+=`<circle cx="${X(x)}" cy="${Y(y)}" r="5.5" fill="${col(c.series[k].color)}" stroke="#fff" stroke-width="1.5"/>`})}
  let lx=m.l;(c.series||[]).forEach(s=>{body+=`<line x1="${lx}" x2="${lx+18}" y1="11" y2="11" stroke="${col(s.color)}" stroke-width="3" ${s.dash?'stroke-dasharray="5 3"':''}/><text x="${lx+23}" y="15" font-size="12" fill="#334155">${esc(s.label)}</text>`;lx+=34+String(s.label).length*6.4})}
 else{const n=pts.length,bw=Math.min(70,(W-m.l-m.r)/Math.max(n,1)*.62),step=(W-m.l-m.r)/Math.max(n,1);
  pts.forEach(([lab,y,cl],k)=>{const cx=m.l+step*(k+.5),y0=Y(Math.max(lo,Math.min(0,hi))),yy=Y(y);if(!isFinite(y))return;const fill=cl?col(cl):(y<0?PAL.d:PAL.b);
   body+=`<rect x="${cx-bw/2}" y="${Math.min(y0,yy)}" width="${bw}" height="${Math.max(1,Math.abs(yy-y0))}" rx="3" fill="${fill}" opacity=".88"/>`+
   `<text x="${cx}" y="${y<0?yy+14:yy-5}" text-anchor="middle" font-size="12" font-weight="700" fill="#10201C">${fm(y,c.dp??2)}${c.suffix||''}</text>`+
   `<text x="${cx}" y="${H-m.b+16}" text-anchor="middle" font-size="12" fill="#64748b">${esc(lab)}</text>`});
  if(c.kind==='flows')body+=`<text x="${W-m.r}" y="${H-2}" text-anchor="end" font-size="12" fill="#334155" font-weight="700">${esc(c.flows.label||'t')} →</text>`;
  c._m.forEach((mk,k)=>{const M=c.markers[k],cl=col(M.color||'g');if(mk.y){const y=mk.y(v);if(isFinite(y))body+=`<line x1="${m.l}" x2="${W-m.r}" y1="${Y(y)}" y2="${Y(y)}" stroke="${cl}" stroke-width="1.5" stroke-dasharray="5 3"/><text x="${m.l+6}" y="${Y(y)-5}" font-size="12" font-weight="700" fill="${cl}">${esc(M.label||'')}${M.show?' = '+fm(y,M.dp??2):''}</text>`}})}
 el.querySelector('svg').setAttribute('viewBox',`0 0 ${W} ${H}`);el.querySelector('svg').innerHTML=body;
 const ro=el.querySelector('.ro');if(ro)ro.innerHTML=c._r.map((f,k)=>{const r=c.readout[k];return `${r.label}: <b>${r.prefix||''}${fm(f(v),r.dp??2)}${r.suffix||''}</b>`}).join('<br>')}
document.querySelectorAll('.chart').forEach(el=>{try{draw(el)}catch(e){console.error(e)}});
addEventListener('resize',fit);fit();goToSlide(0);
