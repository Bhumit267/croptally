# Evaluation

## Data coverage

The pinned 2021–2026 archive yielded 116,612 Rajasthan rows for the three pilot crops. The import accepted 116,580 and quarantined 32 rows under explicit reason codes. Rerunning the same import inserted or updated zero observations.

| Crop | Clean observations | Distinct district–market labels |
| --- | ---: | ---: |
| Onion | 39,575 | 105 |
| Potato | 38,380 | 95 |
| Tomato | 38,625 | 97 |

Coverage dates span 1 January 2021 to 20 April 2026, with 1,905 distinct report dates and 114 distinct district–market labels across the three crops. Revisions and market aliases in the source can affect counts. Each series retains its variety and grade, and missing reports remain gaps in the underlying observations.

## Forecast evaluation

The published demo contains 137 market-series/horizon forecasts with a common 15 October 2025 cutoff. Each series requires at least 180 observed dates in the trailing year and a price within seven days of the cutoff. Each horizon needs at least 30 calibration and 30 final holdout observations. Training targets, calibration targets and holdout targets stay within their respective time windows. Missing observations may be carried forward as lag inputs, while every evaluated target is an observed price.

The model comparison includes two baselines, Statsmodels autoregression and XGBoost. The stronger baseline is selected from two rolling-origin validation folds. A challenger must beat it on final holdout MAE and a majority of validation folds. Because the final holdout also screens challengers, its figures are selection-aware estimates. A later live monitoring period would provide a fresh evaluation of the chosen model.

Prediction bands use an 80% target and the observed absolute-error distribution in the calibration window. The app displays the actual holdout coverage and scored count. Archived observations have reporting dates but lack historical publication and correction timestamps, so the demo cannot reconstruct the exact data vintage available to a grower in 2025.

| Crop | 1-day mean MAE | 3-day mean MAE | 7-day mean MAE | Mean 7-day interval coverage |
| --- | ---: | ---: | ---: | ---: |
| Onion | ₹89.69 | ₹121.31 | ₹154.83 | 78.7% |
| Potato | ₹68.69 | ₹83.00 | ₹102.30 | 85.0% |
| Tomato | ₹217.68 | ₹340.70 | ₹456.40 | 77.3% |

Each value averages the scored series for that crop and horizon with equal weights. There were 15 eligible seven-day tomato series, of which 14 retained a baseline. Seven-day estimates were more variable for tomato than for onion and potato in this archive window.

## Selling decision simulation

The reproducible command `uv run python -m croptally backtest` compares Alwar, Jodhpur and Udaipur for Tomato, variety Other, grade FAQ. It assumes 50 quintals and illustrative transport of ₹40, ₹300 and ₹80 per quintal respectively. All three strategies use reports from the preceding calendar day to make a decision and score it against matching reports on the following calendar day. Restricting the sample to days with all three markets reporting on both dates limits generalization.

| Rule | Mean estimated net per 50 quintals |
| --- | ---: |
| Sell at the origin | ₹118,394.74 |
| Choose highest prior-day price | ₹125,763.16 |
| Choose highest prior-day net proceeds | ₹126,423.25 |

Across 228 matched days, the net-proceeds strategy beat the highest-price strategy 34 times, tied 183 times and lost 11 times. These are modeled results under the stated costs, with no verified historical transport fees or farmer transaction amounts.
