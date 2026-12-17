# Example data

The two small CSV files contain research transformations of Shenzhen weather and ETF 516160 history from the project exports. They deliberately omit absolute prices, raw weather feeds and unrelated fields. See the [field definitions and provenance](../docs/METHODS.md). Numerical fields use decimals, including returns. The `asof` column is the observation date and does not certify publication time.

To use a new website export for personal verification, keep it outside the checkout. From the repository root run `python -m atmosquant --snapshot PATH_TO_JSON`. To regenerate the static sample script from these CSVs run `python -m atmosquant.export`. Keep attribution with the examples.
