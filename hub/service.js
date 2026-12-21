'use strict';
(() => {
const $ = id => document.getElementById(id);
const en = new URLSearchParams(location.search).get('lang') === 'en';
const t = (zh,eng) => en ? eng : zh;
const set = (id,text) => { $(id).textContent=text; };
const num = (x,n=2) => Number.isFinite(x) ? x.toLocaleString('en-US',{minimumFractionDigits:n,maximumFractionDigits:n}) : '—';
const home = 'https://heronlantern-pua.github.io/AtmosQuant';
const api = location.hostname.endsWith('.github.io') ? document.documentElement.dataset.api :
  (location.protocol==='file:' ? '' : location.origin);
const feeds=window.AQFeeds;
const refresh=document.createElement('button');
refresh.type='button'; refresh.textContent=t('直连刷新','Refresh directly');
refresh.hidden=true;
$('load').after(refresh);
const cities = {
  shenzhen:['深圳','Shenzhen',22.54,114.06], beijing:['北京','Beijing',39.90,116.40],
  shanghai:['上海','Shanghai',31.23,121.47], guangzhou:['广州','Guangzhou',23.13,113.26],
  hangzhou:['杭州','Hangzhou',30.27,120.15], chengdu:['成都','Chengdu',30.57,104.07]
};
const fill = (id,label,options) => {
  $(id).setAttribute('aria-label',label);
  for (const [value,name] of options) $(id).add(new Option(name,value));
};
const locale = '?lang='+t('zh','en');
document.documentElement.lang=t('zh-CN','en');
$('lang').href='?lang='+t('en','zh'); set('lang',t('EN','中文'));
$('main').href=home+'/history.html'+locale; set('main',t('ETF 长期回测 ↗','ETF study ↗'));
$('power').href=home+'-Risk/history.html'+locale; set('power',t('电力与碳历史研究 ↗','Power study ↗'));
if(api){ $('api').hidden=false; $('api').href=api+'/api/v1'; }
set('title',t('次日天气与用电风险','Weather & procurement risk'));
set('load',t('获取次日预报','Load forecast')); set('reset',t('合成样例','Example'));
set('riskTitle',t('补电成本与排放','Cost & emissions'));
set('etfTitle',t('深圳历史样本回测','Historical Shenzhen replay'));
set('feeText',t('单边成本','One-way fee'));
set('credit',t('预报经对时和计算，仅供非商业研究。','Forecasts aligned and adapted for noncommercial research.'));
set('note',t('选择城市，获取北京时间次日的逐小时预报。浏览器直连时，两家服务商会收到 IP 和城市中心坐标。','Load the next day in UTC+08. Direct requests share your IP and the city center with both providers.'));
fill('city',t('城市','City'),Object.entries(cities).map(([k,v])=>[k,t(...v)]));
fill('case',t('压力情景','Stress'),[['base',t('基准','Base')],['heat',t('高温','Heat')],['calm',t('低风','Low wind')],['cloud',t('阴云','Cloud')],['joint',t('联合压力','Combined')]]);
fill('plan',t('用电计划','Plan'),[['original',t('原计划','Original')],['shifted',t('移峰','Shifted')]]);
fill('mw',t('合约容量','Cap'),Array.from({length:25},(_,i)=>[i,i+' MW']));
fill('panel',t('样本','Panel'),[['original',t('57 日','57 days')],['dec17',t('59 日','59 days')]]);
$('case').value='joint'; $('mw').value='20';

let snapshot, simulation, riskTick=0, etfTick=0;
function sourceName(online,publication){
  if(online) return 'Flask · Python';
  if(!publication) return t('浏览器计算','Browser');
  $('api').hidden=false;
  $('api').href=feeds.directory+'index.json';
  set('api',t('Flask 发布记录 ↗','Flask build record ↗'));
  return t('Flask · 定时生成','Flask · Scheduled');
}
function cards(id,items){
  $(id).replaceChildren(...items.map(([key,value])=>{
    const box=document.createElement('div'),strong=document.createElement('strong');
    box.textContent=key; strong.textContent=value; box.append(strong); return box;
  }));
}
function message(text){ $('message').hidden=!text; set('message',text); }
async function read(url,ms=11000){
  const ctl=new AbortController(), timer=setTimeout(()=>ctl.abort(),ms);
  try{
    const response=await fetch(url,{signal:ctl.signal,credentials:'omit'});
    if(!response.ok) throw Error(String(response.status));
    return await response.json();
  } finally {clearTimeout(timer);}
}
const tomorrow = () => new Date(Date.now()+32*3600000).toISOString().slice(0,10);
const valid = (x,lo,hi) => Number.isFinite(x) && x>=lo && x<=hi ? x : null;
const directCache=new Map();
async function direct(city){
  const day=tomorrow(), last=directCache.get(city);
  if(last && last.day===day && Date.now()-Date.parse(last.fetched_at)<3600000) return last;
  const [, ,lat,lon]=cities[city];
  const [a,b]=await Promise.all([
    read('https://api.open-meteo.com/v1/forecast?latitude='+lat+'&longitude='+lon+'&hourly=temperature_2m,wind_speed_10m,wind_speed_80m,shortwave_radiation&wind_speed_unit=ms&timezone=UTC&forecast_days=3').catch(()=>null),
    read('https://api.met.no/weatherapi/locationforecast/2.0/compact?lat='+lat+'&lon='+lon).catch(()=>null)
  ]);
  const u=a?.hourly_units,v=b?.properties?.meta?.units;
  const om=new Map(),met=new Map();
  if(a?.utc_offset_seconds===0 && u?.temperature_2m==='°C' && u.wind_speed_10m==='m/s' && u.wind_speed_80m==='m/s' && u.shortwave_radiation==='W/m²'){
    a.hourly.time.forEach((stamp,i)=>om.set(Date.parse(stamp+'Z'),i));
    if(om.size!==a.hourly.time.length) om.clear();
  }
  if(v?.air_temperature==='celsius' && v.wind_speed==='m/s'){
    const rows=b.properties.timeseries;
    rows.forEach(r=>met.set(Date.parse(r.time),r.data.instant.details));
    if(met.size!==rows.length) met.clear();
  }
  const hours=Sample.rows.map((_,h)=>{
    const timestamp=day+'T'+Climate.pad(h)+':00', k=Date.parse(timestamp+'+08:00');
    const m=met.get(k), at=(field,lag=0)=>a?.hourly?.[field]?.[om.get(k+lag*3600000)];
    const x=valid(at('temperature_2m'),-65,60), y=valid(m?.air_temperature,-65,60);
    const p=valid(at('wind_speed_10m'),0,100), q=valid(m?.wind_speed,0,100);
    const dt=x!=null && y!=null ? Math.abs(x-y):null, dw=p!=null && q!=null ? Math.abs(p-q):null;
    return {timestamp,om_temp_c:x,met_temp_c:y,temp_c:dt!=null?(x+y)/2:(x??y),
      wind80_ms:valid(at('wind_speed_80m'),0,100),ghi_wm2:valid(at('shortwave_radiation',1),0,1500),
      delta_c:dt,delta_ms:dw,flag:dt>=3 || dw>=4};
  });
  if(!hours.some(r=>r.temp_c!=null) || tomorrow()!==day) throw Error('Unavailable');
  const doc={city,day,hours,fetched_at:new Date().toISOString(),risk_ready:hours.every(
    r=>[r.temp_c,r.wind80_ms,r.ghi_wm2].every(Number.isFinite))};
  directCache.set(city,doc); return doc;
}

function chart(){
  const series=snapshot.example ? [['temp_c',t('样例气温','Example'), '#007d72']] :
    [['om_temp_c','Open-Meteo','#007d72'],['met_temp_c','MET Norway','#bb5b18']];
  const rows=snapshot.hours, temps=series.flatMap(([key])=>rows.map(r=>r[key])).filter(Number.isFinite);
  const lo=Math.floor(Math.min(...temps))-1,hi=Math.ceil(Math.max(...temps))+1;
  const el=$('plot'),w=Math.max(240,el.clientWidth),h=innerWidth<=720?192:242;
  const X=i=>42+(w-60)*i/23, Y=x=>h-32-(h-58)*(x-lo)/(hi-lo);
  const parts=['<svg role="img" aria-label="'+t('逐小时气温','Hourly temperature')+'" viewBox="0 0 '+w+' '+h+'" font-size="12" fill="#546d7b">'];
  for(let i=0;i<=4;i++){
    const x=lo+i*(hi-lo)/4;
    parts.push('<path stroke="#dae6e8" d="M42 '+Y(x)+' H'+(w-14)+'"/><text x="0" y="'+(Y(x)+4)+'">'+num(x,1)+'°</text>');
  }
  for(const i of (w>460?[0,3,6,9,12,15,18,21,23]:[0,6,12,18,23]))
    parts.push('<text x="'+X(i)+'" y="'+(h-5)+'" text-anchor="middle">'+Climate.pad(i)+'h</text>');
  $('legend').replaceChildren();
  for(const [key,label,color] of series){
    const tag=document.createElement('span');
    tag.textContent=label+' · '+rows.filter(r=>Number.isFinite(r[key])).length+'/24';
    tag.style.setProperty('--line',color); $('legend').append(tag);
    let d='', move=true;
    rows.forEach((r,i)=>{
      if(!Number.isFinite(r[key])){move=true;return;}
      d+=(move?'M':'L')+X(i)+' '+Y(r[key])+' ';move=false;
      parts.push('<circle r="3" cx="'+X(i)+'" cy="'+Y(r[key])+'" fill="'+color+'"><title>'+label+' '+i+':00 · '+num(r[key],1)+' °C</title></circle>');
    });
    parts.push('<path d="'+d+'" stroke="'+color+'" stroke-width="2.5" fill="none"/>');
  }
  el.innerHTML=parts.join('')+'</svg>';
}
function show(doc){
  snapshot=doc; simulation=null;
  refresh.hidden=!doc.publication;
  const rows=doc.hours, diff=key=>rows.map(r=>r[key]).filter(Number.isFinite);
  const mae=key=>{ const x=diff(key);return x.length?num(Climate.sum(x)/x.length):'—'; };
  const temps=diff('temp_c'), paired=diff('delta_c').length;
  set('weatherTitle',(doc.example?t('合成样例','Synthetic example'):t(...cities[doc.city]))+' · '+doc.day);
  set('src',doc.example?t('模拟气象','Synthetic weather'):sourceName(doc.server,doc.publication));
  cards('daily',[[t('气温范围 °C','Range °C'),num(Math.min(...temps),1)+' – '+num(Math.max(...temps),1)],
    [t('气温平均差 °C','Temp MAE °C'),mae('delta_c')],[t('10 米风速平均差 m/s','Wind MAE m/s · 10 m'),mae('delta_ms')],
    [t('差异预警小时','Flagged hours'),paired||diff('delta_ms').length?rows.filter(r=>r.flag).length:'—']]);
  set('meta',doc.example ? t('示例不调用外部天气接口。点击上方按钮获取所选城市的次日预报。','Synthetic weather. Load a forecast to compare two providers.') :
    t('获取时间 ','Fetched ')+new Date(doc.fetched_at).toLocaleString(en?'en-GB':'zh-CN',{timeZone:'Asia/Shanghai',hour12:false})+
    ' · '+t('气温配对 ','Temp pairs ')+paired+'/24 · '+t('风速配对 ','Wind pairs ')+diff('delta_ms').length+'/24 · '+t('预警阈值 3°C 或 4 m/s。','Flags at 3°C or 4 m/s.'));
  chart(); risk();
}
async function risk(){
  const seq=++riskTick, doc=snapshot, key=$('case').value,plan=$('plan').value,mw=+$('mw').value;
  set('risk','…');set('rule','');set('riskNote','');
  if(!doc.risk_ready || (!doc.example && doc.day!==tomorrow())){
    set('risk','—');set('riskNote',t('需要当期完整的气温、80 米风速和太阳辐射。请重新获取预报。','Current 24-hour temperature, 80 m wind and solar data required. Reload the forecast.'));return;
  }
  let cost,carbon,decision,online=false,publication=null;
  if(api && (doc.example || doc.server)){
    const params=new URLSearchParams({case:key,plan,mw,mode:doc.example?'sample':'forecast'});
    if(!doc.example) params.set('city',doc.city);
    const r=await read(api+'/api/v1/risk?'+params).catch(()=>null);
    if(seq!==riskTick) return;
    if(r && (doc.example || r.origin.fetched_at===doc.fetched_at)){
      cost=r.cost_cny;carbon=r.carbon_tco2e;decision=r.decision_all_cases;online=true;
    }
  }
  if(!online && feeds && !api){
    const packet=doc.example ? await feeds.get('sample') : doc.publication;
    if(seq!==riskTick) return;
    const choice=(doc.example ? packet?.mode==='sample' : feeds.current(packet,doc.city))
      && feeds.selectRisk(packet,plan,key,mw);
    if(choice){
      ({cost,carbon,decision}=choice);
      publication=packet;
    }
  }
  if(!online && !publication){
    const rows=doc.hours.map((r,i)=>({...Sample.rows[i],timestamp:r.timestamp,temp_c:r.temp_c,wind_ms:r.wind80_ms,ghi_wm2:r.ghi_wm2}));
    simulation ||= Climate.simulate(rows);
    const picked=simulation[plan].cases[key];
    cost=picked.grid[mw];carbon=picked.carbon;decision=Climate.screen(simulation,300000,230,95);
  }
  cards('risk',[[t('平均成本 ¥','Mean ¥'),num(cost.mean,0)],['VaR 95% ¥',num(cost.var95,0)],['ES 95% ¥',num(cost.es95,0)],['P95 tCO₂e',num(carbon.p95)]]);
  set('rule',t('当前情景与容量','Selected case & cap')+' · '+(cost.es95<=300000 && carbon.p95<=230?t('均在限额内','Within both limits'):t('超出限额','Limit exceeded'))+
    '   /   '+t('五情景全容量筛选','All cases & caps')+' · '+(decision.status==='REVIEW'?t('有方案待复核','Candidate for review'):t('需升级审查','Escalate')));
  set('riskNote',sourceName(online,publication)+' · '+t('每情景 1,000 条路径。成本 ES 限额 30 万元，排放 P95 限额 230 吨。负荷、合同、电价和碳因子均为假设。','1,000 paths per case. Limits of ¥300,000 ES and 230 tCO₂e P95. Illustrative load, contract, prices and grid factors.'));
}
async function etf(){
  const seq=++etfTick, fee=$('fee').valueAsNumber, panel=$('panel').value;
  if(!$('fee').checkValidity() || !Number.isFinite(fee)){set('etf','0 – 100 bp');set('etfNote','');return;}
  set('etf','…'); set('etfNote','');
  const r=api ? await read(api+'/api/v1/backtest?panel='+panel+'&fee_bp='+fee).catch(()=>null) :
    await feeds?.backtest(panel,fee);
  if(seq!==etfTick) return;
  let s=r?.summary;
  if(!s){
    const h=Climate.history(panel==='original'?0:1,fee,0,'base');
    s={net:h.bt.total,buy_hold:h.bt.bench,max_drawdown:h.bt.draw,test:h.ledger.length};
  }
  const pct=v=>num(v*100)+'%';
  cards('etf',[[t('扣费后收益','Net return'),pct(s.net)],[t('买入并持有','Buy & hold'),pct(s.buy_hold)],
    [t('最大回撤','Drawdown'),pct(s.max_drawdown)],[t('测试交易日','Test sessions'),s.test]]);
  set('etfNote',sourceName(!!r && !r.publication,r?.publication)+' · '+t('只使用存档的深圳样本。城市和次日预报不会改变历史收益。','Frozen Shenzhen panel. City and forecast choices do not affect these historical returns.'));
}
function example(){
  message('');
  show({example:true,risk_ready:true,day:Sample.rows[0].timestamp.slice(0,10),
    hours:Sample.rows.map(r=>({...r,wind80_ms:r.wind_ms}))});
}
async function loadForecast(force){
  refresh.disabled=true;
  const city=$('city').value;
  for(const id of ['load','city','reset']) $(id).disabled=true;
  message(t('正在读取次日预报…','Retrieving forecasts…'));
  try{
    let doc=api && await read(api+'/api/v1/weather?city='+city,15000).catch(()=>null);
    if(doc && doc.day===tomorrow()) doc.server=true;
    else if(force){
      directCache.delete(city);
      doc=await direct(city);
    }else doc=await feeds?.forecast(city) || await direct(city);
    message(doc.stale?t('上游中断，使用六小时内的同日缓存。','Provider outage. Cached forecast under six hours old.'):
      doc.hours.some(r=>r.delta_c==null || r.delta_ms==null)?t('部分小时缺少双源对照，请核对覆盖率。','Incomplete provider coverage. Check paired hours.'):'');
    show(doc);
  }catch{
    message(t('未取得有效预报。下方保留上一次显示的内容，请核对城市和日期。','Forecast unavailable. Previous view retained. Check city and date.'));
  }finally{
    refresh.disabled=false;
    for(const id of ['load','city','reset']) $(id).disabled=false;
  }
}
$('load').onclick=()=>loadForecast(false);
refresh.onclick=()=>loadForecast(true);
$('reset').onclick=example;
for(const id of ['case','plan','mw']) $(id).onchange=risk;
$('panel').onchange=$('fee').onchange=etf;
window.addEventListener('resize',chart);
example(); etf();
})();
