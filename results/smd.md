| Detector | Threshold (train quantile) | Faults caught | Day | Night | Precision | Recall | F1 | False alarms / series / day | Median delay (min) |
|---|---|---|---|---|---|---|---|---|---|
| rolling_zscore | 0.9995 | 71/197 | - | - | 0.29 | 0.36 | 0.32 | 0.87 | 4 |
| isolation_forest | 0.995 | 125/197 | - | - | 0.16 | 0.63 | 0.25 | 18.38 | 2 |
| autoencoder | 0.9995 | 123/197 | - | - | 0.64 | 0.62 | 0.63 | 2.02 | 0 |
