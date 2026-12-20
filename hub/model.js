/* Browser reference implementation of the sibling risk engine. No network or user storage. */
'use strict';
const Climate = (() => {
  const scenarios = Object.keys(Sample.cases);
  const limits = {
    temp_c: [-65,60], wind_ms: [0,100], ghi_wm2: [0,1500],
    base_mw:[0,10000], firm_mw:[0,10000], price_cny_mwh:[0,2000],
    grid_tco2e_mwh:[0,5], shift_mw:[-10000,10000], consented_mw:[0,10000], protected_mw:[0,10000]
  };
  const fields = ['timestamp', ...Object.keys(limits)];
  const round = (x, n=2) => Number(x.toFixed(n));
  const sum = xs => xs.reduce((a,b) => a + b, 0);
  const pad = h => String(h).padStart(2,'0');
  function dateAt(day, offset) {
    const start = Date.parse(day+'T00:00:00Z');
    if (!Number.isFinite(start)) throw Error('date');
    return new Date(start+offset*864e5).toISOString().slice(0,10);
  }
  function validate(rows) {
    if (!Array.isArray(rows) || rows.length !== 24) throw Error('length');
    const day = rows[0].timestamp.slice(0,10);
    if (!/^\d{4}-\d\d-\d\d$/.test(day) || dateAt(day,0)!==day) throw Error('date');
    rows.forEach((r,i) => {
      if (r.timestamp!==day+'T'+pad(i)+':00') throw Error('date');
      for (const [key, [lo,hi]] of Object.entries(limits)) {
        if (!Number.isFinite(r[key]) || r[key]<lo || r[key]>hi) throw Error('value '+key+' '+pad(i));
      }
      if (Math.abs(r.shift_mw)>r.consented_mw) throw Error('consent');
      if (r.base_mw+Math.min(0,r.shift_mw)<r.protected_mw) throw Error('protected');
    });
    if (Math.abs(sum(rows.map(r=>r.shift_mw)))>1e-8) throw Error('balance');
    return rows;
  }
  // Plain, unquoted numeric CSV so a spreadsheet cannot inject formulas or URLs.
  function readCSV(text) {
    const [names,...lines] = text.replace(/^\uFEFF/,'').trim().split(/\r?\n/);
    if (names!==fields.join(',')) throw Error('header');
    const rows = lines.map(line => {
      const cols=line.split(',').map(s=>s.trim());
      if(cols.length!==fields.length) throw Error('header');
      return Object.fromEntries(fields.map((k,i)=>[k,!i ? cols[i] :
        /^[-+]?(?:\d+\.?\d*|\.\d+)(?:[eE][+-]?\d+)?$/.test(cols[i]) ? Number(cols[i]) : NaN]));
    });
    return validate(rows);
  }
  function csv(rows, columns=Object.keys(rows[0])) {
    return [columns.join(','),...rows.map(r=>columns.map(k=>r[k]??'').join(','))].join('\r\n');
  }
  function forecast(data,day) {
    const u=data.hourly_units, a=data.hourly;
    if (data.utc_offset_seconds!==28800 || !a || u?.temperature_2m!=='°C' ||
      u.wind_speed_80m!=='m/s' || u.shortwave_radiation!=='W/m²') throw Error('units');
    const idx=new Map(a.time.map((s,i)=>[s,i]));
    if (idx.size!==a.time.length) throw Error('date');
    return validate(Sample.rows.map((r,h)=>{
      const stamp=day+'T'+pad(h)+':00';
      const i=idx.get(stamp), j=idx.get(h===23 ? dateAt(day,1)+'T00:00':day+'T'+pad(h+1)+':00');
      if(i===undefined || j!==i+1) throw Error('date');
      return {...r,timestamp:stamp,temp_c:a.temperature_2m[i],wind_ms:a.wind_speed_80m[i],
        ghi_wm2:a.shortwave_radiation[j]};  // preceding-hour mean belongs to [i,j)
    }));
  }
  function weather(rows, key) {
    const [dt, w, g]=Sample.cases[key];
    return rows.map(r=>({...r,temp_c:round(r.temp_c+dt,6),
      wind_ms:round(r.wind_ms*w,6),ghi_wm2:round(r.ghi_wm2*g,6)}));
  }

  // Standard MT19937 simulation with a single unsigned seed. Match Python's
  // init_by_array and paired Gaussian order for direct numerical comparisons.
  function disturbances(paths,seed) {
    const mt=new Uint32Array(624);
    mt[0]=19650218;
    const mix=(n,a)=>Math.imul(n^(n>>>30),a);
    for(let i=1;i<624;i++) mt[i]=mix(mt[i-1],1812433253)+i;
    let k=1;
    for(const phase of [0,1]){
      for(let i=0;i<624-phase;i++){
        const a=phase?1566083941:1664525;
        mt[k]=(mt[k]^mix(mt[k-1],a))+(phase?-k:seed);
        if(++k===624){mt[0]=mt[623];k=1}
      }
    }
    mt[0]=0x80000000;
    let cursor=624;
    function next() {
      if(cursor===624) {
        for(let i=0;i<624;i++){
          const y=(mt[i]&0x80000000)|(mt[(i+1)%624]&0x7fffffff);
          mt[i]=mt[(i+397)%624]^(y>>>1)^((y&1)?0x9908b0df:0);
        }
        cursor=0;
      }
      let y=mt[cursor++];
      y^=y>>>11;
      y^=(y<<7)&0x9d2c5680;
      y^=(y<<15)&0xefc60000;
      return (y^(y>>>18))>>>0;
    }
    const uniform=()=>((next()>>>5)*67108864+(next()>>>6))/9007199254740992;
    const shocks=new Float64Array(paths*24*4), rho=0.82, scale=Math.sqrt(1-rho*rho);
    for(let i=0;i<shocks.length;i+=2) {
      const angle=uniform()*2*Math.PI, length=Math.sqrt(-2*Math.log(1-uniform()));
      const init=i%96<4;
      shocks[i]=(init?0:rho*shocks[i-4])+(init?1:scale)*(Math.cos(angle)*length);
      shocks[i+1]=(init?0:rho*shocks[i-3])+(init?1:scale)*(Math.sin(angle)*length);
    }
    return shocks;
  }
  const cfg=Sample.config;
  const wind=w=>w<3 || w>=25 ? 0 : cfg.wind*Math.min(1,(w**3-27)/1701);
  const pv=(t,g)=>cfg.solar*Math.min(1,Math.max(0,g/1000*(1-0.004*Math.max(0,t-25))));
  const demand=(r,t)=>r.base_mw+cfg.cooling*Math.max(t-26,0);
  function priceCase(rows,key,shift,shocks,paths,payout) {
    const [dt,wf,gf]=Sample.cases[key];
    const reference=rows.map(r=>Math.max(0,demand(r,r.temp_c)-r.firm_mw-wind(r.wind_ms)-pv(r.temp_c,r.ghi_wm2)));
    const hours=rows.map(r=>({timestamp:r.timestamp,load:0,wind:0,solar:0,spot:0,gap:0,
      factor:r.grid_tco2e_mwh,shift_mw:shift?r.shift_mw:0}));
    const gaps=hours.map(()=>new Float64Array(paths));
    const emissions=new Float64Array(paths), daily=new Float64Array(25);
    const costs=Array.from({length:25},()=>new Float64Array(paths));
    let i=0;
    for(let path=0;path<paths;path++) {
      for(let m=0;m<=24;m++) daily[m]=24*m*cfg.premium;
      let gross=shift?payout:0, co2=0;
      for(let h=0;h<24;h++) {
        const r=rows[h], a=hours[h];
        const temp=r.temp_c+dt+1.25*shocks[i++];
        const supplyWind=wind(Math.max(0,r.wind_ms*wf+1.1*shocks[i++]));
        const solar=pv(temp,r.ghi_wm2*gf*Math.max(0,1+0.22*shocks[i++]));
        const load=demand(r,temp);
        const proxyGap=Math.max(0,load-r.firm_mw-supplyWind-solar);
        const price=Math.max(0,Math.min(2000,r.price_cny_mwh+cfg.slope*(proxyGap-reference[h])+58*shocks[i++]));
        const gap=Math.max(0,load+a.shift_mw-r.firm_mw-supplyWind-solar);
        a.load+=load+a.shift_mw; a.wind+=supplyWind; a.solar+=solar;
        a.spot+=price; a.gap+=gap; gaps[h][path]=gap;
        gross+=gap*price;
        co2+=gap*a.factor;
        if (price>cfg.strike && gap>0) {
          for(let m=1;m<=24;m++) daily[m]-=Math.min(m,gap)*(price-cfg.strike);
        }
      }
      for(let m=0;m<=24;m++) costs[m][path]=Math.round((gross+daily[m])*100);
      emissions[path]=co2;
    }
    hours.forEach((a,h)=>{
      const g=gaps[h].sort();
      a.tco2e=round(a.gap*a.factor/paths,4);
      for(const f of ['load','wind','solar','spot','gap'])a[f]=round(a[f]/paths,3);
      a.p10=round(g[paths/10-1],3);
      a.p90=round(g[paths*9/10-1],3);
    });
    emissions.sort();
    const carbon={mean:round(sum(emissions)/paths,4),p95:round(emissions[paths*19/20-1],4)};
    const grid=costs.map((values,mw)=>{
      values.sort();
      const n=paths/20;
      return {mw,mean:round(sum(values)/paths/100),var95:values[paths-n-1]/100,
        es95:round(sum(values.subarray(paths-n))/n/100)};
    });
    return {hours,carbon,grid,costs};
  }
  function simulate(rows,paths=1000,seed=Sample.config.seed){
    validate(rows);
    if(![1000,10000].includes(paths))throw Error('paths');
    if(!Number.isInteger(seed)||seed<0||seed>0xffffffff)throw Error('seed');
    const shocks=disturbances(paths,seed);
    const moved=sum(rows.map(r=>Math.max(r.shift_mw,0)));
    const payout=round(moved*Sample.carbon.incentive);
    const output={paths,seed,moved,payout};
    for(const plan of ['original','shifted']) {
      const cases={};
      for(const key of scenarios)cases[key]=priceCase(rows,key,plan==='shifted',shocks,paths,payout);
      const frontier=cases.base.grid.map(({mw,mean})=>{
        const worst=scenarios.reduce((a,b)=>cases[a].grid[mw].es95>=cases[b].grid[mw].es95?a:b);
        return {mw,base:mean,worst,es:cases[worst].grid[mw].es95};
      });
      const binding=scenarios.reduce((a,b)=>cases[a].carbon.p95>=cases[b].carbon.p95?a:b);
      output[plan]={cases,frontier,binding,p95:cases[binding].carbon.p95};
    }
    return output;
  }
  function screen(run,limit,budget,shadow) {
    if (![limit,budget,shadow].every(x=>Number.isFinite(x)&&x>=0) || limit===0) throw Error('limits');
    const plans=['original','shifted'].map(plan=>{
      const a=run[plan], row=a.frontier.filter(r=>r.es<=limit).sort((x,y)=>x.base-y.base||x.mw-y.mw)[0];
      return {plan,choice:row||null,carbon:a.p95,eligible:!!row && a.p95<=budget,
        total:row?round(row.base+a.cases.base.carbon.mean*shadow):null};
    });
    const best=plans.filter(p=>p.eligible).sort((a,b)=>a.total-b.total||a.choice.mw-b.choice.mw)[0]||null;
    return {plans,best,status:best?'REVIEW':'ESCALATE'};
  }
  function over(values,limit){
    let lo=0,hi=values.length;
    while(lo<hi) {
      const mid=(lo+hi)>>>1;
      if(values[mid]<=Math.round(limit*100))lo=mid+1;
      else hi=mid;
    }
    return values.length-lo;
  }

// The constant direction, mean and weather forecast use the same train/test split.
  // Both price models below start two rows later to accommodate the T-2 return.
  function benchmarks(rows, factors, lab) {
    const n=lab.n, train=rows.slice(0,n), test=rows.slice(n+1);
    const direction=Math.sign(sum(train.map(r=>Math.sign(r.y))));
    const average=sum(train.map(r=>r.y))/n;
    const paired=rows.slice(2).map((r,i)=>({...r,x:{...r.x,lag:rows[i].y}}));
    const laggedFit=keys=>Quant.fit(paired.slice(0,n-2),keys);
    const price=laggedFit(['lag']), both=laggedFit(['lag',...factors]);
    const stats=predicted=>({
      hits:predicted.filter((value,i)=>Math.sign(value)===Math.sign(test[i].y)).length,
      rmse:100*Math.sqrt(sum(predicted.map((v,i)=>(test[i].y-v)**2))/test.length)
    });
    const pairedTest=paired.slice(n-1);
    return {
      train:n, count:test.length, direction,
      majority:test.filter(r=>Math.sign(r.y)===direction).length,
      mean:stats(test.map(()=>average)),
      weather:stats(test.map(lab.model.predict)),
      lag:stats(pairedTest.map(price.predict)),
      lagWeather:stats(pairedTest.map(both.predict))
    };
  }

  // Store only the capacity frontier for each rerun, not a second copy of all paths.
  function stabilityRow(run) {
    const row={seed:run.seed,paths:run.paths};
    for (const plan of ['original','shifted']) {
      row[plan]={es:run[plan].frontier.map(r=>r.es),p95:run[plan].p95};
    }
    return row;
  }

  function stabilityAt(sequence,plan,mw,limit,budget) {
    return sequence.map(run=>{
      const es=run[plan].es[mw],p95=run[plan].p95;
      return {seed:run.seed,paths:run.paths,plan,mw,es,p95,
        headroom:round(limit-es),passes:es<=limit && p95<=budget};
    });
  }

  // Historical sign filters are descriptive. Never append synthetic or forecast observations.
  function history(index, fee, cut, key, factor='all') {
    const rows=windowsETF[index];
    const opts={fee,cut,train:60,rf:2,factors:factor==='all'?['temp','wind','sun']:[factor]};
    const bt=Quant.backtest(rows,opts), lab=Quant.lab(rows,opts);
    const test=rows.slice(lab.n+1);
    const same=test.filter(({x})=>({base:true,heat:x.temp>0,calm:x.wind<0,cloud:x.sun<0,
      joint:x.temp>0&&x.wind<0&&x.sun<0})[key]);
    let gross=1,matched=1;
    const ledger=bt.logs.map((l,i)=>{
      gross*=1+test[i].y*l.pos; matched*=1+test[i].y*bt.ratio;
      return {...l,actual:test[i].y,matched};
    });
    return {test:lab.test,bt,ledger,comparison:benchmarks(rows,opts.factors,lab),gross:gross-1,matched:matched-1,delta:(gross-matched)*100,
      count:same.length,mean:same.length>=5 ? sum(same.map(r=>r.y))/same.length : null};
  }
  return {stabilityRow,stabilityAt,readCSV,csv,validate,forecast,weather,simulate,history,screen,scenarios,fields,over,dateAt,sum,round,pad};
})();
