'use strict';
const test=require('node:test');
const assert=require('node:assert/strict');
const vm=require('node:vm'),fs=require('node:fs'),path=require('node:path');
const web=path.resolve(__dirname,'../demo');
const ctx={Feeds:{issuers:[{id:'sh600795'},{id:'sh600779'}]}};
vm.runInNewContext(['engine','normalize','quant'].map(f=>fs.readFileSync(path.join(web,f+'.js'),'utf8')).join('\n')+
  '\nObject.assign(globalThis,{Engine,Quant,Normalize});',ctx);
const {Engine:E,Quant:Q,Normalize:N}=ctx;
const eq=(a,b,tol=1e-8)=>assert(Math.abs(a-b)<tol,a+' vs '+b);
const opt={smooth:1,base:18,train:60,factors:['temp','wind'],wa:1,wb:-.7,a:'temp',b:'wind',period:90,cut:0,fee:8,rf:2};
const weather=Array.from({length:80},(_,i)=>({temp:Math.sin(i*2)*10,low:-8,high:12,rain:i%4,wind:i%7,sun:i%5,date:N.day('2025-09-01',i)}));
let price=50;
const prices=weather.map((w,i)=>{
  const lag=weather[i-2]||w;
  price*=1+.001+.002*lag.temp-.0005*lag.wind;
  return {date:w.date,stock:price};
});
const rows=Q.sample(prices,weather,opt);
test('气象滞后两期、组合与平滑窗口不读取未来日',()=>{
  assert.equal(rows[0].date,weather[2].date);
  assert.equal(rows[0].asof,weather[0].date);
  const sm=Q.sample(prices,weather,{...opt,smooth:3});
  eq(sm[0].x.custom,E.avg(weather.slice(0,3).map(w=>w.temp-.7*w.wind)));
  assert(sm.every(r=>r.asof<r.entry&&r.entry<r.date));
});
test('OLS 恢复已知系数，验证集与一期时间隔离',()=>{
  const r=Q.lab(rows,opt);
  eq(r.model.intercept,.001);eq(r.model.coeff[0],.002);eq(r.model.coeff[1],-.0005);
  eq(r.test.r2,1);eq(r.test.rmse,0);
  assert.equal(r.data[0].date,rows[r.n+1].date);
  assert.equal(Q.fit(rows,['temp','wind','custom']),null);
});
test('更改验证期以后的数据不影响过去预测和仓位',()=>{
  const r=Q.backtest(rows,opt),cut=rows.length-3;
  const update=Q.backtest(rows.map((v,i)=>i>=cut?{...v,y:-.6}:v),opt);
  assert.deepEqual(r.logs.slice(0,-3),update.logs.slice(0,-3));
  assert(r.logs.every(o=>o.trainEnd<o.entry&&o.entry<o.date));
});
test('现金策略与双边成本、夏普、峰值回撤',()=>{
  const hold=Q.backtest(rows,{...opt,cut:-9999});
  eq(hold.total,(1+hold.bench)*(1-opt.fee/10000)**2-1);
  assert.equal(hold.switches,2);
  const flat=Q.backtest(rows,{...opt,cut:9999});
  assert.equal(flat.total,0);assert.equal(flat.draw,0);assert.equal(flat.sharpe,null);
  eq(hold.draw,Math.min(...hold.nav.map((r,i)=>r.value/Math.max(...hold.nav.slice(0,i+1).map(v=>v.value))-1)));
});
test('热力图零方差或不足十五期留空',()=>{
  assert.equal(Q.heat(rows)[6],null);
  assert(Q.heat(rows.slice(-14)).every(r=>r===null));
  assert(Q.heat(rows)[0]>.9);
});
test('共同起止日过滤停牌间隔',()=>{
  const s=Q.syncReturns([prices,prices.filter((_,i)=>i!==40)],100);
  assert.equal(s.length,prices.length-3);
  assert(s.every(p=>p.date!==prices[40].date&&p.entry!==prices[40].date));
});
test('对称协方差、长仓约束及方差贡献',()=>{
  const r=rows.map((o,i)=>({ret:[o.y,Math.sin(i)*.02+.001,i%3*.01-.011]}));
  const m=Q.portfolio(r);
  eq(m.cov[0][1],m.cov[1][0]);eq(m.cov[0][0],E.sd(r.map(v=>v.ret[0]))**2*252);
  assert(m.frontier.length>10);
  m.frontier.forEach((p,i)=>{
    eq(E.sum(p.w),1);assert(p.w.every(v=>v>=0));
    eq(E.sum(p.contribution),1);
    if(i){assert(p.vol>=m.frontier[i-1].vol-1e-6);assert(p.ret>=m.frontier[i-1].ret-1e-8);}
  });
  for(let a=0;a<21;a++)for(let b=0;b<=20-a;b++)
    assert(m.evaluate([a/20,b/20,(20-a-b)/20]).vol>=m.min.vol-1e-8);
});
test('两资产解析最优权重及退化序列',()=>{
  const samples=[[.01,.02],[.01,-.02],[-.01,.02],[-.01,-.02]].map(ret=>({ret}));
  const m=Q.portfolio(samples);
  eq(m.min.w[0],.8);eq(m.min.w[1],.2);
  const d=Q.portfolio(samples.map(()=>({ret:[0,0]})));
  eq(d.min.vol,0);
});
test('定价路径与实际贴现赔付逐条一致',()=>{
  const p={...E.defaults,strike:120,shift:2.5},s=E.option(weather,p);
  let total=0;
  for(let i=0;i<s.paths;i++){
    const degree=E.sum(s.samples.map(day=>Math.max(0,p.ref-day[i])));
    total+=Math.max(0,degree-p.strike)*p.tick*Math.exp(-p.rate*7/36500);
  }
  eq(s.price,total/10000);assert.equal(s.paths,10000);
});
test('股票源按代码隔离，优先前复权日线',()=>{
  const series=prices.map(p=>[p.date,'',p.stock]);
  const s=JSON.stringify({data:{sh600795:{qfqday:series}}});
  assert.equal(N.read('sh600795',s).basis,'前复权');
  assert.throws(()=>N.read('sh600779',s));
});
