-- A fresh embedded test database. No changes to the public project's SQLite store.
CREATE TABLE run (
  id integer PRIMARY KEY, latest_target date NOT NULL, weather_delay_days integer NOT NULL CHECK(weather_delay_days>=7)
);
CREATE TABLE comparison (
 run_id integer REFERENCES run(id) NOT NULL,
 symbol varchar(6) NOT NULL CHECK(symbol ~ '^[0-9]{6}$'),
 model varchar(32) NOT NULL CHECK(model IN ('OLS','Random forest','XGBoost')),
 sessions integer NOT NULL CHECK(sessions>0),
 windows integer NOT NULL CHECK(windows>=1 AND windows<=sessions),
 lag_rmse numeric(14,8) NOT NULL CHECK(lag_rmse BETWEEN 0 AND 1000),
 joint_rmse numeric(14,8) NOT NULL CHECK(joint_rmse BETWEEN 0 AND 1000),
 delta numeric(14,8) NOT NULL,
 low95 numeric(14,8) NOT NULL, high95 numeric(14,8) NOT NULL,
 CHECK(low95<=high95 AND abs((joint_rmse-lag_rmse)-delta)<=0.000002),
 PRIMARY KEY (run_id,symbol,model)
);
CREATE TABLE monthly (
 run_id integer NOT NULL, symbol varchar(6) NOT NULL, model varchar(32) NOT NULL,
 score_month date NOT NULL, train_end date NOT NULL, first_entry date NOT NULL,
 n integer NOT NULL CHECK(n BETWEEN 1 AND 31),
 lag_mse double precision NOT NULL CHECK(lag_mse BETWEEN 0 AND 1e6),
 joint_mse double precision NOT NULL CHECK(joint_mse BETWEEN 0 AND 1e6),
 PRIMARY KEY(run_id,symbol,model,score_month),
 FOREIGN KEY(run_id,symbol,model) REFERENCES comparison(run_id,symbol,model),
 CHECK(train_end < first_entry)
);
CREATE VIEW paired_review AS
 SELECT run_id,symbol,model,sum(n) AS n,count(*) AS windows,
 sqrt(sum(joint_mse*n)/sum(n))-sqrt(sum(lag_mse*n)/sum(n)) AS recomputed_delta
 FROM monthly GROUP BY run_id,symbol,model;
