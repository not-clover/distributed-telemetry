| Detector | Setting | Threshold (train quantile) | Faults caught | Day | Night | Precision | Recall | F1 | False alarms / series / day | Median delay (min) |
|---|---|---|---|---|---|---|---|---|---|---|
| rolling_zscore | window=30 (2/5) | 0.9999 | 64/75 | 47/49 | 17/26 | 0.29 ± 0.03 | 0.86 ± 0.11 | 0.43 ± 0.04 | 0.37 ± 0.06 | 0 |
| isolation_forest | default | 0.99 | 37/75 | 22/49 | 15/26 | 0.06 ± 0.02 | 0.49 ± 0.09 | 0.11 ± 0.03 | 5.30 ± 0.49 | 29 |
| isolation_forest_time | default | 0.99 (4/5) | 64/75 | 40/49 | 24/26 | 0.26 ± 0.06 | 0.84 ± 0.10 | 0.39 ± 0.07 | 5.51 ± 1.42 | 4 |
| autoencoder | default | 0.9999 | 31/75 | 29/49 | 2/26 | 0.24 ± 0.06 | 0.42 ± 0.09 | 0.30 ± 0.05 | 0.30 ± 0.08 | 0 |
