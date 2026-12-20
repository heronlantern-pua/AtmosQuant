"""Offline boundary, timing and estimation checks for downside probabilities."""
from datetime import date, timedelta
import unittest

import numpy as np

from atmosquant import logistic, tail_features as tf


def sample():
    rng = np.random.default_rng(302)
    first = date(2022, 1, 1)
    obs = {first + timedelta(days=i): tuple(rng.normal(size=3)) for i in range(520)}
    days = [day for day in obs if day.weekday() < 5]
    quotes = list(zip(days, 100 * np.cumprod(1 + rng.normal(.0002, .019, len(days)))))
    return quotes, obs


class LogisticTests(unittest.TestCase):
    def test_intercept_matches_rate_even_with_constant_predictor(self):
        x = np.ones((8, 1))
        model = logistic.fit(x, [1, 0, 0, 0, 1, 0, 0, 0])
        np.testing.assert_allclose(model.probability(x), .25)
        self.assertEqual(model.weights[1], 0.)

    def test_ridge_handles_separation_and_repeated_columns(self):
        z = np.arange(-15, 16, dtype=float)
        x = np.column_stack((z, z))
        y = (z > 0).astype(int)
        model = logistic.fit(x, y)
        p = model.probability(x)
        self.assertTrue(np.all(np.diff(p) > 0))
        self.assertAlmostEqual(model.weights[1], model.weights[2])
        self.assertAlmostEqual(float(p.mean()), float(y.mean()), places=8)
        # Check the penalised score equation independently of the solver.
        design = (x - model.mean) / model.scale
        np.testing.assert_allclose(design.T @ (y - p), model.weights[1:], atol=1e-8)

    def test_train_scaling_is_fixed_for_future_predictions(self):
        x = np.array([[1], [4], [7], [8], [9]], dtype=float)
        y = [0, 1, 0, 0, 1]
        model = logistic.fit(x, y)
        p = model.probability([[5]])[0]
        self.assertAlmostEqual(p, model.probability([[5], [1e6]])[0])
        transformed = logistic.fit(2*x + 10, y)
        self.assertAlmostEqual(p, transformed.probability([[20]])[0])
        with np.errstate(over="raise"):
            np.testing.assert_array_equal(logistic.expit([-1e5, 0, 1e5]), [0, .5, 1])

    def test_invalid_inputs_and_nonconvergence_are_visible(self):
        for y in ([1], [1, 1], [1, 2], [0, float("nan")]):
            with self.assertRaises(ValueError):
                logistic.fit([[0], [1]], y)
        with self.assertRaises(ValueError):
            logistic.fit([[1], [np.inf]], [0, 1])
        with self.assertRaises(ValueError):
            logistic.fit([[0], [1]], [0, 1], penalty=0)
        with self.assertRaises(ArithmeticError):
            logistic.fit([[0], [1]], [0, 1], max_steps=1)


class AlignmentTests(unittest.TestCase):
    def test_feature_indices_and_loss_threshold(self):
        quotes, weather = sample()
        prices = [100.] * 23
        prices[20:23] = [110., 120., 117.60]
        dates = [d for d, _ in quotes[:23]]
        row = tf.examples(list(zip(dates, prices)), weather, 7)[0]
        self.assertEqual(row.last_price, dates[20])
        self.assertAlmostEqual(row.predictors[0], .1)
        self.assertAlmostEqual(row.predictors[1], .1 / np.sqrt(20))
        self.assertEqual(row.weather_day, dates[21] - timedelta(days=7))
        self.assertEqual(row.event, 1)
        prices[22] += .01
        self.assertEqual(tf.examples(list(zip(dates, prices)), weather, 7)[0].event, 0)

    def test_future_prices_and_unavailable_weather_do_not_affect_forecast(self):
        quotes, weather = sample()
        for delay in tf.DELAY_DAYS:
            rows = tf.examples(quotes, weather, delay)
            _, _, test = list(tf.folds(rows))[1]
            selected = rows[test[4]]
            forecasts, _ = tf.predict_months(rows, delay)
            # Change every price from entry and every observation after the feature date.
            changed = [(d, p * 1.12 if d >= selected.entry else p) for d, p in quotes]
            revised = {d: tuple(x + 12 for x in obs) if d > selected.weather_day else obs
                       for d, obs in weather.items()}
            after, _ = tf.predict_months(tf.examples(changed, revised, delay), delay)
            compared = 0
            for a, b in zip(forecasts, after, strict=True):
                if a["day"] > str(selected.day):
                    break
                for name in tf.MODELS:
                    self.assertAlmostEqual(a[name], b[name], places=12)
                compared += 1
            self.assertGreater(compared, 10)

    def test_folds_exclude_entry_label_and_update_only_between_months(self):
        rows = tf.examples(*sample(), 14)
        indices = []
        for _, stop, test in tf.folds(rows):
            self.assertEqual(rows[stop].day, rows[test[0]].entry)
            self.assertEqual(rows[stop-1].day, rows[test[0]].last_price)
            indices.extend(test)
        self.assertEqual(indices, [i for i, row in enumerate(rows) if row.day >= tf.FIRST_TEST])
        forecasts, slopes = tf.predict_months(rows, 14)
        self.assertEqual(len(slopes), len(list(tf.folds(rows))) * len(tf.FEATURES))
        for item in forecasts:
            self.assertLess(item["train_end"], item["entry"])
            self.assertTrue(all(0 < item[k] < 1 for k in tf.MODELS))

    def test_missing_history_never_falls_back_to_a_nearby_day(self):
        quotes, weather = sample()
        rows = tf.examples(quotes, weather, 7)
        with self.assertRaises(ValueError):
            tf.predict_months(rows, 14)
        with self.assertRaises(ValueError):
            list(tf.folds(rows[:2] + rows[3:]))
        with self.assertRaises(ValueError):
            tf.examples(quotes, weather, 3)
        del weather[rows[-1].weather_day]
        with self.assertRaises(ValueError):
            tf.examples(quotes, weather, 7)


if __name__ == "__main__":
    unittest.main()
