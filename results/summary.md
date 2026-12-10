# Experiment results

All 30 optimization runs from the thesis. Each result is the average of three deployments
with the same configuration (thesis §4.3.3). Every run has a report (`.txt`) and a chart (`.png`).

## File naming

`<estimator>_[high_]<performance weight × 100>_<data points>`

- **estimator**: `bayes` = Bayesian estimation (Dirichlet priors), `mle` = Maximum Likelihood Estimation
- **high_**: high-load scenario (5 load-generator pods, about 5× the normal traffic)
- **performance weight**: 30 / 50 / 70 → performance weight 0.3 / 0.5 / 0.7; the energy weight is `1 − performance weight`
- **data points**: size of the historical dataset the Bayesian network was trained on (50 / 100 / 200)

Example: `bayes_30_100` = Bayesian estimation, performance weight 0.3 (energy weight 0.7), 100 data points.

Energy improvement: positive = less energy than the baseline. Response time change: negative = faster than the baseline.

Baseline energy: 55.12 J/s (normal load), 70.86 J/s (high load).

## Normal load

| Run | Estimator | Data points | Energy weight | Performance weight | Optimized energy (J/s) | Energy improvement | Response time change | Thesis figure |
|---|---|---|---|---|---|---|---|---|
| [`bayes_30_50`](bayesian/bayes_30_50.txt) ([chart](bayesian/bayes_30_50.png)) | Bayesian | 50 | 0.7 | 0.3 | 50.20 | +8.92% | +7.07% | 4.1 |
| [`bayes_50_50`](bayesian/bayes_50_50.txt) ([chart](bayesian/bayes_50_50.png)) | Bayesian | 50 | 0.5 | 0.5 | 43.75 | +20.62% | -7.48% | 4.1 |
| [`bayes_70_50`](bayesian/bayes_70_50.txt) ([chart](bayesian/bayes_70_50.png)) | Bayesian | 50 | 0.3 | 0.7 | 44.80 | +18.72% | -9.70% | 4.1 |
| [`bayes_30_100`](bayesian/bayes_30_100.txt) ([chart](bayesian/bayes_30_100.png)) | Bayesian | 100 | 0.7 | 0.3 | 37.76 | +31.50% | -12.35% | 4.2 |
| [`bayes_50_100`](bayesian/bayes_50_100.txt) ([chart](bayesian/bayes_50_100.png)) | Bayesian | 100 | 0.5 | 0.5 | 46.82 | +15.04% | +8.94% | 4.2 |
| [`bayes_70_100`](bayesian/bayes_70_100.txt) ([chart](bayesian/bayes_70_100.png)) | Bayesian | 100 | 0.3 | 0.7 | 58.52 | -6.18% | +8.31% | 4.2 |
| [`bayes_30_200`](bayesian/bayes_30_200.txt) ([chart](bayesian/bayes_30_200.png)) | Bayesian | 200 | 0.7 | 0.3 | 80.60 | -46.24% | +18.07% | 4.3 |
| [`bayes_50_200`](bayesian/bayes_50_200.txt) ([chart](bayesian/bayes_50_200.png)) | Bayesian | 200 | 0.5 | 0.5 | 67.25 | -22.02% | +7.84% | 4.3 |
| [`bayes_70_200`](bayesian/bayes_70_200.txt) ([chart](bayesian/bayes_70_200.png)) | Bayesian | 200 | 0.3 | 0.7 | 39.77 | +27.85% | -11.05% | 4.3 |
| [`mle_30_50`](mle/mle_30_50.txt) ([chart](mle/mle_30_50.png)) | MLE | 50 | 0.7 | 0.3 | 43.40 | +21.26% | +2.81% | 4.1 |
| [`mle_50_50`](mle/mle_50_50.txt) ([chart](mle/mle_50_50.png)) | MLE | 50 | 0.5 | 0.5 | 52.80 | +4.20% | -6.42% | 4.1 |
| [`mle_70_50`](mle/mle_70_50.txt) ([chart](mle/mle_70_50.png)) | MLE | 50 | 0.3 | 0.7 | 61.10 | -10.86% | +5.44% | 4.1 |
| [`mle_30_100`](mle/mle_30_100.txt) ([chart](mle/mle_30_100.png)) | MLE | 100 | 0.7 | 0.3 | 66.44 | -20.55% | +18.37% | 4.2 |
| [`mle_50_100`](mle/mle_50_100.txt) ([chart](mle/mle_50_100.png)) | MLE | 100 | 0.5 | 0.5 | 42.89 | +22.19% | -0.69% | 4.2 |
| [`mle_70_100`](mle/mle_70_100.txt) ([chart](mle/mle_70_100.png)) | MLE | 100 | 0.3 | 0.7 | 63.05 | -14.39% | -1.25% | 4.2 |
| [`mle_30_200`](mle/mle_30_200.txt) ([chart](mle/mle_30_200.png)) | MLE | 200 | 0.7 | 0.3 | 58.07 | -5.36% | +29.77% | 4.3 |
| [`mle_50_200`](mle/mle_50_200.txt) ([chart](mle/mle_50_200.png)) | MLE | 200 | 0.5 | 0.5 | 36.13 | +34.45% | -6.15% | 4.3 |
| [`mle_70_200`](mle/mle_70_200.txt) ([chart](mle/mle_70_200.png)) | MLE | 200 | 0.3 | 0.7 | 75.45 | -36.89% | -2.48% | 4.3 |

## High load

| Run | Estimator | Data points | Energy weight | Performance weight | Optimized energy (J/s) | Energy improvement | Response time change | Thesis figure |
|---|---|---|---|---|---|---|---|---|
| [`bayes_high_30_50`](bayesian/bayes_high_30_50.txt) ([chart](bayesian/bayes_high_30_50.png)) | Bayesian | 50 | 0.7 | 0.3 | 61.09 | +13.80% | -13.12% | 4.4 |
| [`bayes_high_50_50`](bayesian/bayes_high_50_50.txt) ([chart](bayesian/bayes_high_50_50.png)) | Bayesian | 50 | 0.5 | 0.5 | 51.22 | +27.72% | -43.94% | 4.4 |
| [`bayes_high_70_50`](bayesian/bayes_high_70_50.txt) ([chart](bayesian/bayes_high_70_50.png)) | Bayesian | 50 | 0.3 | 0.7 | 46.59 | +34.25% | -57.62% | 4.4 |
| [`bayes_high_30_100`](bayesian/bayes_high_30_100.txt) ([chart](bayesian/bayes_high_30_100.png)) | Bayesian | 100 | 0.7 | 0.3 | 55.07 | +22.29% | -30.58% | 4.6 |
| [`bayes_high_50_100`](bayesian/bayes_high_50_100.txt) ([chart](bayesian/bayes_high_50_100.png)) | Bayesian | 100 | 0.5 | 0.5 | 51.08 | +27.92% | -46.27% | 4.6 |
| [`bayes_high_70_100`](bayesian/bayes_high_70_100.txt) ([chart](bayesian/bayes_high_70_100.png)) | Bayesian | 100 | 0.3 | 0.7 | 52.37 | +26.09% | -60.56% | 4.6 |
| [`mle_high_30_50`](mle/mle_high_30_50.txt) ([chart](mle/mle_high_30_50.png)) | MLE | 50 | 0.7 | 0.3 | 59.54 | +15.97% | -46.82% | 4.5 |
| [`mle_high_50_50`](mle/mle_high_50_50.txt) ([chart](mle/mle_high_50_50.png)) | MLE | 50 | 0.5 | 0.5 | 58.79 | +17.04% | -63.32% | 4.5 |
| [`mle_high_70_50`](mle/mle_high_70_50.txt) ([chart](mle/mle_high_70_50.png)) | MLE | 50 | 0.3 | 0.7 | 58.33 | +17.69% | -54.10% | 4.5 |
| [`mle_high_30_100`](mle/mle_high_30_100.txt) ([chart](mle/mle_high_30_100.png)) | MLE | 100 | 0.7 | 0.3 | 73.09 | -3.15% | -33.83% | 4.7 |
| [`mle_high_50_100`](mle/mle_high_50_100.txt) ([chart](mle/mle_high_50_100.png)) | MLE | 100 | 0.5 | 0.5 | 57.13 | +19.37% | -58.91% | 4.7 |
| [`mle_high_70_100`](mle/mle_high_70_100.txt) ([chart](mle/mle_high_70_100.png)) | MLE | 100 | 0.3 | 0.7 | 43.29 | +38.91% | -57.98% | 4.7 |
