'use strict';
const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');
const read = file => fs.readFileSync(path.resolve(__dirname, '..', file), 'utf8');
const code = ['demo/engine.js','demo/quant.js','demo/panels.js','hub/inputs.js','hub/model.js']
  .map(read).join('\n');
const {Climate:C, Sample:S} = vm.runInThisContext(code + '\n;({Climate,Sample})');
const run = C.simulate(S.rows);
const fresh = () => S.rows.map(r => ({...r}));

test('CSV round-trip preserves the public day and rejects spreadsheet formulae', () => {
  const csv = C.csv(S.rows, C.fields);
  assert.deepEqual(C.readCSV('\uFEFF'+csv), S.rows);
  assert.throws(() => C.readCSV(csv.replace(/T00:00,[^,]+/,'T00:00,=4+5')), /value temp_c/);
  assert.throws(() => C.readCSV(csv.replace('wind_ms','wind_kph')), /header/);
  assert.throws(() => C.readCSV(csv.replace('T01:00','T00:00')), /date/);
  assert.throws(() => C.validate(fresh().slice(1)), /length/);
});

test('customer consent, protected demand and MWh conservation are binding', () => {
  const rows = fresh(), from = rows.find(r=>r.shift_mw<0);
  from.consented_mw=0;
  assert.throws(() => C.validate(rows), /consent/);
  from.consented_mw=Math.abs(from.shift_mw);
  from.protected_mw=from.base_mw;
  assert.throws(() => C.validate(rows), /protected/);
  from.protected_mw=0;
  from.shift_mw=0;
  assert.throws(() => C.validate(rows), /balance/);
});

test('UTC+8 forecast uses preceding-hour radiation through the next midnight', () => {
  const seq = Array.from({length:25},(_,i)=>i), day='2026-12-31';
  const data = {utc_offset_seconds:28800,
    hourly_units:{temperature_2m:'°C',wind_speed_80m:'m/s',shortwave_radiation:'W/m²'},
    hourly:{time:seq.map(i=>i===24?'2027-01-01T00:00':day+'T'+C.pad(i)+':00'),
      temperature_2m:seq,wind_speed_80m:seq,shortwave_radiation:seq}};
  const rows = C.forecast(data, day);
  assert.equal(rows[23].temp_c,23);
  assert.equal(rows[23].ghi_wm2,24);
  assert.equal(rows[5].firm_mw,S.rows[5].firm_mw);
  assert.throws(()=>C.forecast({...data,utc_offset_seconds:0},day),/units/);
  data.hourly.time.pop();
  assert.throws(()=>C.forecast(data,day),/date/);
});

test('joint weather shock has a physical effect and leaves inputs untouched', () => {
  const r=S.rows[14], s=C.weather(S.rows,'joint')[14];
  assert.equal(s.temp_c,37.6);
  assert.equal(s.wind_ms,C.round(r.wind_ms*.55,6));
  assert.equal(s.ghi_wm2,r.ghi_wm2*.35);
  assert.equal(r.temp_c,34.6);
  assert.ok(run.original.cases.joint.hours[14].gap>run.original.cases.base.hours[14].gap);
  assert.equal(run.moved,12);
  assert.equal(run.payout,960);
});

test('tail, exceedance count and two limits reproduce the Risk reference case', () => {
  const c=run.shifted.cases.joint;
  assert.equal(c.hours[18].gap,21.02);
  assert.equal(c.grid[20].var95,291107.81);
  assert.equal(c.grid[20].es95,299476.8);
  assert.equal(C.over(c.costs[20],300000),20);
  assert.equal(C.over([100,200,200,300],2),1);
  const s=C.screen(run,300000,230,95);
  assert.equal(s.plans[0].choice.es,298111.66);
  assert.equal(s.plans[0].carbon,231.9579);
  assert.equal(s.plans[0].eligible,false);
  assert.equal(s.best.plan,'shifted');
  assert.equal(s.best.choice.mw,20);
  assert.equal(s.best.carbon,226.9979);
  assert.equal(s.best.total,103977.35);
});

test('infeasibility escalates without a substitute position', () => {
  for (const [limit,budget] of [[300000,100],[100,300]]) {
    const s=C.screen(run,limit,budget,95);
    assert.equal(s.best,null);
    assert.equal(s.status,'ESCALATE');
  }
  assert.throws(()=>C.screen(run,300000,NaN,95),/limits/);
});

test('larger run moves the shifted candidate by 1 MW', () => {
  const large=C.simulate(S.rows,10000);
  assert.equal(large.shifted.cases.joint.grid[20].es95,301410.34);
  const s=C.screen(large,300000,230,95);
  assert.equal(s.best.choice.mw,21);
  assert.equal(s.best.choice.es,298821.4);
  assert.equal(s.best.carbon,228.3116);
});

test('historical weather slices do not inject ETF dates, signals or returns', () => {
  const all=C.history(1,8,0,'base'), hot=C.history(1,8,0,'joint');
  assert.equal(all.count,23);
  assert.equal(hot.count,0);
  assert.equal(hot.mean,null);
  assert.deepEqual(all.ledger,hot.ledger);
  assert.equal(C.history(1,8,0,'calm').count,8);
  assert.equal(C.history(0,8,0,'base').count,22);
  assert.equal(C.round(all.delta,4),-1.9993);
  assert.ok(C.history(1,0,0,'base').bt.total>all.bt.total);
  for (const row of all.ledger) assert.ok(row.trainEnd<=row.asof && row.asof<row.entry && row.entry<row.date);
});

if (process.env.AQ_COMPARE) test('cross-repository parity with local bridge output', () => {
  const reference = JSON.parse(fs.readFileSync(process.env.AQ_COMPARE,'utf8'));
  assert.equal(reference.source,'synthetic');
  for(const plan of ['original','shifted']) for(const key of C.scenarios) {
    const ref=(plan==='original'?reference:reference.transition.shifted).cases[key];
    const got=run[plan].cases[key];
    assert.deepEqual(got.hours,ref.hours);
    assert.deepEqual(got.carbon,ref.carbon);
    for(const row of got.grid) assert.deepEqual({...row,over:C.over(got.costs[row.mw],300000)},ref.grid[row.mw]);
  }
});
test('training rule, lagged price and paired weather model agree with NumPy', () => {
  const table=read('docs/benchmarks.csv').trim().split(/\r?\n/);
  const header=table.shift().split(',');
  assert.equal(table.length,2);
  table.forEach((line,i)=>{
    const cells=line.split(',');
    const ref=Object.fromEntries(header.map((k,j)=>[k,Number(cells[j])]));
    const b=C.history(i,8,0,'base').comparison;
    assert.equal(b.direction,ref.training_direction);
    assert.equal(b.majority,ref.majority_hits);
    for(const [key,column] of [['weather','weather'],['mean','mean'],['lag','lag'],['lagWeather','lag_weather']]){
      assert.equal(b[key].hits,ref[column+'_hits']);
      assert.equal(C.round(b[key].rmse,6),ref[column+'_rmse_pp']);
    }
    for(const f of ['temp','wind','sun']) {
      const single=C.history(i,0,10,'calm',f).comparison;
      assert.deepEqual(single.lag,b.lag);
      assert.notEqual(single.lagWeather.rmse,b.lagWeather.rmse);
    }
  });
});

test('paired reruns keep the same physical paths across capacity and limit changes', () => {
  const set=[C.stabilityRow(run)];
  for(let seed=1730;seed<=1733;seed++)set.push(C.stabilityRow(C.simulate(S.rows,1000,seed)));
  const counts=[20,21,22].map(mw=>C.stabilityAt(set,'shifted',mw,300000,230).filter(x=>x.passes).length);
  assert.deepEqual(counts,[1,1,5]);
  assert.ok(C.stabilityAt(set,'original',22,300000,230).every(x=>!x.passes));
  assert.ok(C.stabilityAt(set,'shifted',22,300000,100).every(x=>!x.passes));
  const second=C.stabilityAt(set,'shifted',22,300000,230)[1];
  assert.equal(second.headroom,2.09);
  assert.equal(second.p95,229.9785);
  assert.throws(()=>C.simulate(S.rows,1000,-1),/seed/);
});

if(process.env.AQ_STABILITY) test('match both Python plans across all seeds and simulation sizes',()=>{
  const [columns,...lines]=fs.readFileSync(process.env.AQ_STABILITY,'utf8').trim().split(/\r?\n/);
  const rows=lines.map(line=>{
    const fields=line.split(',');
    return Object.fromEntries(columns.split(',').map((k,i)=>[k,fields[i]]));
  });
  assert.equal(rows.length,20);
  for(const n of [1000,10000])for(let seed=1729;seed<=1733;seed++){
    const run=C.stabilityRow(C.simulate(S.rows,n,seed));
    for(const plan of ['original','shifted']){
      const ref=rows.find(r=>+r.paths===n&&+r.seed===seed&&r.plan===plan);
      for(const q of [20,21,22]){
        const [actual]=C.stabilityAt([run],plan,q,300000,230);
        assert.equal(actual.es,+ref['worst_es95_at_'+q]);
        assert.equal(actual.p95,+ref.carbon_p95);
        assert.equal(actual.passes,ref['passes_at_'+q]==='True');
      }
    }
  }
});
