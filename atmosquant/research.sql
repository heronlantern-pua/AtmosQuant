-- SQLite 3.25+. The Python importer supplies typed values in one transaction.
-- A delay is a sensitivity case. The two cases share the same realised returns.
CREATE TABLE fold (
    delay_days INTEGER NOT NULL CHECK (delay_days IN (7, 14)),
    month TEXT NOT NULL,
    n INTEGER NOT NULL CHECK (n > 0),
    train_n INTEGER NOT NULL CHECK (train_n > 0),
    train_end TEXT NOT NULL,
    first_trade TEXT NOT NULL CHECK (train_end < first_trade),
    PRIMARY KEY (delay_days, month)
) WITHOUT ROWID;

CREATE TABLE performance (
    delay_days INTEGER NOT NULL,
    month TEXT NOT NULL,
    model TEXT NOT NULL CHECK (model IN ('lag','weather','joint','train_mean','hold')),
    net_pct REAL NOT NULL CHECK (net_pct > -100),
    mse REAL CHECK (mse >= 0),
    wealth REAL NOT NULL CHECK (wealth > 0),
    CHECK ((model = 'hold') = (mse IS NULL)),
    PRIMARY KEY (delay_days, model, month),
    FOREIGN KEY (delay_days, month) REFERENCES fold
) WITHOUT ROWID;

-- Use a floor of one for starting wealth, even when the first month loses money.
CREATE VIEW equity AS
WITH path AS (
    SELECT p.*, f.n,
           MAX(wealth) OVER (
               PARTITION BY delay_days, model ORDER BY month
               ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
           ) AS peak
    FROM performance p JOIN fold f USING (delay_days, month)
)
SELECT delay_days, month, model, n, net_pct, mse, wealth,
       100 * (wealth / MAX(1.0, peak) - 1) AS drawdown_pct
FROM path;

-- Squared errors are averaged over sessions. Each fold has a different size.
CREATE VIEW weather_effect AS
SELECT j.delay_days, j.month, j.n, j.net_pct AS joint_pct, l.net_pct AS lag_pct,
       h.net_pct AS hold_pct, j.mse AS joint_mse, l.mse AS lag_mse,
       (j.mse - l.mse) * j.n AS extra_squared_error,
       j.net_pct - l.net_pct AS return_gap_pp
FROM equity j
JOIN performance l USING (delay_days, month)
JOIN performance h USING (delay_days, month)
WHERE j.model = 'joint' AND l.model = 'lag' AND h.model = 'hold';

-- Full trailing windows only. Each month is unique and contiguous at import.
CREATE VIEW trailing_year AS
WITH periods AS (
    SELECT delay_days, month, model,
           LAG(month, 11) OVER w AS start_month,
           LAG(wealth, 12, 1.0) OVER w AS initial, wealth,
           SUM(n) OVER w AS sessions,
           SUM(mse * n) OVER w / SUM(n) OVER w AS pooled_mse
    FROM equity
    WINDOW w AS (PARTITION BY delay_days, model ORDER BY month
                 ROWS BETWEEN 11 PRECEDING AND CURRENT ROW)
)
SELECT delay_days, model, start_month, month AS end_month, sessions,
       100 * (wealth / initial - 1) AS net_pct, pooled_mse
FROM periods WHERE start_month IS NOT NULL;

-- Daily records exist only in the local audit. Returns below are decimal fractions.
CREATE TABLE execution (
    delay_days INTEGER NOT NULL,
    month TEXT NOT NULL,
    day TEXT NOT NULL,
    model TEXT NOT NULL,
    actual REAL NOT NULL,
    forecast REAL,
    position INTEGER NOT NULL CHECK (position IN (0, 1)),
    sides INTEGER NOT NULL CHECK (sides BETWEEN 0 AND 2),
    net REAL NOT NULL,
    PRIMARY KEY (delay_days, model, day),
    FOREIGN KEY (delay_days, model, month) REFERENCES performance
) WITHOUT ROWID;

-- Attribute arithmetic daily differences, including fees on same-position days.
CREATE VIEW allocation AS
SELECT j.delay_days, j.position AS joint_in, l.position AS lag_in,
       COUNT(*) AS sessions, SUM(j.sides) AS joint_sides, SUM(l.sides) AS lag_sides,
       100 * SUM((j.position - l.position) * j.actual) AS gross_sum_pp,
       100 * SUM(j.net - l.net) AS net_sum_pp
FROM execution j
JOIN execution l USING (delay_days, day)
WHERE j.model = 'joint' AND l.model = 'lag'
GROUP BY j.delay_days, j.position, l.position;
