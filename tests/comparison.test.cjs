const { test } = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');

const read = name => fs.readFileSync(path.join(__dirname, '..', 'docs', name), 'utf8');
const page = read('comparison.html');
const csv = read('comparison.csv');
const source = page.match(/<script id="comparison-scale">([\s\S]*?)<\/script>/)[1];
const prepare = vm.runInNewContext(source + '\ncomparisonData');

test('the web chart fits all nine estimates and both ends of every interval', () => {
  const { points, start, end, position } = prepare(csv);
  assert.equal(points.length, 9);
  assert.equal(start, -0.02);
  assert.equal(end, 0.04);
  assert(position(0) > 0 && position(0) < 100);
  for (const {low, delta, high} of points) {
    for (const value of [low, delta, high]) {
      assert(position(value) >= 0 && position(value) <= 100);
    }
  }
});

test('a wider interval expands the axis, and invalid data fails validation', () => {
  const upper = '0.0325338809';
  const extended = prepare(csv.replace(upper, '0.055'));
  assert.equal(extended.end, 0.06);
  assert.throws(() => prepare(csv.replace(upper, 'NaN')), /Invalid interval/);
  assert.throws(() => prepare(csv.replace(upper, '-1')), /Invalid interval/);
  assert.throws(() => prepare(csv.trim().split('\n').slice(0, -1).join('\n')), /Unexpected results/);
});

const panel = vm.runInNewContext(source + '\nmonthScores');
const monthly = read('comparison-months.csv');
const estimates = prepare(csv).points;

test('all nine pooled scores match the published changes, even with unordered months', () => {
  const [header, ...lines] = monthly.trim().split('\n');
  const results = panel([header, ...lines.reverse()].join('\n'), estimates);
  assert.equal(results.months.length, 47);
  for (const month of results.months) {
    const { rows, sessions } = results.omit(month);
    assert.equal(rows.length, 9);
    assert(sessions < 946 && sessions > 900);
    rows.forEach(({full, reduced}, i) => {
      assert(Math.abs(full - estimates[i].delta) < 1e-8);
      assert(Number.isFinite(reduced));
    });
  }
});

test('omitting January 2024 from scoring reverses the 516160 forest comparison', () => {
  const results = panel(monthly, estimates);
  const { rows, sessions } = results.omit('2024-01');
  const clean = rows.find(r => r.symbol === '516160' && r.model === 'Random forest');
  assert.equal(sessions, 924);
  assert.equal(clean.full.toFixed(5), '-0.00204');
  assert.equal(clean.reduced.toFixed(5), '0.00317');
  assert.throws(() => results.omit('2022-12'), /Unknown month/);
});

test('the monthly check rejects incomplete, duplicate and inconsistent records', () => {
  const lines = monthly.trim().split('\n');
  assert.throws(() => panel(lines.slice(0, -1).join('\n'), estimates), /Incomplete/);
  assert.throws(() => panel([...lines, lines[1]].join('\n'), estimates), /Invalid monthly/);
  for (const bad of ['NaN', '', '-0.1']) {
    assert.throws(() => panel(monthly.replace('2.1213021715', bad), estimates), /Invalid monthly/);
  }
  assert.throws(() => panel(monthly.replace('2.1213021715', '10'), estimates), /Mismatched/);
});
