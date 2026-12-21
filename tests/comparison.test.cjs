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
