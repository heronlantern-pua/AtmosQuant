-- Every version of a delivery day is a separate, atomic capture.
PRAGMA journal_mode = WAL;
CREATE TABLE IF NOT EXISTS forecast_run (
    id INTEGER PRIMARY KEY,
    city TEXT NOT NULL,
    delivery_day TEXT NOT NULL,
    fetched_at TEXT NOT NULL,
    quality TEXT NOT NULL CHECK (quality IN ('dual','partial','single')),
    metadata TEXT NOT NULL,
    UNIQUE (city, fetched_at)
);
CREATE INDEX IF NOT EXISTS forecast_lookup
    ON forecast_run(city, delivery_day, fetched_at DESC);

CREATE TABLE IF NOT EXISTS forecast_hour (
    run_id INTEGER NOT NULL REFERENCES forecast_run(id) ON DELETE CASCADE,
    timestamp TEXT NOT NULL,
    om_temp_c REAL, met_temp_c REAL,
    om_wind10_ms REAL, met_wind10_ms REAL,
    temp_c REAL, wind80_ms REAL, ghi_wm2 REAL,
    delta_c REAL CHECK (delta_c >= 0),
    delta_ms REAL CHECK (delta_ms >= 0),
    flag INTEGER NOT NULL CHECK (flag IN (0, 1)),
    CHECK (wind80_ms BETWEEN 0 AND 100),
    CHECK (ghi_wm2 BETWEEN 0 AND 1500),
    PRIMARY KEY (run_id, timestamp)
) WITHOUT ROWID;

CREATE VIEW IF NOT EXISTS forecast_audit AS
SELECT r.city, r.delivery_day AS day, r.fetched_at, r.quality,
       COUNT(h.timestamp) AS hours, COUNT(h.delta_c) AS paired_temperatures,
       COUNT(h.delta_ms) AS paired_winds,
       ROUND(AVG(h.delta_c), 3) AS temp_mae_c,
       ROUND(AVG(h.delta_ms), 3) AS wind_mae_ms,
       SUM(h.flag) AS flagged_hours,
       SUM(CASE WHEN h.temp_c IS NOT NULL AND h.wind80_ms IS NOT NULL
                AND h.ghi_wm2 IS NOT NULL THEN 1 ELSE 0 END) AS energy_hours
FROM forecast_run AS r
JOIN forecast_hour AS h ON h.run_id = r.id
GROUP BY r.id;
