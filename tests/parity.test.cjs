const fs=require('node:fs'), path=require('node:path'), vm=require('node:vm');
const test=require('node:test'), assert=require('node:assert/strict');
const ctx={};
vm.runInNewContext(['engine','normalize','quant','panels'].map(
    name=>fs.readFileSync(path.resolve(__dirname,'../demo',name+'.js'),'utf8')).join('\n')+
    '\nObject.assign(globalThis,{Quant,windowsETF})',ctx);
for(const [index, target] of [[0,-0.03623121289],[1,-0.03620548058]]){
  test('Frozen ETF replay '+index,()=>{
    const p={fee:8,cut:0,rf:2,train:60,factors:['temp','wind','sun']};
    const rows=ctx.windowsETF[index], b=ctx.Quant.backtest(rows,p), lab=ctx.Quant.lab(rows,p);
    assert(Math.abs(b.total-target)<1e-9);
    assert.equal(lab.test.hit,index===0?15/22:12/23);
    assert.equal(b.logs.length,index===0?22:23);
  });
}
