'use strict';
(() => {
const $=id=>document.getElementById(id);
const parentURL='https://github.com/heronlantern-pua/AtmosQuant';
const riskURL='https://heronlantern-pua.github.io/AtmosQuant-Risk/';
const cities=[
  ['深圳','Shenzhen',22.54,114.06],['北京','Beijing',39.90,116.40],
  ['上海','Shanghai',31.23,121.47],['广州','Guangzhou',23.13,113.26],
  ['杭州','Hangzhou',30.27,120.15],['成都','Chengdu',30.57,104.07]
];
const tabs=['weather','risk','esg','etf','brief'];
let english=false, view='weather';
let publication=null;
let src='sample',dayRows=Sample.rows,stamp='',city=0,hour=14,metric='temp_c',paths=1000;
let key='base',plan='original',q=20;
let limit=300000,budget=230,shadow=95,fee=8,cut=0,windowId=1,factor='all';
let calc=null,frames=[],status='',statusBad=false,cityChoice=0;
const t=(zh,en)=>english?en:zh;
const name=()=>src==='local'?t('自定义区域','Custom site'):cities[city][+english];
const mode=()=>({sample:t('合成样例','Synthetic day'),forecast:t('天气预报 · 模拟用电','Forecast · simulated load'),local:t('本地数据','Local CSV')})[src];
const cityDay=()=>dayRows[0].timestamp.slice(0,10);
const weatherCase=k=>({base:t('基准','Base'),heat:t('高温','Heat'),calm:t('低风','Low wind'),cloud:t('弱光','Low sun'),joint:t('复合压力','Combined')})[k];
const planName=p=>p==='original'?t('原计划','Original'):t('负荷移峰','Shifted');
const tab=k=>({weather:t('天气','Weather'),risk:t('电力风控','Power risk'),esg:t('碳预算与 ESG','Carbon & ESG'),etf:t('量化研究','ETF lab'),brief:t('决策简报','Brief')})[k];
const icons={
 weather:'M5 19a4 4 0 0 1 1-8 5.5 5.5 0 0 1 10-1 4.5 4.5 0 0 1 1 9H5ZM15 4V2m4 4 2-2m-2 5h3',
 risk:'M12 2 4 5v7q0 6 8 10 8-4 8-10V5ZM13 7l-4 6h4l-1 4 4-7h-4z',
 esg:'M3 21 16 8M6 18C-1 7 10 4 21 3c0 11-3 19-15 15Z',
 etf:'M3 4v16h18M6 15l5-6 4 3 6-8m-4 0h4v4',
 brief:'M5 2h10l4 4v16H5zM9 11h6m-6 4h6M14 2v5h5',
 sun:'M7 12a5 5 0 1 0 10 0 5 5 0 1 0-10 0M12 1v2m0 18v2M1 12h2m18 0h2M4 4l2 2m12 12 2 2M4 20l2-2M18 6l2-2',
 wind:'M3 8h11a3 3 0 1 0-3-3M3 12h15a3 3 0 1 1-3 3M3 16h4a2 2 0 1 1-2 2',
 heat:'M10 14V5a2 2 0 0 1 4 0v9a4 4 0 1 1-4 0M12 10v8M18 6h3M18 10h2',
 joint:'M9 17H6a4 4 0 0 1 0-8 6 6 0 0 1 11-1 4.5 4.5 0 0 1 2 9h-2M13 11l-3 5h5l-3 6',
 up:'M12 16V3m-5 5 5-5 5 5M3 15v5h18v-5',down:'M12 3v12m-5-5 5 5 5-5M3 15v5h18v-5',
 arrow:'M4 12h16m-6-6 6 6-6 6', pin:'M20 10c0 5-8 12-8 12S4 15 4 10a8 8 0 1 1 16 0M9 10a3 3 0 1 0 6 0 3 3 0 1 0-6 0',
 refresh:'M20 11a8 8 0 1 0-1 6M20 5v6h-6', close:'M6 6l12 12M18 6 6 18',
 data:'M4 5a8 3 0 1 0 16 0 8 3 0 1 0-16 0M4 5v14a8 3 0 0 0 16 0V5M4 12a8 3 0 0 0 16 0',
 clock:'M12 7v5l4 2M3 12a9 9 0 1 0 18 0 9 9 0 1 0-18 0'
};
const icon=k=>'<svg class="ico" aria-hidden="true" viewBox="0 0 24 24"><path d="'+icons[k]+'"/></svg>';
const fmt=(n,d=0)=>Number(n).toLocaleString('en-US',{minimumFractionDigits:d,maximumFractionDigits:d});
const pct=(x,d=2)=>fmt(x*100,d)+'%';
const cash=x=>'¥'+fmt(x);
const signed=(x,d=2)=>(x>0?'+':'')+fmt(x,d);
const mark=(v,unit='')=>v+(unit?' <small>'+unit+'</small>':'');
const tag=(label,cls='')=>'<span class="tag '+cls+'">'+label+'</span>';
const pass=ok=>tag(ok?t('通过','Pass'):t('超限','Breach'),ok?'good':'bad');
const action=(id,text,cls='')=>'<button type="button" class="'+cls+'" data-do="'+id+'">'+text+'</button>';
const link=(href,text,cls='')=>'<a href="'+href+'" class="'+cls+'" target="_blank" rel="noopener noreferrer">'+text+' ↗</a>';
const dataLine=(key,val,cls='')=>'<div class="dataLine row"><span>'+key+'</span><b class="'+cls+'">'+val+'</b></div>';
const note=(msg,bad=false)=>'<div class="light sep'+(bad?' warn':'')+'">'+msg+'</div>';
const tile=(title,value,label,cls='')=>'<div class="metric '+cls+'"><div class="muted">'+title+'</div><strong>'+value+'</strong><div class="small">'+label+'</div></div>';
const subtitle=(title,details,tools='')=>'<section class="row top flow"><div><h1>'+title+'</h1><p class="muted">'+details+'</p></div><div class="flex">'+tools+'</div></section>';
const chips=(id,items,selected,flat=true)=>'<div class="chips '+(flat?'flat':'')+'">'+items.map(([value,label])=>'<button data-set="'+id+'" data-value="'+value+'" aria-pressed="'+(selected===value)+'">'+label+'</button>').join('')+'</div>';
const table=(header,rows,focus=-1)=>'<div class="table"><table><thead><tr>'+header.map(v=>'<th scope="col">'+v+'</th>').join('')+'</tr></thead><tbody>'+rows.map((r,i)=>'<tr class="'+(i===focus?'focus':'')+'">'+r.map(v=>'<td>'+v+'</td>').join('')+'</tr>').join('')+'</tbody></table></div>';
const ledgerPanel=(label,content)=>'<details class="panel sep"><summary>'+label+'</summary>'+content+'</details>';
const download=(name,label)=>action(name,icon('down')+label,'link');
const slider=(id,label,value,lo,hi,step,unit)=>'<div class="control"><div class="row"><label for="'+id+'">'+label+'</label><strong id="val-'+id+'">'+value+' '+unit+'</strong></div><input type="range" id="'+id+'" min="'+lo+'" max="'+hi+'" value="'+value+'" step="'+step+'" data-unit="'+unit+'"><div class="row small"><span>'+lo+'</span><span>'+hi+'</span></div></div>';
const sum=Climate.sum, pad=Climate.pad;
const wx=()=>Climate.weather(dayRows,key);
const history=()=>Climate.history(windowId,fee,cut,key,factor);
const expr=k=>({base:t('原始输入','No stress applied'),heat:t('气温 +3°C','Temperature +3°C'),calm:t('风速 ×0.55','Wind ×0.55'),cloud:t('辐照 ×0.35','GHI ×0.35'),joint:t('气温 +3°C、风速 ×0.55、辐照 ×0.35','+3°C, wind ×0.55, GHI ×0.35')})[k];
const getRun=()=>calc ||= Climate.simulate(dayRows,paths);
function current(){
  const run=getRun(), arm=run[plan], c=arm.cases[key], cost=c.grid[q], screen=Climate.screen(run,limit,budget,shadow);
  // Preserve the local paths and all custom screens. Use the paired Flask values at 1,000 paths.
  const result=publication && paths===1000 && window.AQFeeds?.selectRisk(publication,plan,key,q);
  return {run,arm,c:result?{...c,carbon:result.carbon}:c,cost:result?result.cost:cost,
    screen,now:arm.frontier[q],passes:arm.frontier[q].es<=limit && arm.p95<=budget};
}
const planToggle=()=>chips('plan',['original','shifted'].map(p=>[p,planName(p)]),plan);
const pathsSwitch=()=>chips('paths',[[1000,t('1,000 条路径','1,000 paths')],[10000,t('10,000 条路径','10,000 paths')]],paths);
const origin=()=>name()+' · '+cityDay()+' · '+weatherCase(key)+' · '+planName(plan);
const isDefault=()=>src==='sample' && paths===1000 && limit===300000 && budget===230 && shadow===95;
const riskLink=()=>isDefault()?riskURL+'#'+new URLSearchParams({case:key,mw:q,plan,lang:english?'en':'zh',view:view==='esg'?'esg':'scenarios'}):riskURL;
const riskJump=()=>link(riskLink(),isDefault()?t('在风控子站查看同一方案','Open matching Risk view'):t('子站默认样例（不传数据）','Risk sample only · no data shared'));
const sourceText=()=>src==='sample'?t('天气、负荷、电价与排放因子均为模拟值。','Weather, demand, price and intensity are synthetic.'):src==='local'?t('使用本地文件，未上传。','Local file. No data uploaded.'):publication ?
  'Flask · '+(publication.weather.sources.includes('met_no')?'Open-Meteo + MET Norway':'Open-Meteo')+
  t(' 定时预报，经营参数为模拟值。',' scheduled forecast with synthetic operating inputs. ')+stamp :
  t('Open-Meteo 预报，其他经营参数沿用合成样例。','Open-Meteo forecast with simulated operating inputs.')+' '+stamp;
const teal='#07877b', blue='#317aca', orange='#de8238', grey='#8198ae';

function chart(id,series,labels,unit,interactive=false,height=222) {
  frames.push({id,series,labels,unit,interactive,height});
  return '<div class="chart" id="'+id+'"><svg tabindex="0" role="img" aria-label="'+series.map(s=>s.label).join(', ')+', '+unit+'"></svg></div>';
}
const legend=series=>'<div class="legend">'+series.map(s=>'<span><b style="background:'+s.color+'"></b>'+s.label+'</span>').join('')+'</div>';
const hrs=Array.from({length:24},(_,i)=>pad(i)+':00');
function paint(f) {
  const box=$(f.id);if(!box)return;
  const svg=box.querySelector('svg'),width=box.clientWidth;
  if(width<80)return;
  const {id,series,labels,unit,interactive}=f;
  const H=width<550?188:f.height,n=labels.length,vals=series.flatMap(s=>s.values);
  const low=Math.min(...vals), high=Math.max(...vals), span=high-low;
  const step=Math.max(0.01,Math.ceil((span||1)/4*100)/100);
  const lo=low-Math.max(step*.34,.01),hi=high+Math.max(step*.46,.01);
  const labelNum=v=>fmt(v,span<2?2:span<12?1:0);
  const L=Math.max(34,labelNum(hi).length*7+10),R=width-(n===24?19:24),T=19,B=H-29;
  const x=i=>L+i*(R-L)/(n-1),y=v=>B-(v-lo)*(B-T)/(hi-lo);
  const text=(a,b,v,anchor='middle',color='#657e8d')=>'<text x="'+a+'" y="'+b+'" text-anchor="'+anchor+'" font-size="11" fill="'+color+'">'+v+'</text>';
  let html='<defs><linearGradient id="'+id+'grad" x1="0" x2="0" y1="0" y2="1"><stop stop-color="'+series[0].color+'" stop-opacity=".22"/><stop offset="1" stop-color="'+series[0].color+'" stop-opacity=".025"/></linearGradient></defs>';
  for(let i=0;i<=4;i++){
    const v=low+i*(span||1)/4,pos=y(v);
    if(pos<T-6)continue;
    html+='<path d="M'+L+' '+pos+'H'+R+'" stroke="#e4eced" stroke-dasharray="4 4"/>'+text(L-10,pos+4,labelNum(v),'end');
  }
  const gap=Math.ceil(n/(width<540?5:9));
  for(let i=0;i<n;i++)if(i===n-1 || (i%gap===0 && n-i>gap*.62))html+=text(x(i),H-6,labels[i]);
  series.forEach((s,k)=>{
    const path=s.values.map((v,i)=>(i?'L':'M')+x(i).toFixed(2)+' '+y(v).toFixed(2)).join(' ');
    if(k===0)html+='<path fill="url(#'+id+'grad)" d="'+path+' V'+B+'H'+L+'Z"/>';
    html+='<path fill="none" d="'+path+'" stroke="'+s.color+'" stroke-width="'+(k===0?2.9:2.2)+'" stroke-linecap="round" stroke-linejoin="round" '+(s.dashed?'stroke-dasharray="6 5"':'')+'/>';
    if(interactive)html+=s.values.map((v,i)=>'<circle cx="'+x(i)+'" cy="'+y(v)+'" r="3" fill="white" stroke="'+s.color+'" stroke-width="1.6"/>').join('');
  });
  svg.style.height=H+'px';
  svg.innerHTML=html+'<g class="mark"></g>';
  let index=interactive?hour:n-1;
  function inspect(i){
    index=Math.min(n-1,Math.max(i,0));
    if(interactive){hour=index;hourInfo()}
    const xs=x(index),v=series[0].values[index],ys=y(v),ww=Math.min(R-L,interactive?112:172);
    const bx=Math.max(1,Math.min(width-ww-1,interactive?xs-ww/2:xs>width/2?xs-ww-9:xs+9));
    const by=interactive?Math.max(1,ys-39):T;
    const label=labels[index]+'  '+fmt(v,unit==='W/m²'?0:unit==='%'?2:1)+' '+unit;
    const card=interactive?text(bx+ww/2,by+17,label,'middle','white'):text(bx+10,by+17,labels[index]+'  ·  '+unit,'start','white')+series.map((s,j)=>text(bx+10,by+36+j*17,s.label+'  '+fmt(s.values[index],2),'start','white')).join('');
    svg.querySelector('.mark').innerHTML='<path d="M'+xs+' '+T+'V'+B+'" stroke="'+series[0].color+'" stroke-dasharray="4 4"/><circle cx="'+xs+'" cy="'+ys+'" r="5.5" stroke="white" stroke-width="2" fill="'+series[0].color+'"/><rect x="'+bx+'" y="'+by+'" width="'+ww+'" height="'+(interactive?27:28+series.length*17)+'" rx="7" fill="#11384e" />'+card;
    svg.setAttribute('aria-label',series.map(s=>s.label+' '+fmt(s.values[index],2)+' '+unit).join(', ')+' '+labels[index]);
  }
  if(interactive)inspect(hour);
  const event=e=>inspect(Math.round((e.clientX-svg.getBoundingClientRect().left-L)/(R-L)*(n-1)));
  svg.onpointermove=event;svg.onpointerdown=event;
  svg.onpointerleave=svg.onblur=()=>{if(!interactive)svg.querySelector('.mark').innerHTML=''};
  svg.onkeydown=e=>{if(['ArrowLeft','ArrowRight'].includes(e.key)){e.preventDefault();inspect(index+(e.key==='ArrowLeft'?-1:1))}};
}
function hourInfo(){
  const el=$('reading');if(!el)return;
  const r=wx()[hour];
  $('heroTemp').innerHTML=fmt(r.temp_c,1)+'<sup>°C</sup><small>'+hrs[hour]+' · UTC+8</small>';
  el.innerHTML='<span>'+icon('wind')+t('80 米风速 ','80 m wind ')+fmt(r.wind_ms,1)+' m/s</span><span>'+icon('sun')+t('辐照 ','GHI ')+fmt(r.ghi_wm2)+' W/m²</span>';
}
function studyResults(){
  return link('docs/results.html?lang='+t('zh','en')+
    (['risk','esg','brief'].includes(view)?'#power':'#etf'),t('研究结果','Research results'));
}
function historicalLink(power=false){
  const destination=power ? riskURL+'history.html' : 'history.html';
  const title=power?t('1,461 天电力回测','1,461-day power replay'):t('946 日样本外研究','946-session ETF study');
  return link(destination+'?lang='+t('zh','en'),title);
}
function weatherPage(){
  const rows=wx(),temp=rows.map(r=>r.temp_c),hi=Math.max(...temp),lo=Math.min(...temp);
  const m={temp_c:[t('气温','Temperature'),'°C',teal],wind_ms:[t('风速','Wind'),'m/s',blue],ghi_wm2:[t('太阳辐照','Irradiance'),'W/m²',orange]};
  const a=rows.map(r=>r[metric]), [label,unit,color]=m[metric],p=a.indexOf(Math.max(...a));
  const r=current(),h=history();
  const entry=(k,title,value,info)=>'<a class="pathway" href="#'+k+'"><div class="row"><div class="flex"><span class="tile">'+icon(k)+'</span><h3>'+title+'</h3></div>'+icon('arrow')+'</div><p class="muted">'+info+'</p><div class="flex" style="margin-top:5px"><span class="val">'+value+'</span></div></a>';
  const citiesList=cities.map(([zh,en],i)=>'<option value="'+i+'" '+(cityChoice===i?'selected':'')+'>'+t(zh,en)+'</option>').join('');
  return '<section class="hero '+(['cloud','joint'].includes(key)?'dim':'')+'"><div class="place">'+icon('pin')+'<h1>'+name()+'</h1>'+tag(weatherCase(key))+'</div><div class="temp" id="heroTemp"></div><div class="muted">'+t('全天气温 ','Daily range ')+fmt(lo,1)+' – '+fmt(hi,1)+' °C · '+t('最高温时刻 ','Peak ')+hrs[temp.indexOf(hi)]+'</div><div class="weatherdata" id="reading"></div><div class="city"><select id="city" aria-label="'+t('预报城市','Forecast city')+'">'+citiesList+'</select>'+action('live',icon('refresh')+t('获取明日预报','Get tomorrow’s forecast'),'primary')+'</div>'+
  (publication?'<div class="small">Flask · '+stamp+' · '+action('refresh-direct',t('直连刷新','Refresh directly'),'link')+'</div>':'')+'</section>'+
  '<section class="panel sep"><div class="row flow"><div class="flex"><h2>'+t('24 小时天气','24-hour weather')+'</h2><span class="muted">'+unit+'</span></div>'+chips('metric',Object.keys(m).map(k=>[k,m[k][0]]),metric)+'</div>'+
  chart('metChart',[{values:a,label,color}],hrs,unit,true,186)+
  '<div class="row under"><div class="group"><span class="dot"></span>'+label+' · '+t('峰值 ','Max ')+fmt(a[p],metric==='ghi_wm2'?0:1)+' '+unit+' · '+hrs[p]+'<span> / </span>'+expr(key)+'</div>'+download('wxCsv',t('逐小时数据','Hourly CSV'))+'</div></section>'+
  '<div class="row sectionname"><h2>'+t('从天气到金融决策','From weather to financial decisions')+'</h2>'+'<div class="group">'+studyResults()+historicalLink()+historicalLink(true)+'</div>'+'</div><div class="grid3">'+
  entry('risk',t('电力采购风险','Procurement risk'),cash(r.cost.es95),weatherCase(key)+' · '+t('最贵 5% 模拟日的平均成本','Mean of costliest 5% of days'))+
  entry('esg',t('碳预算与 ESG','Carbon & ESG'),fmt(r.c.carbon.p95,2)+' tCO₂e',weatherCase(key)+' · '+t('补电排放第 95 百分位','P95 of purchased-power emissions'))+
  entry('etf',t('新能源 ETF 研究','Clean energy ETF'),h.count+' / '+h.ledger.length+t(' 日',' days'),t('深圳历史样本 · 符合筛选条件的测试日','Shenzhen · matching historical test days'))+'</div>'+
  '<div class="small sep">'+sourceText()+' '+t('图中城市为示意图。历史 ETF 回测独立于预报。','Illustrative skyline. ETF returns are historical and independent of forecasts.')+'</div>';
}

const numberBox=(id,label,v,max)=>'<label class="row control" for="'+id+'"><span>'+label+'</span><input id="'+id+'" type="number" required min="'+(id==='limit'?1:0)+'" max="'+max+'" step="0.01" value="'+v+'"></label>';
function policyControls(){
  return '<form id="rules"><h2>'+t('调整审核条件','Review limits')+'</h2>'+
    numberBox('limit',t('日成本 ES 上限（元）','ES ceiling · CNY'),limit,1e9)+
    numberBox('budget',t('日碳预算（tCO₂e）','Carbon budget · tCO₂e'),budget,1e6)+
    numberBox('shadow',t('内部碳价（元/吨）','Shadow price · CNY/t'),shadow,1e6)+
    '<div class="row"><button type="submit" class="primary">'+t('重新筛选','Recalculate')+'</button>'+action('restore',t('恢复默认值','Defaults'),'link')+'</div></form>';
}
function candidate(s){
  if(!s.best)return note(t('没有同时通过两项限额的方案，需要上报。请复核输入或重新制定用电计划。','Escalate. No combination meets both limits. Review assumptions or redesign the plan.'),true);
  const p=s.best,now=p.plan===plan&&p.choice.mw===q;
  return note('<b>'+t('待复核方案','Candidate for review')+' · '+planName(p.plan)+' · '+p.choice.mw+' MW</b><div>'+t('在所有通过双限额的组合中，基准成本与内部碳成本之和最低。','Lowest baseline expense including the shadow cost among passing combinations.')+'</div>'+(now?'':action('choose',t('查看该组合','Show candidate')+' →','link')));
}
function energyPage(){
 const {arm,c,cost,run,screen,now,passes}=current(),gap=c.hours.map(x=>x.gap),peak=gap.indexOf(Math.max(...gap));
 const series=[{label:t('平均缺口','Mean gap'),color:teal,values:gap},
   {label:'P90',color:blue,values:c.hours.map(x=>x.p90)},
   {label:t('保护容量','Cap'),color:orange,values:gap.map(()=>q),dashed:true}];
 const comp=Climate.scenarios.map(k=>{
   const a=arm.cases[k], g=a.grid[q];
   return [weatherCase(k),fmt(sum(a.hours.map(v=>v.gap)),1),cash(g.mean),cash(g.var95),cash(g.es95),
      pct(Climate.over(a.costs[q],limit)/paths),fmt(a.carbon.p95,2),pass(g.es95<=limit && a.carbon.p95<=budget)];
 });
 return subtitle(t('次日补电风险','Day-ahead procurement'),origin()+' · '+expr(key),planToggle())+
  '<div class="metrics">'+
  tile(t('预计补电量','Expected purchases'),mark(fmt(sum(gap),1),'MWh'),t('按小时累计正缺口','Sum of hourly shortfalls'))+
  tile(t('预计日成本','Daily mean cost'),cash(cost.mean),t('含保护费及适用的移峰补偿','Includes fees and any incentives'))+
  tile('VaR 95%',cash(cost.var95),t('日成本超过上限概率 ','Above limit ')+pct(Climate.over(c.costs[q],limit)/paths))+
  tile('ES 95%',cash(cost.es95),t('成本最高的 5% 模拟日均值','Mean cost of worst 5%'),'dark')+'</div>'+
  '<div class="split sep"><section class="panel"><div class="row flow"><h2>'+t('逐小时补电缺口','Hourly shortfall')+' · MW</h2>'+legend(series)+'</div>'+
  chart('gapChart',series,hrs,'MW',false,231)+
  '<div class="under">'+t('平均缺口峰值 ','Peak mean gap ')+hrs[peak]+' · '+fmt(gap[peak],1)+' MW · '+t('该时段平均现货价 ','Mean spot price ')+cash(c.hours[peak].spot)+'/MWh</div>'+
  '<div class="small sep">'+t('价格保护只改变支付金额。风电、光伏、固定供电与用户需求共同决定实际缺口。','A price cap changes the payment. Wind, solar, contracted supply and demand determine the gap.')+'</div></section>'+
  '<section class="panel"><div class="row"><h2>'+t('价格保护','Hourly price cap')+'</h2>'+pass(now.es<=limit)+'</div>'+
  slider('mw',t('每小时覆盖量','Volume per hour'),q,0,24,1,'MW')+
  dataLine(t('执行价 / 每小时每 MW 费率','Strike / hourly fee per MW'),'¥560 / ¥27')+
  dataLine(t('全天保护费','Daily premium'),cash(q*24*27))+
  dataLine(t('最高 ES · ','Worst ES · ')+weatherCase(now.worst),cash(now.es),now.es<=limit?'good':'bad')+
  dataLine(t('成本与碳预算双审核','Both limits'),passes?t('待复核','Review'):t('未通过','Fail'),passes?'good':'bad')+
  candidate(screen)+'</section></div>'+
  '<section class="panel sep"><div class="row flow"><h2>'+t('五种天气的成本与排放','Cost and emissions across weather cases')+'</h2>'+pathsSwitch()+'</div>'+
  table([t('天气','Case'),'MWh',t('平均成本','Mean'),'VaR 95%','ES 95%',t('成本超限','P(over)'),t('排放 P95','CO₂e P95'),t('两项限额','Both limits')],comp,Climate.scenarios.indexOf(key))+
  '<div class="row under"><span>'+t('日成本 ES 上限 ','ES ceiling ')+cash(limit)+' · '+t('碳预算 ','Carbon budget ')+fmt(budget,2)+' tCO₂e</span><a href="#esg" class="btn primary">'+t('调整双限额','Adjust limits')+' →</a></div></section>'+
  stabilityPanel()+
  ledgerPanel(t('查看供需明细与价格','Hourly balance and prices'),table([t('时刻','Time'),t('负荷','Load'),t('固定电量','Firm'),t('风电','Wind'),t('光伏','PV'),t('补电','Gap'),t('均价','Spot')],c.hours.map((r,i)=>[hrs[i],...[r.load,dayRows[i].firm_mw,r.wind,r.solar,r.gap,r.spot].map(v=>fmt(v,2))]))+
    '<p class="small sep">'+t('单位为 MW 和元/MWh。每条路径先对缺口取非负值再计算均值。','MW and CNY/MWh. Each gap is clipped to zero before averaging.')+'</p>')+
  '<div class="row under">'+riskJump()+download('hourCsv',t('供需数据','Hourly data'))+'</div>';
}
function carbonPage(){
  const {run,c,arm,now,screen,passes}=current();
  const orig=run.original.cases[key], shifted=run.shifted.cases[key], change=shifted.carbon.mean-orig.carbon.mean;
  const series=[{label:planName('original'),color:blue,values:orig.hours.map(r=>r.tco2e)},{label:planName('shifted'),color:teal,values:shifted.hours.map(r=>r.tco2e)}];
  const rate=c.carbon.mean*shadow;
  const rows=screen.plans.map(p=>[planName(p.plan),p.choice?p.choice.mw+' MW':'—',p.choice?cash(p.choice.base):'—',p.choice?cash(p.choice.es):'—',
     fmt(p.carbon,2),p.total===null?'—':cash(p.total),pass(p.eligible)]);
  return subtitle(t('补电碳预算与 ESG 审核','Carbon budget & ESG checks'),origin()+' · '+q+' MW',planToggle())+
  '<div class="metrics">'+tile(t('当前情景 · 平均补电排放','Mean emissions'),mark(fmt(c.carbon.mean,2),'tCO₂e'),t('仅计算额外购电部分','Incremental purchases only'))+
  tile(t('移峰前后平均排放差','Shift effect on mean'),mark(signed(change),'tCO₂e'),t('移峰方案减去原计划','Shifted minus original'))+
  tile(t('五种天气 · 最高排放 P95','Worst emissions P95'),mark(fmt(arm.p95,2),'tCO₂e'),t('日碳预算 ','Budget ')+fmt(budget,2)+' tCO₂e')+
  tile(t('内部碳成本','Shadow cost'),cash(rate),t('内部碳价上涨 15% 后 ','At +15% price ')+cash(rate*1.15),'dark')+'</div>'+
  '<div class="split sep"><section class="panel"><div class="row flow"><h2>'+t('每小时补电排放','Hourly emissions')+' · tCO₂e</h2>'+legend(series)+'</div>'+
  chart('carbonPlot',series,hrs,'tCO₂e',false,206)+
  '<div class="under">'+t('移峰后，当前天气下的 ES 变化为 ','Shift effect on current ES ')+signed(shifted.grid[q].es95-orig.grid[q].es95,2)+t(' 元。碳成本用于比较，单独列示。',' CNY. Shadow cost is separate from cash expense.')+'</div></section>'+
  '<section class="panel">'+policyControls()+'</section></div>'+
  '<div class="grid2 sep"><section class="panel"><div class="row"><h2>'+t('当前组合的 ESG 审核','Current ESG controls')+'</h2>'+pass(passes)+'</div>'+
  dataLine(t('E · 碳预算余额','E · Carbon headroom'),signed(budget-arm.p95)+' tCO₂e',arm.p95<=budget?'good':'bad')+
  dataLine(t('S · 实施移峰量与补偿','S · Transfer and incentive'),(plan==='shifted'?fmt(run.moved,1):'0')+' MWh / '+cash(plan==='shifted'?run.payout:0))+
  dataLine(t('S · 同意额度、受保护负荷及电量守恒','S · Consent, floor and energy'),t('输入校验通过','Inputs checked'),'good')+
  dataLine(t('G · 最差成本余量','G · ES headroom'),signed(limit-now.es)+t(' 元',' CNY'),now.es<=limit?'good':'bad')+
  '<p class="small sep">'+t('按输入额度检查，未核验真实用户授权。负数表示超限。','Checks use declared limits. Actual consent needs verification. Negative headroom is a breach.')+'</p></section>'+
  '<section class="panel"><h2>'+t('全情景筛选结果','Screen across all cases')+'</h2>'+candidate(screen)+
  '<div class="row under"><a href="#risk">'+t('调整保护容量','Adjust cap')+' →</a><a href="#brief" class="btn">'+t('查看简报','Open brief')+' →</a></div></section></div>'+
  '<section class="panel sep"><div class="row wrap"><h2>'+t('两种用电计划各自的成本候选','Cost candidate for each load plan')+'</h2>'+download('planCsv',t('导出审核表','Export checks'))+'</div>'+
  table([t('方案','Plan'),t('容量','Cap'),t('基准均值','Base mean'),t('最高 ES','Worst ES'),t('最高排放 P95','Worst CO₂e P95'),t('含内部碳成本','With shadow cost'),t('双限额','Both limits')],rows,plan==='original'?0:1)+
  '<p class="under">'+t('固定每一项计划，分别求成本合格且基准成本最低的容量，再审核碳预算。这里只估算额外补电的排放，未扣除抵消量，也不能证明企业已碳中和。','Find the lowest baseline expense within the ES limit per plan, then test carbon. Only incremental purchases are counted. No offsets or corporate neutrality claims.')+'</p></section>';
}
function modelCheck(h) {
  const b=h.comparison;
  const metric=(name,obs,count)=>[name,count,obs.hits+' / '+b.count,pct(obs.hits/b.count,1),fmt(obs.rmse,3)];
  const change=b.lagWeather.rmse-b.lag.rmse;
  const dir=b.direction<0?t('跌','down'):b.direction>0?t('涨','up'):t('持平','flat');
  return '<section class="panel sep"><div class="row flow"><h2>'+
    t('加入气象因子，预测误差变小了吗？','Does weather reduce forecast error?')+'</h2>'+
    tag('Δ RMSE '+signed(change,3)+' pp',change>0?'bad':'good')+'</div>'+
    table([t('固定模型','Fixed forecast'),t('训练日','Training days'),t('方向命中','Correct signs'),
      t('准确率','Accuracy'),t('均方根误差（百分点）','RMSE (pp)')],[
      metric(t('训练期平均收益','Training mean'),b.mean,b.train),
      metric(t('所选气象因子','Selected weather'),b.weather,b.train),
      metric(t('T−2 当日收益率','Return at T−2'),b.lag,b.train-2),
      metric(t('T−2 收益率 + 所选气象因子','T−2 return + weather'),b.lagWeather,b.train-2)],3)+
    '<p class="muted sep">'+t('只比较后两行。两组都从第 3 个交易日开始训练，测试日期相同。误差差值为正，表示加入天气后误差变大。',
    'Compare the last two rows. Both train from session three and use the same test dates. A positive difference means weather increased the error.')+'</p>'+
    '<div class="under">'+t('按训练期多数方向始终预测“','The most frequent direction in training was “')+dir+
    t('”，命中 ','”. Repeating it gave ')+b.majority+' / '+b.count+t(' 天。两个测试期有 19 天重合。',' correct signs. The windows share 19 test dates.')+'</div></section>';
}

// Keep scenario draws fixed when a reviewer changes a limit, plan or cap.
let sweep=null;
function stabilityTable(){
  return sweep ? Climate.stabilityAt(sweep,plan,q,limit,budget) : [];
}
async function repeatRuns(){
  const inputs=dayRows, n=paths, rows=[Climate.stabilityRow(getRun())];
  for(let seed=1730;seed<=1733;seed++){
    $('busy').textContent=t('正在复算第 ','Simulating run ')+(seed-1728)+' / 5';
    await new Promise(resolve=>requestAnimationFrame(()=>requestAnimationFrame(resolve)));
    if(inputs!==dayRows || n!==paths)return;
    rows.push(Climate.stabilityRow(Climate.simulate(inputs,n,seed)));
  }
  sweep=rows;
}
function stabilityPanel(){
  const rows=stabilityTable();
  const header='<section class="panel sep"><div class="row flow"><h2>'+
    t('换一组随机数，方案还通过吗？','Does the same cap pass across seeds?')+'</h2>';
  const scope=planName(plan)+' · '+q+' MW · '+fmt(paths)+t(' 条路径 / 情景',' paths per case');
  if(!rows.length)return header+action('repeat',t('复算 5 组','Run five seeds'),'primary')+'</div>'+
    '<p class="muted sep">'+scope+t('。默认结果使用种子 1729。保持输入不变，用另外四组随机数检查成本和排放限额。',
    '. The default uses seed 1729. Repeat with four more seeds at the same physical inputs and limits.')+'</p></section>';
  const passes=rows.filter(r=>r.passes).length;
  return header+tag(passes+' / 5 '+t('组通过','pass'),passes===5?'good':'bad')+'</div>'+
    '<p class="muted sep">'+scope+t('。每组均取五种天气下各指标的最差值。',' · Worst ES and P95 across all five cases in each run.')+'</p>'+
    table([t('随机种子','Seed'),t('成本 ES（元）','Cost ES (CNY)'),t('成本余量（元）','Headroom (CNY)'),
      t('排放 P95（吨）','Emissions P95 (tCO₂e)'),t('双限额','Both limits')],
      rows.map(r=>[r.seed,fmt(r.es,2),signed(r.headroom,2),fmt(r.p95,4),pass(r.passes)]),0)+
    '<div class="row flow under"><span>'+t('通过次数反映抽样波动，不能推算实际履约概率。','These counts measure sampling variation. They do not estimate real-world success rates.')+
    '</span>'+download('stability',t('复算记录 CSV','Seed results CSV'))+'</div></section>';
}

function etfPage(){
 const h=history(),bt=h.bt, opts=[['all',t('三因子','All three')],['temp',t('气温','Temp')],['wind',t('风速','Wind')],['sun',t('辐照','Solar')]];
 const series=[{label:t('策略净值','Strategy net'),color:teal,values:bt.nav.map(r=>(r.value-1)*100)},
  {label:t('持有 ETF','Buy & hold'),color:blue,values:bt.nav.map(r=>(r.benchmark-1)*100)},
  {label:t('等敞口毛收益','Matched gross'),color:grey,dashed:true,values:[0,...h.ledger.map(r=>(r.matched-1)*100)]}];
 const condition={base:t('全部测试日','All test days'),heat:t('气温高于样本训练均值','Temperature above training mean'),calm:t('风速低于样本训练均值','Wind below training mean'),cloud:t('辐照低于样本训练均值','Radiation below training mean'),joint:t('气温偏高、风速与辐照偏低','Warmer, calmer and less sunny than training means')}[key];
 return subtitle(t('气象因子与新能源 ETF','Weather factors & clean energy ETF'),t('深圳 · 516160 · 历史数据，独立于次日天气','Shenzhen · 516160 · Historical data, separate from forecasts'),chips('window',[[0,'2026-12-11'],[1,'2026-12-17']],windowId))+
  '<div class="metrics">'+tile(t('固定模型方向准确率','Holdout direction'),pct(h.test.hit,1),h.ledger.length+t(' 个样本外交易日',' test sessions'))+
  tile(t('策略扣费后收益','Net strategy'),pct(bt.total),t('持有 ','Invested ')+h.ledger.filter(r=>r.pos).length+'/'+h.ledger.length+t(' 日',' days'))+
  tile(t('买入并持有','Buy & hold'),pct(bt.bench),t('同期毛收益','Same period, gross'))+
  tile(t('等敞口择时差','Timing gap'),mark(signed(h.delta),t('百分点','pp')),t('同平均仓位 · 费前比较','Same average exposure, gross'),'dark')+'</div>'+
  '<div class="split sep"><section class="panel"><div class="row wrap"><h2>'+t('累计收益率','Cumulative return')+' · %</h2>'+legend(series)+'</div>'+
  chart('finance',series,bt.nav.map(n=>n.date.slice(5)),'%',false,216)+
  '<div class="under">'+t('策略毛收益 ','Gross strategy ')+pct(h.gross)+' · '+t('等敞口毛收益 ','Matched gross ')+pct(h.matched)+' · '+t('最大回撤 ','Max drawdown ')+pct(bt.draw)+'</div></section>'+
  '<section class="panel"><h2>'+t('回测参数','Backtest inputs')+'</h2><div class="sep">'+chips('factor',opts,factor)+'</div>'+
    slider('fee',t('单边交易成本','One-way cost'),fee,0,50,1,'bp')+slider('cut',t('入场阈值','Entry threshold'),cut,-100,100,5,'bp')+
    dataLine(t('样本外 R²','Holdout R²'),h.test.r2===null?'—':fmt(h.test.r2,3))+dataLine('RMSE',fmt(h.test.rmse*100,3)+t(' 个百分点',' pp'))+'</section></div>'+
  modelCheck(h)+
  '<section class="panel sep"><div class="row wrap"><h2>'+t('历史天气切片','Historical weather filter')+' · '+weatherCase(key)+'</h2>'+tag(condition,'multiline')+'</div>'+
  '<p class="big">'+h.count+' / '+h.ledger.length+' <small>'+t('个交易日','test sessions')+'</small></p><p>'+ (h.mean===null?t('符合条件的交易日不足 5 个，隐藏均值。','Fewer than five matches. Mean withheld.'):t('这些交易日的 ETF 平均日收益为 ','Average daily ETF return on these dates: ')+pct(h.mean))+'</p>'+
  '<p class="muted sep">'+t('选择天气只改变历史分组。ETF 使用深圳日均温、10 米最大风速和日总辐射，电力模型使用逐小时值及 80 米风速。两者不拼接。分组只作描述，不给出交易信号。','Weather selection only filters historical sessions. Shenzhen daily means, maximum 10 m wind and daily radiation differ from hourly weather and 80 m wind. No forecast is inserted or traded.')+'</p>'+
  '<div class="row under">'+link('https://btbuweather.com/carbon#lab',t('打开原量化实验室','Original quant lab'))+link('https://heronlantern-pua.github.io/AtmosQuant/demo/',t('独立回测','Standalone replay'))+'</div></section>'+
  ledgerPanel(t('交易记录与模型时间线','Trade ledger and timing'),note(t('扩展窗口训练到 T−2，T−1 收盘调整仓位，T 日收盘计值。等敞口基准使用事后平均仓位。','Expanding window through T−2. Trade at T−1 close and mark at T close. Matched benchmark uses realized average exposure.'))+
    table([t('天气日','As of'),t('入场日','Entry'),t('收益日','Return date'),t('估计收益','Signal'),t('仓位','Weight'),t('实际','Actual'),t('策略净收益','Net')],h.ledger.map(r=>[r.asof,r.entry,r.date,r.signal===null?'—':pct(r.signal),r.pos,pct(r.actual),pct(r.ret)])))+
  '<div class="row under">'+download('trades',t('导出逐日账本','Trade ledger CSV'))+'<a href="#brief">'+t('查看简报','Open brief')+' →</a></div>';
}


function briefing(){
  const {run,arm,c,now,cost,screen,passes}=current(), h=history(), rows=wx();
  const peak=c.hours.reduce((a,b)=>a.gap>b.gap?a:b);
  const briefLine=(a,b,c)=>'<div class="evidence"><b>'+a+'</b><div><h3>'+b+'</h3><p class="muted">'+c+'</p></div></div>';
  const calcChange=run.shifted.cases[key].grid[q].es95-run.original.cases[key].grid[q].es95;
  const coChange=run.shifted.cases[key].carbon.mean-run.original.cases[key].carbon.mean;
  return subtitle(t('次日决策简报','Decision brief'),origin()+' · '+q+' MW · '+fmt(paths)+t(' 条路径 / 情景',' paths per case'),
    action('print',t('打印 / PDF','Print / PDF'))+action('json',icon('down')+t('导出分析记录','Export JSON'),'primary'))+
    '<section class="panel"><div class="row wrap"><h2>'+t('当前组合','Selected combination')+'</h2>'+tag(passes?t('通过双限额 · 待复核','Within limits · review'):t('未通过双限额','Outside limits'),passes?'good':'bad')+'</div>'+
    '<div class="grid2 sep"><div>'+
    dataLine(t('最高日成本 ES / 上限','Worst daily ES / limit'),cash(now.es)+' / '+cash(limit),now.es<=limit?'good':'bad')+
    dataLine(t('最高排放 P95 / 日预算','Worst P95 / budget'),fmt(arm.p95,2)+' / '+fmt(budget,2)+' tCO₂e',arm.p95<=budget?'good':'bad')+
    dataLine(t('当前情景日成本均值','Scenario mean cost'),cash(cost.mean))+'</div><div>'+candidate(screen)+'</div></div></section>'+
    '<section class="panel sep">'+
    briefLine('01',t('气象与电力缺口','Weather and shortfall'),expr(key)+' · '+t('最高温 ','Peak temperature ')+fmt(Math.max(...rows.map(r=>r.temp_c)),1)+'°C · '+t('最大平均缺口 ','Peak mean gap ')+peak.timestamp.slice(-5)+' / '+fmt(peak.gap,1)+' MW')+
    briefLine('02',t('价格保护的作用','Price protection'),t('相对同计划无保护方案，当前情景 ES 变化 ','Change in ES vs no cap, same plan ')+signed(cost.es95-c.grid[0].es95)+' CNY · '+t('保护费已计入。价格保护不影响排放。','Fees included. Price protection does not change emissions.'))+
    briefLine('03',t('移峰的取舍','Shifting tradeoff'),t('固定保护容量，移峰使情景 ES 变化 ','At fixed coverage the shift changes scenario ES by ')+signed(calcChange)+' CNY · '+t('平均补电排放变化 ','Mean emissions change ')+signed(coChange)+' tCO₂e · '+t('转移电量 ','Moved energy ')+fmt(run.moved,1)+' MWh · '+t('补偿 ','Incentive ')+cash(run.payout))+
    briefLine('04',t('独立历史研究 · 深圳 516160','Independent history · Shenzhen 516160'),h.ledger[0].date+' – '+h.ledger.at(-1).date+' · '+t('策略净收益 ','Net strategy ')+pct(h.bt.total)+' · '+t('与等敞口的费前差异 ','Gross timing gap ')+signed(h.delta)+t(' 个百分点。该结果不参与用电计划筛选。',' pp. Excluded from the operating decision.'))+
    '<div class="under">'+sourceText()+' '+t('不代表实际收益、调度指令或碳中和证明。','No realized returns, dispatch instructions or neutrality claims.')+'</div></section>'+
    stabilityPanel()+
    '<section class="panel sep"><h2>'+t('复核清单','Review checklist')+'</h2><ol class="list"><li>'+t('核对预报时效、供电合同和现货报价。','Check forecast date, contracts and prices.')+'</li><li>'+t('验证每小时用户同意额度、受保护负荷及排放因子。','Verify enrollment, protected demand and emissions factors.')+'</li><li>'+t('复算更多路径，检查限额余量。保存输入和筛选记录，待交付后用表计复盘。','Rerun with more paths, review headroom and save the inputs before checking actual meters.')+'</li></ol>'+
    '<div class="row under">'+pathsSwitch()+download('input',t('导出原始输入 CSV','Input CSV'))+download('planCsv',t('方案审核表','Screen CSV'))+'</div></section>';
}
// Only predefined public cases may appear in a shareable fragment.
function syncLink(){
  const share=isDefault() && (key!=='base'||q!==20||plan==='shifted'||english);
  const settings=share?'?'+new URLSearchParams({case:key,mw:q,plan,lang:english?'en':'zh'}):'';
  const hash='#'+view+settings;
  if(location.hash!==hash && (location.hash || settings || view!=='weather')){
    try {window.history.replaceState(null,'',hash)} catch (_) {} // local file viewers
  }
}
function render(){
  syncLink();
  frames=[];
  document.documentElement.lang=english?'en':'zh-CN';
  document.title='AtmosQuant · '+tab(view);
  $('nav').innerHTML=tabs.map(k=>'<a href="#'+k+'" '+(view===k?'aria-current="page"':'')+'>'+icon(k)+tab(k)+'</a>').join('');
  $('lang').textContent=t('EN','中文');
  $('inputBtn').innerHTML=icon('data')+t('数据接入','Inputs');
  const modes=Climate.scenarios.map((k,i)=>[k,icon(['sun','heat','wind','weather','joint'][i])+weatherCase(k)]);
  $('strip').innerHTML='<div class="row flow"><div class="group">'+(view==='etf'?tag(t('历史回测','Historical replay'))+' '+t('深圳 · 样本截至 ','Shenzhen · Through ')+windowsETF[windowId].at(-1).date:tag(mode())+cityDay()+(src!=='sample'?action('sample',t('恢复样例','Reset'),'link'):''))+'</div>'+chips('case',modes,key,false)+'</div>';
  $('notice').hidden=!status;$('notice').textContent=status;
  $('notice').className=statusBad?'':'positive';
  $('page').innerHTML=({weather:weatherPage,risk:energyPage,esg:carbonPage,etf:etfPage,brief:briefing})[view]();
  $('foot').innerHTML='<div><b>AtmosQuant</b> · '+t('气象与金融研究','Weather & finance research')+'<br>'+
    (src==='forecast'&&view!=='etf'?link('https://open-meteo.com/','Weather by Open-Meteo')+(publication?' · '+link('https://api.met.no/','MET Norway'):'')+' · '+link('https://creativecommons.org/licenses/by/4.0/','CC BY 4.0')+' · '+t('小时对齐后使用','Hourly alignment')+' '+stamp:t('仅供研究与人工复核','Research and human review only'))+'</div><div class="group">'+
    studyResults()+link('service.html?lang='+t('zh','en'),t('双源预报与风控','Forecast & risk'))+link('https://btbuweather.com/',t('原天气网站','Weather site'))+link(parentURL,t('主仓库','Main repo'))+link(parentURL+'-Risk',t('风控仓库','Risk repo'))+riskJump()+link(parentURL+'/blob/main/INTEGRATION.md',t('使用说明','Guide'))+'</div>';
  if(['etf','risk','esg','brief'].includes(view)){
    const power=view!=='etf';
    const intro=power?t('丹麦西部 · 历史电价、风光出力与电网排放','West Denmark · Historical prices, renewables and grid emissions'):
      t('深圳 · 47 次按月验证，测试期为 2023 年 1 月至 2026 年 11 月','Shenzhen · 47 monthly tests, January 2023 to November 2026');
    $('page').insertAdjacentHTML('afterbegin','<div class="row flow panel" style="padding:12px 18px;margin-bottom:16px;background:#e7f4f2">'+
       '<span class="muted">'+intro+'</span>'+historicalLink(power)+'</div>');
  }
  for(const f of frames)paint(f);
}
function save(filename,text,mime='text/csv;charset=utf-8') {
  const url=URL.createObjectURL(new Blob([mime.startsWith('text/csv')?'\ufeff':'',text],{type:mime}));
  const a=document.createElement('a');a.download='AtmosQuant-'+filename;a.href=url;a.click();setTimeout(()=>URL.revokeObjectURL(url),3000);
}
function exportFile(which) {
  const {run,arm,c,screen,passes}=current(),hist=history(),rows=wx();
  const prefix=cityDay()+'-'+key+'-'+plan;
  const physical=c.hours.map((r,i)=>({source:src,weather:key,plan, ...rows[i],...r}));
  const plans=screen.plans.map(s=>({day:cityDay(),source:src,paths,plan:s.plan,cost_candidate_mw:s.choice?.mw??'',
    expected_cny:s.choice?.base??'',max_es95_cny:s.choice?.es??'',limit_cny:limit,
    max_p95_tco2e:s.carbon,budget_tco2e:budget,shadow_cny_t:shadow,internal_total:s.total??'',eligible:s.eligible}));
  if(which==='stability')return save(prefix+'-seeds.csv',Climate.csv(stabilityTable().map(r=>({
    date:cityDay(),source:src,...r,limit_cny:limit,budget_tco2e:budget}))));
  if(which==='json'){
    const scenarios=Climate.scenarios.map(k=>({weather:k,...arm.cases[k].grid[q],
      emissions:arm.cases[k].carbon,over:Climate.over(arm.cases[k].costs[q],limit)}));
    const result={schema:1,timestamp:new Date().toISOString(),source:src,place:name(),forecastRetrieved:stamp,
      attribution:publication?publication.attribution:src==='forecast'?'Open-Meteo.com CC BY 4.0. Hourly alignment, synthetic economic assumptions.':null,
      sampleVersion:Sample.version,day:cityDay(),utcOffset:8,case:key,plan,mw:q,passes,paths,config:{...Sample.config,paths,limit},
      carbonSettings:{...Sample.carbon,shadow,budget},inputs:dayRows,scenarios,physical,decision:screen,seedReview:stabilityTable(),
      etf:{symbol:'516160',source:'frozen Shenzhen',feeBp:fee,thresholdBp:cut,factor,hit:hist.test.hit,matchedGapPP:hist.delta,comparison:hist.comparison,
        filter:key,matchedDays:hist.count,matchedMean:hist.mean,ledger:hist.ledger}};
    return save(prefix+'.json',JSON.stringify(result,null,2),'application/json');
  }
  if(which==='input')return save(cityDay()+'-input.csv',Climate.csv(dayRows,Climate.fields));
  if(which==='trades')return save('516160-'+hist.ledger.at(-1).date+'.csv',Climate.csv(hist.ledger.map(r=>({...r,fee_bp:fee,cut_bp:cut,factor}))));
  const data={hourCsv:physical,planCsv:plans,wxCsv:rows.map(r=>({timestamp:r.timestamp,source:src,weather:key,temp_c:r.temp_c,wind_ms:r.wind_ms,ghi_wm2:r.ghi_wm2}))}[which];
  save(prefix+'-'+which+'.csv',Climate.csv(data));
}
function inputs(){
 const d=$('modal');
 d.innerHTML='<div class="row"><h2 id="dialogTitle">'+t('数据接入','Data inputs')+'</h2>'+action('close',icon('close')+t('关闭','Close'),'link')+'</div>'+
 '<p>'+t('先下载模板，替换同一天 00–23 时的 24 行数据。保留列名，使用 UTF-8 纯数字 CSV，按北京时间填写。文件只在本页计算。','Download the template. Replace the 24 rows in order, midnight through 23:00 UTC+8. Keep headers and plain numeric UTF-8 CSV. The file stays in your browser.')+'</p>'+
 '<div class="flex">'+action('template',icon('down')+t('下载模板','Template'))+action('input',t('导出当前输入','Current inputs'))+'</div>'+
 '<p class="muted">'+t('依次填写日期时间、气温、80 米风速、辐照、基础负荷、固定供电、现货价、排放因子、移峰量、同意额度和受保护负荷。','Timestamp, temperature, 80 m wind, irradiance, base load, firm supply, spot price, emissions intensity, shift, consent and protected load.')+'</p>'+
 '<input aria-label="CSV" id="local" type="file" accept=".csv,text/csv"><p role="alert" id="error" class="bad"></p><div class="rule"></div>'+
 '<p class="muted">'+t('天气页优先使用 Flask 定时生成的城市预报。缺失时向 Open-Meteo 发送所选城市坐标和预报参数，需求与价格仍为示例。重新加载页面会清除本地导入。','The weather page checks the Flask publication first. Its fallback sends city coordinates and forecast parameters to Open-Meteo. Demand and prices remain examples. Reloading clears local inputs.')+'</p>'+
 '<div class="row wrap">'+link('https://open-meteo.com/en/terms',t('非商业预报使用条款','Noncommercial forecast terms'))+action('sample',t('恢复合成样例','Reset demo'),'primary')+'</div>';
 d.showModal();
}
function openData(rows,type,locationId=0) {
  dayRows=Climate.validate(rows);src=type;publication=null;calc=null;sweep=null;city=cityChoice=locationId;
  key='base';plan='original';hour=14;stamp=src==='forecast'?new Date().toISOString().slice(0,16).replace('T',' ')+' UTC':'';
  if($('modal').open)$('modal').close();
  status='';
}
function changeView(){
  const [k,query]=location.hash.slice(1).split('?');
  if(query && isDefault()){
    const state=new URLSearchParams(query);
    if(Climate.scenarios.includes(state.get('case')))key=state.get('case');
    if(/^(?:[0-9]|1[0-9]|2[0-4])$/.test(state.get('mw')))q=+state.get('mw');
    if(['original','shifted'].includes(state.get('plan')))plan=state.get('plan');
    if(['zh','en'].includes(state.get('lang')))english=state.get('lang')==='en';
  }
  view=tabs.includes(k)?k:'weather';status='';render();
  const nav=$('nav').querySelector('[aria-current]');
  if(nav)$('nav').scrollLeft=Math.max(0,nav.offsetLeft-$('nav').offsetLeft-65);
  window.scrollTo(0,0);
}
async function working(task) {
  if(!$('busy').hidden)return;
  $('busy').textContent=t('正在更新天气与风险测算…','Updating the weather and risk model…');
  $('busy').hidden=false;
  await new Promise(resolve=>requestAnimationFrame(()=>requestAnimationFrame(resolve)));
  try {await task();render()}
  finally {$('busy').hidden=true}
}
async function fetchDay(direct=false){
  const id=cityChoice, [, ,latitude,longitude]=cities[id];
  const feeds=window.AQFeeds;
  if(feeds && !direct){
    const forecast=await feeds.forecast(feeds.names[id]);
    if(forecast){
      const rows=forecast.hours.map((h,i)=>({...Sample.rows[i],timestamp:h.timestamp,
        temp_c:h.temp_c,wind_ms:h.wind80_ms,ghi_wm2:h.ghi_wm2}));
      openData(rows,'forecast',id);
      publication=forecast.publication;
      stamp=new Date(Date.parse(forecast.fetched_at)+8*3600000).toISOString().slice(0,16).replace('T',' ')+' UTC+8';
      return;
    }
  }
  const request=new URLSearchParams({latitude,longitude,timezone:'Asia/Shanghai',forecast_days:'3',
    hourly:'temperature_2m,wind_speed_80m,shortwave_radiation',wind_speed_unit:'ms'});
  const ctrl=new AbortController(),clock=setTimeout(()=>ctrl.abort(),12000);
  try{
    const response=await fetch('https://api.open-meteo.com/v1/forecast?'+request,{signal:ctrl.signal,credentials:'omit',cache:'no-store'});
    if(!response.ok)throw Error('HTTP '+response.status);
    const day=new Date(Date.now()+32*3600000).toISOString().slice(0,10);
    const rows=Climate.forecast(await response.json(),day);
    openData(rows,'forecast',id);
  }catch(e){
    status=t('未能取得完整的明日天气，已保留原数据。可重试或在“数据接入”导入 CSV。','Forecast unavailable or incomplete. Previous inputs retained. Retry or import a CSV.');
    statusBad=true;
  }finally{clearTimeout(clock)}
}
const resetLimits=()=>{limit=300000;budget=230;shadow=95};
document.addEventListener('click',async e=>{
 const b=e.target.closest('button');if(!b)return;
 const {set,value,do:act}=b.dataset;
 if(b.id==='lang'){
   english=!english;status='';render();return;
 }
 if(b.id==='inputBtn')return inputs();
 if(set){
   if(set==='case')key=value;
   if(set==='plan')plan=value;
   if(set==='factor')factor=value;
   if(set==='window')windowId=+value;
   if(set==='metric')metric=value;
   if(set==='paths'&&paths!==+value)return working(()=>{paths=+value;calc=null;sweep=null});
   render();
   document.querySelector('[data-set="'+set+'"][aria-pressed="true"]')?.focus({preventScroll:true});
   return;
 }
 if(!act)return;
 if(act==='print')return window.print();
 if(act==='template')return save('template.csv',Climate.csv(Sample.rows,Climate.fields));
 if(act==='close')return $('modal').close();
 if(act==='live')return working(fetchDay);
 if(act==='refresh-direct')return working(()=>fetchDay(true));
 if(act==='repeat')return working(repeatRuns);
 if(act==='sample'){
   paths=1000;resetLimits();q=20;openData(Sample.rows,'sample');
   if(location.hash!=='#weather')location.hash='weather';else render();
   return;
 }
 if(act==='choose'){
   const choice=current().screen.best;
   if(choice){q=choice.choice.mw;plan=choice.plan}
 }else if(act==='restore'){resetLimits()}
 else return exportFile(act);
 render();
});
document.addEventListener('input',e=>{
 const el=e.target;
 if(el.type==='range')$('val-'+el.id).textContent=el.value+' '+el.dataset.unit;
});
document.addEventListener('change',async e=>{
 const el=e.target;
 if(el.id==='city')cityChoice=+el.value;
 if(el.type==='range'){
   if(el.id==='mw')q=+el.value;
   if(el.id==='fee')fee=+el.value;
   if(el.id==='cut')cut=+el.value;
   render();$(el.id)?.focus({preventScroll:true});
 }
 if(el.id==='local' && el.files.length){
   try{
     const file=el.files[0];if(file.size>65536)throw Error('size');
     const rows=Climate.readCSV(await file.text());
     openData(rows,'local');
     if(location.hash!=='#weather')location.hash='weather';else render();
   }catch(err){
     const errors={header:t('表头或列数有误','Header or column count'),length:t('必须有 24 条记录','Expected 24 rows'),
       size:t('文件上限为 64 KB','64 KB limit'),date:t('日期不连续或时段有误','Invalid hourly timestamps'),
       consent:t('超出申报的可调整额度','Consent exceeded'),protected:t('低于受保护负荷','Protected load violated'),
       balance:t('全天移峰总量不守恒','Transfers do not balance')};
     if($('error'))$('error').textContent=errors[err.message]||t('数值无效或超出范围 ','Invalid input ')+(err.message.startsWith('value ')?err.message:'');
     el.value='';
   }
 }
});
document.addEventListener('submit',e=>{
 if(e.target.id!=='rules')return;
 e.preventDefault();
 const next=[$('limit'),$('budget'),$('shadow')].map(el=>el.valueAsNumber);
 if(!next.every(Number.isFinite))return;
 [limit,budget,shadow]=next;render();
});
window.addEventListener('resize',()=>frames.forEach(paint));
window.addEventListener('hashchange',changeView);
changeView();
})();
