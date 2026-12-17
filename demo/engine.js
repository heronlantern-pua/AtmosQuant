/* 天象量化气候风险与绿色金融预警系统 · Research edition V1.0
 * 计算层。所有气温使用摄氏度，风速为 m/s，价格为人民币。
 * 纯函数不访问 DOM、网络或本地存储，便于独立复算。
 */
'use strict';
const Engine = (() => {
  const sum = a => a.reduce((s, x) => s + x, 0);
  const avg = a => sum(a) / a.length;
  const clamp = (x, lo = 0, hi = 100) => Math.min(hi, Math.max(lo, x));
  const sd = a => {
    const m = avg(a);
    return Math.sqrt(sum(a.map(x => (x - m) ** 2)) / Math.max(1, a.length - 1));
  };
  const quantile = (a, p) => {
    const z = [...a].sort((x, y) => x - y);
    return z[clamp(Math.ceil(z.length * p) - 1, 0, z.length - 1)];
  };
  function random(seed = 87231) {
    let s = seed >>> 0;
    return () => {
      s = (Math.imul(1664525, s) + 1013904223) >>> 0;
      return (s + 0.5) / 4294967296;
    };
  }
  function normal(rng) {
    return Math.sqrt(-2 * Math.log(rng())) * Math.cos(2 * Math.PI * rng());
  }
  const defaults = {
    warming: 0, load: 360, fossil: 65, factor: 0.82, base: 5, sensitivity: 1.2,
    shock: 15, tonnes: 100000, price: null, confidence: 95,
    index: 'HDD', direction: 'call', ref: 18, strike: 135,
    tick: 1000, rate: 2, sigma: 3, horizon: 7, shift: 0,
    riskLimit: 60, costLimit: 100, emissionLimit: 10, moveLimit: 3
  };
  const levels = s => s >= 75 ? '高风险' : s >= 60 ? '偏高' : s >= 40 ? '中风险' : '低风险';
  const degree = (temp, base, sign = 1) => Math.max(0, sign * (base - temp));

  // 需求相对于同一基线温度的度日差发生变化，单位为万千瓦时和吨。
  function emissions(weather, p) {
    const demand = t => degree(t, 18) + degree(t, 24, -1);
    const baseline = p.load * 10 * (p.fossil / 100) * p.factor;
    const delta = demand(weather.temp) - demand(p.base);
    const change = Math.max(-90, p.sensitivity * delta);
    const use = p.load * (1 + change / 100);
    return {baseline, use, change, tons: baseline * (1 + change / 100)};
  }

  // 气象压力是研究性指标。降温与低温分别处理，缺水用七天累计降水代理。
  function assess(days, previous, p) {
    const sample = days.slice(0, 3);
    const peak = Math.max(...sample.map(d => d.high ?? d.temp));
    const low = Math.min(...sample.map(d => d.low ?? d.temp));
    const aligned = Date.parse(days[0].date) - Date.parse(previous.date) === 86400000;
    const cool = aligned ? previous.temp - Math.min(...sample.map(d => d.temp)) : 0;
    const rain = Math.max(...sample.map(d => d.rain));
    const week = sum(days.map(d => d.rain));
    const wind = avg(sample.map(d => d.wind));
    const solar = avg(sample.map(d => d.sun));
    const heatRisk = clamp((peak - 29) * 9);
    const rainRisk = clamp(rain * 1.4);
    const coldRisk = clamp(Math.max(0, -low * 5) + Math.max(0, cool - 3) * 5);
    const dryRisk = clamp(82 - week * 4);
    const potential = clamp(0.55 * clamp(solar * 5) + 0.45 * clamp(wind * 12));
    const hazards = [heatRisk, rainRisk, coldRisk, dryRisk];
    const thermal = Math.max(heatRisk, coldRisk);
    const costExposure = clamp(Math.abs(p.shock) * 3);
    const composite = clamp(0.45 * Math.max(...hazards) + 0.2 * avg(hazards)
      + 0.15 * costExposure + 0.2 * clamp(Math.abs(emissions(sample[0], p).change) * 6));
    const sectors = [
      ['火力发电', 'factory', 0.8 * thermal + 0.2 * costExposure, '温度负荷与配额价格'],
      ['农业种植', 'wheat', 0.5 * Math.max(rainRisk, dryRisk) + 0.4 * thermal + 0.1 * dryRisk, '水分供给和温度胁迫'],
      ['交通运输', 'truck', 0.56 * thermal + 0.34 * rainRisk + 0.1 * clamp(wind * 10), '极端气温、强降雨和风速'],
      ['光伏发电', 'sun', 0.75 * clamp(100 - solar * 5) + 0.15 * rainRisk + 0.1 * thermal, '太阳辐射不足和极端天气'],
      ['风力发电', 'wind', 0.8 * clamp(Math.abs(wind - 9) * 11) + 0.2 * thermal, '风速偏离参考值和温度压力']
    ].map(([name, icon, score, cause]) => ({name, icon, score: Math.round(score), cause}))
      .sort((a,b) => b.score - a.score);
    return {composite, aligned, potential, dryRisk, hazards, sectors, peak, low, cool, rain, week, wind, solar};
  }

  function returns(rows, name) {
    return rows.slice(1).map((d, i) => d[name] / rows[i][name] - 1);
  }
  function stress(history, p) {
    const current = p.price * p.tonnes;
    const future = current * (1 + p.shock / 100);
    const changes = returns(history, 'carbon');
    // 对待购方，正收益率意味着采购成本上升。
    const risk = Math.max(0, quantile(changes, p.confidence / 100));
    return {
      current, future, delta: current * p.shock / 100,
      valueAtRisk: current * risk, risk, volatility: sd(changes) * Math.sqrt(252)
    };
  }

  function correlation(a, b) {
    const ma = avg(a), mb = avg(b);
    const den = sd(a) * sd(b) * (a.length - 1);
    if (den < 1e-12) return null;
    return clamp(sum(a.map((x, i) => (x - ma) * (b[i] - mb))) / den, -1, 1);
  }
  // 对标准化因子的增广矩阵作带主元选择的消元，拒绝不可识别的回归。
  function solve(matrix) {
    const n = matrix.length;
    for (let k = 0; k < n; k++) {
      let best = k;
      for (let i = k + 1; i < n; i++) {
        if (Math.abs(matrix[i][k]) > Math.abs(matrix[best][k])) best = i;
      }
      [matrix[k], matrix[best]] = [matrix[best], matrix[k]];
      const pivot = matrix[k][k];
      if (Math.abs(pivot) < 1e-8) return null;
      matrix[k] = matrix[k].map(x => x / pivot);
      for (let i = 0; i < n; i++) {
        if (i === k) continue;
        const ratio = matrix[i][k];
        matrix[i] = matrix[i].map((x,j) => x - ratio * matrix[k][j]);
      }
    }
    return matrix.map(row => row[n]);
  }
  function stocks(history) {
    const y = returns(history, 'stock').map(v => v * 100);
    const factors = ['temp', 'rain', 'wind', 'sun'].map(key => history.slice(1).map(d => d[key]));
    const corrs = factors.map(a => correlation(a,y));
    const means = factors.map(avg), scales = factors.map(sd);
    const noisy = sd(y) < 1e-10 || scales.some(x => x < 1e-9);
    const z = factors.map((a,i) => a.map(v => (v - means[i]) / (scales[i] || 1)));
    const my = avg(y);
    const dot = (a,b) => sum(a.map((x,i) => x * b[i]));
    const gram = z.map(col => [...z.map(other => dot(col,other)), dot(col,y)]);
    const beta = noisy ? null : solve(gram);
    const actual = y.map((v,i) => ({date: history[i+1].date, value:v}));
    if (!beta) return {corrs, actual, coeff: null};
    const fit = y.map((v,i) => my + sum(z.map((a,j) => beta[j] * a[i])));
    const residual = sum(y.map((v,i) => (v - fit[i]) ** 2));
    const r2 = clamp(1 - residual / sum(y.map(v => (v - my) ** 2)), 0, 1);
    const coeff = beta.map((b,i) => b / scales[i]);
    return {corrs, actual, coeff, fit, r2, intercept: my - dot(means, coeff)};
  }

  // 固定随机种子与相同路径有利于比较情景。残差为平稳 AR(1)，边际标准差 sigma。
  function option(days, p, paths = 10000) {
    const sign = p.index === 'HDD' ? 1 : -1;
    const payoff = index => Math.max(0, (p.direction === 'call' ? 1 : -1) * (index - p.strike)) * p.tick;
    const horizon = days.slice(0, p.horizon);
    const expected = sum(horizon.map(d => degree(d.temp + p.shift, p.ref, sign)));
    const rho = 0.65;
    const rng = random(907);
    const discount = Math.exp(-p.rate * horizon.length / 36500);
    let hits = 0;
    const payouts = [], indices = [];
    const samples=horizon.map(()=>new Float64Array(paths));
    for (let i = 0; i < paths; i++) {
      let error = normal(rng) * p.sigma, index = 0;
      let step=0;
      for (const day of horizon) {
        error = rho * error + p.sigma * Math.sqrt(1 - rho ** 2) * normal(rng);
        samples[step++][i]=day.temp+p.shift+error;
        index += degree(day.temp + p.shift + error, p.ref, sign);
      }
      const payout = payoff(index);
      if (payout > 0) hits++;
      payouts.push(payout * discount);
      indices.push(index);
    }
    const min = Math.floor(Math.min(...indices));
    const width = Math.max(1, Math.ceil((Math.max(...indices) - min) / 18));
    const bins = Array(18).fill(0);
    for (const index of indices) bins[Math.min(17, Math.floor((index - min) / width))]++;
    return {
      samples,expected, price: avg(payouts), probability: hits / paths, paths,
      error: sd(payouts) / Math.sqrt(paths), mean: avg(indices), bins, min, width
    };
  }
  function warnings(a, emission, cost, move, p) {
    const items = [];
    function add(score, title, message, target) {
      items.push({score, title, message, target});
    }
    if (a && a.composite >= p.riskLimit) {
      add(a.composite, '气候金融风险达到阈值',
        '综合指数为 ' + a.composite.toFixed(1) + '，设定阈值为 ' + p.riskLimit + '。可查看分行业的风险来源。', 'climate');
    }
    if (a && a.cool >= 6) {
      add(76, '降温可能推高供暖需求',
        '未来三日最低日均温较基准日低 ' + a.cool.toFixed(1) + ' °C，建议复核供暖负荷与配额需求。', 'emission');
    }
    if (a && (a.peak >= 35 || a.rain >= 50 || a.dryRisk >= 75)) {
      add(Math.max(...a.hazards), '气象压力提示',
        '请核对' + [a.peak >= 35 && '高温', a.rain >= 50 && '强降雨', a.dryRisk >= 75 && '少雨'].filter(Boolean).join('、') + '对区域生产的影响。', 'climate');
    }
    if (cost.delta >= p.costLimit * 10000) {
      add(68, '碳配额采购成本增加', '当前涨价情景下，预计新增成本 ' + (cost.delta / 10000).toFixed(2) + ' 万元。请核对企业待购量及成本预算。', 'asset');
    }
    if (emission && emission.baseline > 0 && emission.change >= p.emissionLimit) {
      add(65, '电力碳排放增幅触线', '首日排放较基线增加 ' + emission.change.toFixed(1) + '%。可调整供电结构，比较减排情景。', 'emission');
    }
    if (Math.abs(move) >= p.moveLimit) {
      add(62, '碳价波动达到阈值', '最近两期价格变动 ' + move.toFixed(2) + '%。请核实数据来源和价格日期。', 'asset');
    }
    return items.sort((a,b) => b.score - a.score);
  }
  return {sum, avg, sd, clamp, random, normal, defaults, levels, degree, emissions,
    assess, returns, stress, correlation, stocks, option, warnings, quantile};
})();
if (typeof module !== 'undefined') module.exports = Engine;
