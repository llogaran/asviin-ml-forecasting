# Backtest report — xgboost_global

Generated: 2026-12-12T17:59:56Z

- Dataset: `data/processed/demand_daily.csv`
- SHA-256: `9ba6707da8c4431abb7b33f7f38b7a1d1d33f0779ab6745ef60c3301c80604d2`
- Rows: 65760 | Series: 60 | Dates: 2023-12-01 → 2026-11-30
- Holdout: 2026-11-03 → 2026-11-30 (60 series, 1680 rows, holdout_days=28)

MASE is scaled by the naive-seasonal MAE on the same holdout.

| metric | xgboost_global | naive_seasonal | croston_sba |
| --- | ---: | ---: | ---: |
| MAE | 1.5217 | 2.1442 | 1.8790 |
| WAPE | 0.4918 | 0.6930 | 0.6073 |
| MASE | 0.7097 | 1.0000 | 0.8763 |
| coverage_90 | 0.8542 | — | — |

## Per-series sample

| business | branch | product | rows | mae | naive_mae | croston_mae | coverage_90 |
| --- | --- | --- | ---: | ---: | ---: | ---: | ---: |
| BIZ-001 | B-01 | P-001 | 28 | 4.6424 | 6.2857 | 5.1159 | 0.6071 |
| BIZ-001 | B-01 | P-002 | 28 | 2.1786 | 3.8571 | 3.0510 | 0.9286 |
| BIZ-001 | B-01 | P-003 | 28 | 3.7371 | 4.6561 | 4.8777 | 0.6071 |
| BIZ-001 | B-01 | P-004 | 28 | 3.4323 | 4.2504 | 3.9132 | 0.7857 |
| BIZ-001 | B-01 | P-005 | 28 | 1.7857 | 2.4643 | 3.4175 | 0.9286 |
| BIZ-001 | B-01 | P-006 | 28 | 0.8650 | 1.4750 | 1.6522 | 0.8571 |
| BIZ-001 | B-01 | P-007 | 28 | 1.8929 | 2.0714 | 2.2263 | 0.8571 |
| BIZ-001 | B-01 | P-008 | 28 | 1.0357 | 1.6071 | 1.8091 | 0.8929 |
| BIZ-001 | B-01 | P-009 | 28 | 2.2143 | 2.4643 | 2.5680 | 0.9286 |
| BIZ-001 | B-01 | P-010 | 28 | 0.3929 | 0.8214 | 0.8207 | 0.9286 |

Only the first 10 of 60 series are shown; the full panel is scored in `backtest.json`.
