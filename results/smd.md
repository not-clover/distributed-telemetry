| Detector | Setting | Threshold (train quantile) | Faults caught | Day | Night | Precision | Recall | F1 | False alarms / series / day | Median delay (min) |
|---|---|---|---|---|---|---|---|---|---|---|
| rolling_zscore | window=120 | 0.999 | 94/197 | - | - | 0.30 | 0.48 | 0.37 | 1.25 | 3 |
| isolation_forest | default | 0.995 | 125/197 | - | - | 0.16 | 0.63 | 0.25 | 18.38 | 2 |
| autoencoder | default | 0.9995 | 123/197 | - | - | 0.64 | 0.62 | 0.63 | 2.02 | 0 |
