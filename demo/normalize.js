/* 公开数据适配。交易日、价格和时间通过校验后才可进入界面。 */
'use strict';
const Normalize=(()=>{
  const local=(stamp=Date.now())=>new Date(stamp+8*3600000).toISOString().slice(0,19);
  const today=()=>local().slice(0,10);
  const day=(s,n)=>new Date(Date.parse(s)+n*86400000).toISOString().slice(0,10);
  function validDate(s){
    return typeof s==='string' && /^20\d\d-\d\d-\d\d$/.test(s) && isFinite(Date.parse(s)) && day(s,0)===s;
  }
  function check(ok){
    if(!ok) throw new Error('来源数据缺失或未通过校验');
  }
  function num(x,min,max){
    check(typeof x==='number'||(typeof x==='string' && /^-?\d+(?:\.\d+)?$/.test(x.trim())));
    const n=Number(x);
    check(Number.isFinite(n)&&n>=min&&n<=max);
    return n+0;
  }
  function marketDate(s){
    check(validDate(s)&&s<=today());
    return s;
  }
  function trade(date,price,volume=null){
    return {date:marketDate(date),carbon:num(price,0.01,10000),volume:volume===null?null:num(volume,0,1e12)};
  }
  function etf(date,price){
    return {date:marketDate(date),stock:num(price,0.001,10000)};
  }
  function rows(items){
    const unique=new Map(items.map(i=>[i.date,i]));
    const sorted=[...unique.values()].sort((a,b)=>a.date.localeCompare(b.date));
    check(sorted.length>=10);
    return sorted.slice(-130);
  }
  function table(raw,carbon){
    const records=[];
    const text=s=>s.replace(/<[^>]*>/g,' ').replace(/&nbsp;|&#160;/g,' ').trim();
    for (const row of raw.matchAll(/<tr\b[^>]*>([\s\S]*?)<\/tr>/gi)){
      const cells=[...row[1].matchAll(/<td\b[^>]*>([\s\S]*?)<\/td>/gi)].map(m=>text(m[1]));
      if(!validDate(cells[0])) continue;
      if(carbon && (cells.length!==3||!/^[\d,]+$/.test(cells[2].replaceAll(' ','')))) continue;
      const price=cells[1]?.match(/^\d{1,4}\.\d{1,4}/)?.[0];
      if(!price) continue;
      try{
        const entry=carbon?trade(cells[0],price,cells[2].replace(/[,\s]/g,'')):etf(cells[0],price);
        records.push(entry);
      }catch{}
    }
    return rows(records);
  }
  function weather(d){
    const w=d.daily, c=d.current, t=today(), prior=[], days=[];
    check(w && Array.isArray(w.time) && c && typeof c.time==='string');
    check(/^\d{4}-\d\d-\d\dT\d\d:\d\d$/.test(c.time));
    check(d.utc_offset_seconds===28800 && d.current_units?.wind_speed_10m==='m/s' && d.daily_units?.wind_speed_10m_max==='m/s');
    check(Math.abs(Date.parse(c.time+':00+08:00')-Date.now())<3*3600000);
    w.time.forEach((date,i)=>{
      if(!validDate(date)) return;
      try{
        const entry={
          date, low:num(w.temperature_2m_min[i],-95,70),high:num(w.temperature_2m_max[i],-95,70),
          temp:num(w.temperature_2m_mean[i],-95,70),rain:num(w.precipitation_sum[i],0,3000),
          wind:num(w.wind_speed_10m_max[i],0,180),sun:num(w.shortwave_radiation_sum[i],0,65)
        };
        check(entry.low<=entry.temp&&entry.temp<=entry.high);
        (date<=t?prior:days).push(entry);
      }catch{}
    });
    check(prior.length>=31&&prior.slice(-31).every((v,i)=>v.date===day(t,i-30)));
    check(days.length===7&&days.every((d,i)=>d.date===day(t,i+1))&&prior.at(-1)?.date===t);
    const now={time:c.time,temp:num(c.temperature_2m,-95,70),wind:num(c.wind_speed_10m,0,180),
      rh:num(c.relative_humidity_2m,0,100),rain:num(c.precipitation,0,3000),code:num(c.weather_code,0,99)};
    return {prior,days,now};
  }
  function intraday(d){
    const q=d.data?.quote||d.data||d.quote||d;
    const stamp=q.trade_time??q.quote_time??q.time??q.update_time;
    const date=q.trade_date??q.date;
    const value=q.current_price??q.last_price??q.latest_price??q.price;
    const hhmm=String(stamp).match(/(?:^|[ T])([01]\d|2[0-3]):([0-5]\d)(?::[0-5]\d)?$/);
    check(hhmm&&date===today()&&q.is_latest_close!==true&&d.ok!==false);
    const clock=hhmm[1]+':'+hhmm[2];
    check(clock>='09:00' && clock<='15:30' && clock<=local().slice(11,16));
    return {...trade(date,value),time:clock};
  }
  function read(kind,raw){
    if(kind==='carbon'||kind==='fundTable') return table(raw,kind==='carbon');
    if(kind==='fundQuote'){
      const a=raw.match(/v_sh516160="([^"]+)"/)?.[1].split('~');
      check(a?.[2]==='516160' && /^\d{14}$/.test(a[30]));
      const stamp=a[30], date=stamp.slice(0,4)+'-'+stamp.slice(4,6)+'-'+stamp.slice(6,8);
      const time=stamp.slice(8,10)+':'+stamp.slice(10,12);
      check(/^(?:[01]\d|2[0-3]):[0-5]\d$/.test(time)&&date+'T'+time<=local());
      return {...etf(date,a[3]),previous:num(a[4],0.001,10000),time};
    }
    const d=JSON.parse(raw);
    if(kind==='weather') return weather(d);
    if(Feeds.issuers.some(a=>a.id===kind)){
      const k=d.data?.[kind];
      const prices=k?.qfqday||k?.day;
      check(Array.isArray(prices));
      return {basis:k.qfqday?'前复权':'日收盘',rows:rows(prices.map(r=>etf(r[0],r[2])))};
    }
    if(kind==='fund') {
      const f=d.data?.sh516160;
      check(Array.isArray(f?.day));
      return rows(f.day.map(r=>etf(r[0],r[2])));
    }
    if(kind==='close'){
      check(d.ok===true && d.is_latest_close===true && d.unit==='元/吨');
      const record=trade(d.trade_date,d.close_price);
      try{
        const open=num(d.open_price,.01,10000),high=num(d.high_price,.01,10000),low=num(d.low_price,.01,10000);
        check(high>=Math.max(open,record.carbon)&&low<=Math.min(open,record.carbon));
        const total=num(d.total_volume_wan_ton,0,1e8);
        const turnover=num(d.total_amount_yi_yuan,0,1e8);
        record.summary={open,high,low,total,turnover};
      }catch{}
      return record;
    }
    if(kind==='intraday') return intraday(d);
    throw Error('未知来源');
  }
  return {read,local,today,day,trade,etf,validDate};
})();
