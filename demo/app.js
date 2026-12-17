'use strict';
const byId = id => document.getElementById(id);
const pct = n => (100*n).toFixed(2) + '%';
const months = ['Jan','Feb','Mar','Apr','May','Jun','Jul','Aug','Sep','Oct','Nov','Dec'];
const fmt = iso => Number(iso.slice(-2)) + ' ' + months[Number(iso.slice(5,7))-1];
let choice = 0, csv = '';

function plot(dates, series) {
  const el = byId('plot');
  const w = Math.max(300, Math.round(el.clientWidth)), h = 240;
  el.setAttribute('viewBox', '0 0 '+w+' '+h);
  const v = series.flat(), max = Math.ceil(Math.max(...v)*50)/50;
  const min = Math.min(max-0.02, Math.floor(Math.min(...v)*50)/50);
  const x = i => 46+(w-70)*i/(dates.length-1);
  const y = n => 17+(max-n)/(max-min)*188;
  let svg = '';
  for (let j=0; j<5; ++j) {
    const n=min+(max-min)*j/4;
    svg += '<path stroke="#d6e3e4" stroke-dasharray="3 4" d="M46 '+y(n)+'H'+(w-24)+'"/>';
    svg += '<text x="0" y="'+(y(n)+4)+'">'+n.toFixed(3)+'</text>';
  }
  const ticks = w<530?3:5;
  for(let j=0;j<ticks;++j) {
    const i=Math.round((dates.length-1)*j/(ticks-1));
    svg+='<text x="'+x(i)+'" y="232" text-anchor="middle">'+fmt(dates[i])+'</text>';
  }
  for (const k of [2,1,0]) {
    const pts=series[k].map((n,i)=>x(i)+','+y(n)).join(' ');
    svg+='<polyline points="'+pts+'" stroke="'+['#008776','#4668ab','#b66719'][k]+'" stroke-dasharray="'+['none','7 5','2 5'][k]+'" stroke-width="2.8" stroke-linejoin="round" stroke-linecap="round" fill="none"/>';
  }
  el.innerHTML='<g font-size="13" fill="#496575">'+svg+'</g>';
}

function render() {
  const rows=windowsETF[choice], fee=Number(byId('fee').value), cut=Number(byId('cut').value);
  const params={fee,cut,rf:2,train:60,factors:['temp','wind','sun']};
  const bt=Quant.backtest(rows,params), lab=Quant.lab(rows,params);
  const r=rows.slice(lab.n+1), count=bt.logs.filter(l=>l.pos).length;
  const gross=r.reduce((v,a,i)=>v*(1+a.y*bt.logs[i].pos),1)-1;
  const matched=[1];
  for (const row of r) matched.push(matched.at(-1)*(1+bt.ratio*row.y));
  const control=matched.at(-1)-1, gap=100*(gross-control);
  byId('first').setAttribute('aria-pressed',choice===0);
  byId('last').setAttribute('aria-pressed',choice===1);
  byId('feeVal').textContent=fee+' bp';
  byId('cutVal').textContent=cut+' bp';
  byId('period').textContent=fmt(r[0].date)+' – '+fmt(r.at(-1).date)+' 2026';
  byId('metrics').innerHTML='<span>Net return<b>'+pct(bt.total)+'</b></span><span>Drawdown<b>'+pct(bt.draw)+'</b></span><span>Days invested<b>'+count+' / '+r.length+'</b></span>';
  byId('finding').textContent='Before fees, the strategy returned '+pct(gross)+' and the matched portfolio returned '+pct(control)+'. The difference was '+(gap>0?'+':'')+gap.toFixed(2)+' percentage points.';
  plot(bt.nav.map(a=>a.date), [bt.nav.map(a=>a.value),bt.nav.map(a=>a.benchmark),matched]);
  byId('validation').textContent=lab.n+' training sessions, one gap and '+r.length+' test sessions. Direction correct on '+(100*lab.test.hit).toFixed(1)+'% of days. Test R² = '+lab.test.r2.toFixed(4)+'. RMSE = '+(100*lab.test.rmse).toFixed(3)+' percentage points.';
  const data=bt.logs.map((l,i)=>[l.asof,l.entry,l.date,lab.data[i].estimate/100,l.signal,l.pos,r[i].y,l.ret,l.value]);
  byId('ledger').innerHTML=data.map(a=>'<tr>'+a.slice(0,8).map((x,j)=>'<td>'+(j<3?x:j===5?(x?'ETF':'Cash'):x===null?'—':pct(x))+'</td>').join('')+'</tr>').join('');
  csv='asof,entry,date,fixed,signal,position,actual,net,nav,fee_bp,threshold_bp\r\n'+data.map(a=>a.concat(fee,cut).join(',')).join('\r\n');
}
function choose(k) {choice=k;render();}
byId('first').onclick=()=>choose(0);
byId('last').onclick=()=>choose(1);
byId('fee').oninput=byId('cut').oninput=render;
byId('reset').onclick=()=>{byId('fee').value=8;byId('cut').value=0;choose(0);};
byId('download').onclick=()=>{
  const a=document.createElement('a');
  a.href=URL.createObjectURL(new Blob([csv],{type:'text/csv'}));
  a.download='AtmosQuant-'+windowsETF[choice].at(-1).date+'.csv';
  a.click();setTimeout(()=>URL.revokeObjectURL(a.href),1000);
};
window.addEventListener('resize',render);
render();
