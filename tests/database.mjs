// Import only the two fixed, comma-free aggregate exports from multifund.py.
import { PGlite } from '@electric-sql/pglite';
import { readFile, writeFile } from 'node:fs/promises';
import assert from 'node:assert/strict';

const file = name => readFile(new URL(name, import.meta.url), 'utf8');
async function rows(name, columns) {
  const [header, ...lines] = (await file('../docs/' + name)).trim().split(/\r?\n/);
  assert.equal(header, columns);
  const size = header.split(',').length;
  return lines.map(line => {
    assert(!line.includes('"'));
    const parts = line.split(',');
    assert.equal(parts.length, size);
    assert(parts.every(part => part !== ''));
    return parts;
  });
}

const summaries = await rows('comparison.csv',
  'symbol,model,sessions,months,lag_rmse,joint_rmse,delta_pp,ci_low,ci_high');
const months = await rows('comparison-months.csv',
  'symbol,model,month,train_end,first_entry,sessions,lag_mse_pp2,joint_mse_pp2');
const addSummary = 'INSERT INTO comparison VALUES (1,$1,$2,$3,$4,$5,$6,$7,$8,$9)';
const addMonth = 'INSERT INTO monthly VALUES (1,$1,$2,$3,$4,$5,$6,$7,$8)';
const monthlyRow = row => [row[0], row[1], row[2] + '-01', ...row.slice(3)];

const db = new PGlite();
try {
  await db.exec(await file('../atmosquant/comparison.sql'));
  await db.transaction(async tx => {
    await tx.exec("INSERT INTO run VALUES (1, DATE '2026-11-30', 7)");
    for (const row of summaries) await tx.query(addSummary, row);
    for (const row of months) await tx.query(addMonth, monthlyRow(row));
  });
  const review = (await db.query('SELECT * FROM paired_review ORDER BY symbol,model')).rows;
  assert.equal(review.length, 9);
  assert.equal(summaries.length, 9);
  assert.equal(months.length, 423);
  for (const row of review) {
    const source = summaries.find(([s, m]) => s === row.symbol && m === row.model);
    assert.equal(Number(row.n), 946);
    assert.equal(Number(row.windows), 47);
    assert.equal(Number(source[2]), Number(row.n));
    assert.equal(Number(source[3]), Number(row.windows));
    assert(Math.abs(row.recomputed_delta - Number(source[6])) < 1e-6);
  }

  // Check SQLSTATEs so that a connection error cannot pass as a rejected row.
  await assert.rejects(db.query(addSummary, summaries[0]), { code: '23505' });
  const overlap = monthlyRow(months[0]);
  overlap[2] = '2020-01-01';
  overlap[3] = overlap[4];
  await assert.rejects(db.query(addMonth, overlap), { code: '23514' });
  const orphan = monthlyRow(months[0]);
  orphan[0] = '999999';
  await assert.rejects(db.query(addMonth, orphan), { code: '23503' });

  const audit = {
    engine: 'PGlite, local in-memory instance',
    summaryRows: review.length, monthlyRows: months.length,
    reaggregated: true, duplicateRejected: true,
    invalidTimingRejected: true, orphanRejected: true
  };
  const reference = JSON.parse(await file('../docs/comparison-checks.json'));
  assert.deepEqual(audit, reference.database);
  if (process.argv[2]) {
    await writeFile(process.argv[2], JSON.stringify(audit, null, 2) + '\n', { flag: 'wx' });
  }
  console.log(audit);
} finally {
  await db.close();
}
