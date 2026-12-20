-- Local research database. The public report contains only pooled results.
CREATE TABLE observation (
    day TEXT PRIMARY KEY,
    entry TEXT NOT NULL,
    last_price TEXT NOT NULL,
    train_end TEXT NOT NULL,
    train_n INTEGER NOT NULL CHECK (train_n > 0),
    event INTEGER NOT NULL CHECK (event IN (0, 1)),
    CHECK (train_end <= last_price AND last_price < entry AND entry < day)
) WITHOUT ROWID;

CREATE TABLE forecast (
    delay_days INTEGER NOT NULL CHECK (delay_days IN (7, 14)),
    model TEXT NOT NULL,
    day TEXT NOT NULL REFERENCES observation,
    probability REAL NOT NULL CHECK (probability BETWEEN 0 AND 1),
    PRIMARY KEY (delay_days, model, day)
) WITHOUT ROWID;

CREATE VIEW probability_scores AS
SELECT delay_days, model, day, event, probability,
       (probability - event) * (probability - event) AS brier,
       CASE WHEN probability < 0.05 THEN 0
            WHEN probability < 0.10 THEN 1
            WHEN probability < 0.20 THEN 2
            WHEN probability < 0.40 THEN 3
            ELSE 4 END AS band
FROM forecast JOIN observation USING (day);

-- Pair the same observation under both models. Negative loss differences
-- favour the forecast that includes delayed weather.
CREATE VIEW paired_loss AS
SELECT a.delay_days, a.day, a.event, a.probability AS weather_probability,
       b.probability AS control_probability, a.brier - b.brier AS brier_gap
FROM probability_scores a JOIN probability_scores b USING (delay_days, day)
WHERE a.model = 'joint' AND b.model = 'market';

CREATE VIEW reliability AS
SELECT delay_days, model, band, COUNT(*) AS n, SUM(event) AS events,
       AVG(probability) AS mean_probability, AVG(event) AS observed_rate,
       AVG(brier) AS mean_brier
FROM probability_scores
GROUP BY delay_days, model, band;

CREATE VIEW monthly_tail AS
SELECT delay_days, SUBSTR(day,1,7) AS month, COUNT(*) AS n, SUM(event) AS events,
       AVG(control_probability) AS mean_control, AVG(weather_probability) AS mean_joint,
       AVG(brier_gap) AS brier_gap
FROM paired_loss GROUP BY delay_days, month;
