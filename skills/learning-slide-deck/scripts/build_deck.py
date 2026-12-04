"""Build a single-file interactive slide deck. Sample content is original; numbers are made up."""
import sys

CSS = """
*{box-sizing:border-box}body{margin:0;background:#071E17;overflow:hidden;font-family:system-ui,sans-serif;color:#10201C}
#deck{position:absolute;left:50%;top:50%;width:1280px;height:720px}
section{display:none;width:100%;height:100%;padding:40px 56px;background:#F5F7F6;border-radius:16px}
section.on{display:block}h1{font-size:48px;color:#0B3B2E;margin:180px 0 12px}h2{color:#0B3B2E;margin:0 0 24px;font-size:30px}
p,li,label,summary{font-size:18px;line-height:1.6}input[type=range]{width:420px;vertical-align:middle}
.card{background:#fff;border:1px solid #dde5e2;border-radius:12px;padding:12px 20px;margin-bottom:14px}
nav{position:fixed;bottom:10px;right:14px}button{padding:8px 16px;margin-left:6px;cursor:pointer}
"""

SLIDES = [
    """<h1>Compound Interest</h1><p>A sample interactive deck. Use the arrow keys; press G for the Formula Guide.</p>""",
    """<h2>How money grows</h2><div class="card">
<label>Annual rate: <b id="rv"></b> <input id="r" type="range" min="0" max="12" step="0.5" value="6"></label><br>
<label>Years: <b id="nv"></b> <input id="n" type="range" min="1" max="30" value="10"></label></div>
<div class="card"><svg id="chart" viewBox="0 0 1100 300" width="100%" height="300"></svg><p id="out"></p></div>""",
    """<h2>Exercises</h2>
<div class="card"><p>1. You deposit 500 at 4% a year for 2 years. What is the final value?</p><details><summary>Show answer</summary><p>500 &times; 1.04&sup2; = 540.80</p></details></div>
<div class="card"><p>2. What amount today grows to 1,210 in 2 years at 10%?</p><details><summary>Show answer</summary><p>1,210 / 1.10&sup2; = 1,000</p></details></div>""",
    """<h2>Formula Guide</h2>
<div class="card"><p><b>FV = PV &times; (1 + r)<sup>n</sup></b><br>Future value is today's amount, grown once for every year.</p></div>
<div class="card"><p><b>PV = FV / (1 + r)<sup>n</sup></b><br>Present value reverses the growth.</p></div>
<ul><li>PV: amount today</li><li>FV: amount later</li><li>r: yearly rate</li><li>n: number of years</li></ul>""",
]

JS = """
const S=[...document.querySelectorAll('section')],$=i=>document.getElementById(i);let c=0;
function go(i){c=Math.max(0,Math.min(S.length-1,i));S.forEach((s,k)=>s.classList.toggle('on',k===c));$('pos').textContent=(c+1)+' / '+S.length}
function fit(){$('deck').style.transform='translate(-50%,-50%) scale('+Math.min(innerWidth/1300,innerHeight/800)+')'}
function draw(){const r=+$('r').value,n=+$('n').value,v=k=>1000*Math.pow(1+r/100,k),w=1100/(n+1);
$('rv').textContent=r+'%';$('nv').textContent=n;
$('chart').innerHTML=Array.from({length:n+1},(_,k)=>{const h=290*v(k)/v(n);return `<rect x="${k*w+2}" y="${300-h}" width="${w-4}" height="${h}" fill="#00704A"/>`}).join('');
$('out').textContent='1,000 grows to '+v(n).toLocaleString('en-US',{maximumFractionDigits:2})}
addEventListener('keydown',e=>{if(e.target.tagName==='INPUT')return;if(e.key==='ArrowRight')go(c+1);if(e.key==='ArrowLeft')go(c-1);if(e.key.toLowerCase()==='g')go(S.length-1)});
addEventListener('resize',fit);addEventListener('input',draw);fit();draw();go(0);
"""

html = (f'<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width">'
        f'<title>Learning Slide Deck</title><style>{CSS}</style><body><div id="deck">'
        + "".join(f"<section>{s}</section>" for s in SLIDES)
        + f'</div><nav><span id="pos" style="color:#fff"></span><button onclick="go(c-1)">Prev</button><button onclick="go(c+1)">Next</button></nav><script>{JS}</script>')
open(sys.argv[1], "w", encoding="utf-8").write(html)
