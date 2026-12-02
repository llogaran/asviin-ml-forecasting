# Backtest report — xgboost_global

Generated: 2026-12-02T20:16:45Z

- Dataset: `data/processed/demand_daily.csv`
- SHA-256: `7c05f781c7fba6ab744a991949296d683c2fc8c8bc136b8aa3de6adba9380ac2`
- Rows: 65760 | Series: 60 | Dates: 2023-01-01 → 2025-12-31
- Holdout: 2025-12-04 → 2025-12-31 (60 series, 1680 rows, holdout_days=28)

MASE is scaled by the naive-seasonal MAE on the same holdout.

| metric | xgboost_global | naive_seasonal | croston_sba |
| --- | ---: | ---: | ---: |
| MAE | 1.8477 | 2.5481 | 2.2200 |
| WAPE | 0.4911 | 0.6772 | 0.5900 |
| MASE | 0.7251 | 1.0000 | 0.8713 |
| coverage_90 | 0.8179 | — | — |

## Per-series sample

| business | branch | product | rows | mae | naive_mae | croston_mae | coverage_90 |
| --- | --- | --- | ---: | ---: | ---: | ---: | ---: |
| BIZ-001 | B-01 | P-001 | 28 | 3.5909 | 4.3214 | 4.7462 | 0.7143 |
| BIZ-001 | B-01 | P-002 | 28 | 5.4286 | 3.2857 | 4.1035 | 0.8571 |
| BIZ-001 | B-01 | P-003 | 28 | 4.5995 | 3.8789 | 7.1973 | 0.4286 |
| BIZ-001 | B-01 | P-004 | 28 | 3.9929 | 4.6089 | 4.4869 | 0.7500 |
| BIZ-001 | B-01 | P-005 | 28 | 4.3214 | 5.1071 | 3.8993 | 0.8214 |
| BIZ-001 | B-01 | P-006 | 28 | 0.9232 | 2.0896 | 1.4580 | 0.8571 |
| BIZ-001 | B-01 | P-007 | 28 | 2.4286 | 3.8214 | 2.8292 | 0.7500 |
| BIZ-001 | B-01 | P-008 | 28 | 1.7500 | 2.0714 | 2.1090 | 0.8571 |
| BIZ-001 | B-01 | P-009 | 28 | 1.8712 | 2.9286 | 2.5204 | 0.9286 |
| BIZ-001 | B-01 | P-010 | 28 | 0.4286 | 0.7143 | 0.8600 | 0.8929 |

Only the first 10 of 60 series are shown; the full panel is scored in `backtest.json`.
