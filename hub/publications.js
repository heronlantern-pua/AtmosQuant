/* Read only compact, same-origin Flask results. Missing files are a normal offline state. */
'use strict';
window.AQFeeds = (() => {
  const names = ['shenzhen','beijing','shanghai','guangzhou','hangzhou','chengdu'];
  const directory = 'published/v1/';
  const pending = new Map();
  const finite = (...items) => items.every(Number.isFinite);
  const tomorrow = now => new Date(now+32*3600000).toISOString().slice(0,10);

  async function get(name) {
    if(location.protocol==='file:' || ![...names,'sample','etf'].includes(name)) return null;
    const hit=pending.get(name);
    if(hit && Date.now()-hit.start<180000) return hit.promise;
    const ctrl=new AbortController(), timer=setTimeout(()=>ctrl.abort(),3500);
    const promise=fetch(directory+name+'.json',{cache:'no-cache',credentials:'omit',signal:ctrl.signal})
      .then(response=>response.ok ? response.json() : null)
      .then(body=>body?.schema===1 && body.engine==='Flask' ? body : null)
      .catch(()=>null).finally(()=>clearTimeout(timer));
    const entry={start:Date.now(),promise};
    pending.set(name,entry);
    const data=await promise;
    if(!data && pending.get(name)===entry) pending.delete(name);
    return data;
  }

  function current(payload,city,now=Date.now()) {
    const w=payload?.weather, day=tomorrow(now);
    const age=now-Date.parse(w?.fetched_at);
    if(payload?.mode!=='forecast' || w?.city!==city || w.day!==day ||
       payload.delivery_day!==day || w.stale || !(age>=-300000 && age<=21600000) ||
       !Array.isArray(w.hours) || w.hours.length!==24 || !Array.isArray(w.sources)) return false;
    return w.hours.every((x,i)=>x?.timestamp===day+'T'+String(i).padStart(2,'0')+':00' &&
      finite(x.temp_c,x.wind80_ms,x.ghi_wm2) && x.temp_c>=-65 && x.temp_c<=60 &&
      x.wind80_ms>=0 && x.wind80_ms<=100 && x.ghi_wm2>=0 && x.ghi_wm2<=1500 &&
      [x.om_temp_c,x.met_temp_c].some(Number.isFinite)) && w.risk_ready===true;
  }

  async function forecast(city) {
    const packet=await get(city);
    return current(packet,city) ? {...packet.weather,publication:packet} : null;
  }

  function selectRisk(packet,plan,key,mw) {
    const r=packet?.risk, arm=r?.plans?.[plan]?.[key];
    const cost=arm?.grid?.[mw], carbon=arm?.carbon;
    if(r?.paths!==1000 || r.seed!==1729 || cost?.mw!==mw ||
       !finite(cost.mean,cost.var95,cost.es95,carbon?.mean,carbon?.p95) ||
       !['REVIEW','ESCALATE'].includes(r.decision?.status)) return null;
    return {cost,carbon,decision:r.decision};
  }

  async function backtest(panel,bp) {
    const packet=await get('etf'), row=packet?.panels?.[panel]?.[bp];
    return row?.fee_bp===bp && finite(row.net,row.max_drawdown,row.buy_hold,row.test) ?
      {summary:row,publication:packet} : null;
  }
  return {names,directory,get,current,forecast,selectRisk,backtest};
})();
