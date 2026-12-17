/* 天象量化 · Research edition V1.0 分析内核。交易收益用小数，气象量保持原单位。
 * 每个可交易信号仅使用入场日前一个交易日及更早的气象资料。
 */
'use strict';
const Quant=(()=>{
  const {sum,avg,sd,correlation,clamp,degree}=Engine;
  const dot=(a,b)=>sum(a.map((v,i)=>v*b[i]));
  const square=x=>x*x;
  const labels={temp:'均温',rain:'降水',wind:'风速',sun:'辐射',hdd:'采暖度日',cdd:'制冷度日',range:'日温差',custom:'组合因子'};
  const keys=Object.keys(labels).slice(0,-1);
  function measure(w,key,base){
    switch(key){
      case 'hdd':return degree(w.temp,base);
      case 'cdd':return degree(w.temp,base,-1);
      case 'range':return w.high-w.low;
      default:return w[key];
    }
  }
  // 在日历上构造回看均值，缺测时不跨日填充。
  function sample(prices,weather,opt,lag=2){
    const byDate=new Map(weather.map(d=>[d.date,d]));
    let rows=[];
    for(let i=Math.max(1,lag);i<prices.length;i++){
      const day=prices[i-lag].date;
      const look=Array.from({length:opt.smooth},(_,k)=>byDate.get(Normalize.day(day,-k)));
      if(look.some(w=>!w)){rows=[];continue;}
      const x=Object.fromEntries(keys.map(k=>[k,avg(look.map(w=>measure(w,k,opt.base)))]));
      x.custom=opt.wa*x[opt.a]+opt.wb*x[opt.b];
      const prev=prices[i-1];
      rows.push({date:prices[i].date,entry:prev.date,asof:day,x,y:prices[i].stock/prev.stock-1});
    }
    return rows.slice(-opt.period);
  }
  // 局部主元消去。每次拟合的中心和尺度仅由当次训练集确定。
  function solve(a){
    const n=a.length;
    for(let k=0;k<n;k++){
      let j=k;
      for(let i=k+1;i<n;i++) if(Math.abs(a[i][k])>Math.abs(a[j][k]))j=i;
      [a[k],a[j]]=[a[j],a[k]];
      const pivot=a[k][k];
      if(Math.abs(pivot)<1e-12)return null;
      a[k]=a[k].map(v=>v/pivot);
      for(let i=0;i<n;i++){
        if(k===i)continue;
        const mul=a[i][k];
        for(let l=k;l<=n;l++)a[i][l]-=mul*a[k][l];
      }
    }
    return a.map(row=>row[n]);
  }
  function fit(rows,factors){
    if(!factors.length||rows.length<factors.length+4)return null;
    const y=rows.map(r=>r.y),my=avg(y),cols=factors.map(k=>rows.map(r=>r.x[k]));
    const means=cols.map(avg),scales=cols.map(sd);
    if(sd(y)<1e-10||scales.some(v=>v<1e-9))return null;
    const z=cols.map((c,i)=>c.map(v=>(v-means[i])/scales[i]));
    const beta=solve(z.map(c=>[...z.map(other=>dot(other,c)),dot(c,y)]));
    if(!beta)return null;
    const coeff=beta.map((v,i)=>v/scales[i]);
    const intercept=my-dot(coeff,means);
    const predict=r=>intercept+dot(coeff,factors.map(k=>r.x[k]));
    return {factors,intercept,coeff,beta,correlations:cols.map(c=>correlation(c,y)),predict};
  }
  function metrics(rows,model){
    const y=rows.map(v=>v.y),mu=avg(y);
    const total=sum(y.map(v=>square(v-mu)));
    const ss=sum(rows.map(r=>square(r.y-model.predict(r))));
    return {r2:total>1e-14?1-ss/total:null,rmse:Math.sqrt(ss/y.length),
      hit:avg(rows.map(r=>Number(Math.sign(model.predict(r))===Math.sign(r.y))))};
  }
  function lab(rows,opt){
    const n=Math.floor(rows.length*opt.train/100);
    const training=rows.slice(0,n),holdout=rows.slice(n+1);
    const model=fit(training,opt.factors);
    if(!model||holdout.length<3)return null;
    return {model,train:metrics(training,model),test:metrics(holdout,model),n,
      data:holdout.map(r=>({date:r.date,real:r.y*100,estimate:model.predict(r)*100}))};
  }
  // T-1 收盘入场，使用截至 T-2 的训练标签。T 收盘计值，期末强制平仓。
  function backtest(rows,opt){
    const start=Math.floor(rows.length*opt.train/100)+1;
    if(start>=rows.length-2)return null;
    const nav=[{date:rows[start].entry,value:1,benchmark:1,dd:0}],logs=[];
    const returns=[];
    let peak=1,best=1,draw=0,held=0,switches=0,valid=0,charges=0;
    const cost=opt.fee/10000;
    for(let t=start;t<rows.length;t++){
      const row=rows[t],model=fit(rows.slice(0,t-1),opt.factors);
      const signal=model?model.predict(row):null;
      if(model)valid++;
      const pos=Number(signal!==null&&signal>opt.cut/10000);
      const change=Math.abs(pos-held),exit=t===rows.length-1?pos:0;
      const prev=nav.at(-1).value;
      const growth=(1-change*cost)*(1+pos*row.y)*(1-exit*cost);
      const value=prev*growth;
      const fee=prev*((1+pos*row.y)-growth);
      charges+=fee;
      switches+=change+exit;
      returns.push(growth-1);
      best*=1+row.y;
      peak=Math.max(peak,value);
      const dd=value/peak-1;
      draw=Math.min(draw,dd);
      nav.push({date:row.date,value,benchmark:best,dd:dd*100});
      logs.push({date:row.date,asof:row.asof,entry:row.entry,trainEnd:rows[t-2].date,signal,pos,change,exit,fee,ret:growth-1,value});
      held=pos;
    }
    const vol=sd(returns);
    const sharpe=vol>1e-10?(avg(returns)-opt.rf/25200)/vol*Math.sqrt(252):null;
    if(!valid)return null;
    return {nav,logs,switches,draw,sharpe,charges,valid,ratio:avg(logs.map(l=>l.pos)),total:nav.at(-1).value-1,bench:best-1};
  }
  function heat(rows){
    const y=rows.map(r=>r.y);
    return keys.map(k=>rows.length<15?null:correlation(rows.map(r=>r.x[k]),y));
  }
  // 组合只使用相同起止日的单期收益，避免错配停牌或缺行情的区间。
  function syncReturns(assets,period){
    const maps=assets.map(series=>new Map(series.slice(1).map((d,i)=>[
      series[i].date+'/'+d.date,d.stock/series[i].stock-1
    ])));
    if(!maps.length)return [];
    return [...maps[0].keys()].filter(k=>maps.every(m=>m.has(k))).slice(-period)
      .map(k=>({date:k.slice(-10),entry:k.slice(0,10),ret:maps.map(m=>m.get(k))}));
  }
  function portfolio(rows){
    const n=rows[0].ret.length;
    const columns=Array.from({length:n},(_,i)=>rows.map(r=>r.ret[i]));
    const mu=columns.map(c=>avg(c)*252);
    const centered=columns.map(c=>c.map(v=>v-avg(c)));
    const cov=centered.map(a=>centered.map(b=>252*dot(a,b)/(a.length-1)));
    const evaluate=w=>{
      const marg=cov.map(c=>dot(w,c));
      const variance=Math.max(0,dot(w,marg));
      return {w,ret:dot(w,mu),vol:Math.sqrt(variance),
        contribution:w.map((v,i)=>variance>1e-15?v*marg[i]/variance:null)};
    };
    // 穷举非零权重集合。每个面求解等式约束的最小方差，保留可行的最优解。
    const faces=[];
    let min=null;
    for(let mask=1;mask<(1<<n);mask++){
      const ids=mu.map((v,i)=>i).filter(i=>mask&(1<<i));
      const solveOnFace=fn=>solve(ids.map(i=>[...ids.map(j=>cov[i][j]+(i===j?1e-10:0)),fn(i)]));
      const u=solveOnFace(()=>1),v=solveOnFace(i=>mu[i]);
      if(!u||!v)continue;
      const a=sum(u),b=sum(v),c=dot(v,ids.map(i=>mu[i])),det=a*c-b*b;
      const feasible=weights=>{
        if(weights.some(w=>!Number.isFinite(w)||w< -1e-7))return null;
        const w=Array(n).fill(0);
        ids.forEach((j,k)=>w[j]=Math.max(0,weights[k]));
        const tot=sum(w);
        return tot>0?evaluate(w.map(v=>v/tot)):null;
      };
      const point=feasible(u.map(val=>val/a));
      if(point&&(!min||point.vol<min.vol))min=point;
      if(det>1e-12)faces.push(target=>feasible(u.map((val,i)=>
        (val*(c-b*target)+v[i]*(a*target-b))/det)));
    }
    const max=Math.max(...mu),frontier=[min];
    if(max-min.ret>1e-10){
      for(let k=1;k<=40;k++){
        const target=min.ret+(max-min.ret)*k/40;
        const choices=faces.map(fn=>fn(target)).filter(p=>p&&Math.abs(p.ret-target)<1e-6);
        if(k===40)mu.forEach((v,i)=>{if(v===max)choices.push(evaluate(mu.map((_,j)=>Number(j===i))));});
        if(choices.length)frontier.push(choices.sort((a,b)=>a.vol-b.vol)[0]);
      }
    }
    return {mu,cov,min,frontier,evaluate};
  }
  return {labels,keys,measure,sample,fit,lab,backtest,heat,syncReturns,portfolio};
})();
