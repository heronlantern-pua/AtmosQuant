const {test}=require('node:test');
const assert=require('node:assert/strict');
const vm=require('node:vm');
const fs=require('node:fs');
const path=require('node:path');

function runtime(fetch){
  const context={window:{},location:{protocol:'https:'},setTimeout,clearTimeout,AbortController,fetch};
  vm.runInNewContext(fs.readFileSync(path.resolve(__dirname,'../hub/publications.js'),'utf8'),context);
  return context.window.AQFeeds;
}

const now=Date.parse('2026-12-30T10:00:00Z');
function packet(){
  return {schema:1,engine:'Flask',mode:'forecast',delivery_day:'2026-12-31',weather:{
    sources:['open_meteo','met_no'],city:'shenzhen',day:'2026-12-31',risk_ready:true,
    fetched_at:'2026-12-30T09:00:00Z',hours:Array.from({length:24},(_,i)=>({
      timestamp:'2026-12-31T'+String(i).padStart(2,'0')+':00',temp_c:21,
      om_temp_c:20,met_temp_c:22,wind80_ms:4,ghi_wm2:0
    }))
  }};
}

test('only current, complete, correctly aligned forecasts can replace the original inputs',()=>{
  const f=runtime(),data=packet();
  assert.ok(f.current(data,'shenzhen',now));
  assert.equal(f.current(data,'beijing',now),false);
  assert.equal(f.current(data,'shenzhen',now+5.5*3600000),false);
  data.weather.fetched_at='2026-12-30T15:30:00Z';
  assert.equal(f.current(data,'shenzhen',now+6*3600000),false);
  for(const edit of [w=>w.hours.pop(),w=>w.hours.reverse(),w=>w.stale=true,
    w=>w.hours[5].ghi_wm2=null,w=>w.hours[6].wind80_ms=NaN,w=>w.hours[1].temp_c=75]){
    const broken=packet();
    edit(broken.weather);
    assert.equal(f.current(broken,'shenzhen',now),false);
  }
});

test('failed downloads release the cache and invalid results cannot become a Flask label',async()=>{
  let calls=0;
  const f=runtime(async url=>{
    assert.equal(url,'published/v1/etf.json');
    if(++calls===1) throw Error('offline');
    return {ok:true,json:async()=>({schema:1,engine:'Flask',panels:{
      dec17:[{fee_bp:0,net:0.03,buy_hold:0.01,max_drawdown:-0.02,test:23}]
    }})};
  });
  assert.equal(await f.backtest('dec17',0),null);
  assert.equal((await f.backtest('dec17',0)).summary.test,23);
  assert.equal(await f.backtest('dec17',1),null);
  assert.equal(await f.get('../private'),null);
  assert.equal(f.selectRisk({},'original','heat',0),null);
  assert.equal(calls,2);
});
