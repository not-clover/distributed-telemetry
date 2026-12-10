# Changelog

## 0.1.0 (2026-12-10)


### Features

* **agent:** add daily load profile for one cell ([#45](https://github.com/not-clover/distributed-telemetry/issues/45)) ([148e6f2](https://github.com/not-clover/distributed-telemetry/commit/148e6f231b2a0d268c78c488d71ef41d740c268e)), closes [#44](https://github.com/not-clover/distributed-telemetry/issues/44)
* **agent:** add sleeping-cell fault with ground truth ([#54](https://github.com/not-clover/distributed-telemetry/issues/54)) ([42ba794](https://github.com/not-clover/distributed-telemetry/commit/42ba794415f1649a3750907dec91975453908196))
* **agent:** derive the 8 KPIs for 12 cells ([#47](https://github.com/not-clover/distributed-telemetry/issues/47)) ([d661a07](https://github.com/not-clover/distributed-telemetry/commit/d661a0737c7be0d5f943dab9a36d38bb1cacaf0a)), closes [#46](https://github.com/not-clover/distributed-telemetry/issues/46)
* **agent:** export simulated dataset to Parquet ([#51](https://github.com/not-clover/distributed-telemetry/issues/51)) ([8a3877b](https://github.com/not-clover/distributed-telemetry/commit/8a3877b3ad529262f13851a586d987202e67b2e8))
* **api:** accept v1 contract ([#38](https://github.com/not-clover/distributed-telemetry/issues/38)) ([5c949a6](https://github.com/not-clover/distributed-telemetry/commit/5c949a6fae9e28cd57342d2c54e8ba6509311c96)), closes [#37](https://github.com/not-clover/distributed-telemetry/issues/37)
* **detector:** add data loader with time-ordered split and scaling ([#56](https://github.com/not-clover/distributed-telemetry/issues/56)) ([c78dca1](https://github.com/not-clover/distributed-telemetry/commit/c78dca1a16d241701528dbec39870348508ded28)), closes [#55](https://github.com/not-clover/distributed-telemetry/issues/55)
* **detector:** add evaluation with event-level metrics and results table ([#62](https://github.com/not-clover/distributed-telemetry/issues/62)) ([d260d7c](https://github.com/not-clover/distributed-telemetry/commit/d260d7c13c0d43b095bb2b9d6eec51c7c2141a81)), closes [#61](https://github.com/not-clover/distributed-telemetry/issues/61)
* **detector:** add Isolation Forest detector with optional time-of-day features ([#60](https://github.com/not-clover/distributed-telemetry/issues/60)) ([e74cf9d](https://github.com/not-clover/distributed-telemetry/commit/e74cf9db9359bb49ae82d9cdb68ec98d55c17d3b)), closes [#59](https://github.com/not-clover/distributed-telemetry/issues/59)
* **detector:** add PyTorch autoencoder detector ([#67](https://github.com/not-clover/distributed-telemetry/issues/67)) ([714c02f](https://github.com/not-clover/distributed-telemetry/commit/714c02fc47478633353cb41d6b374a4db560c694)), closes [#66](https://github.com/not-clover/distributed-telemetry/issues/66)
* **detector:** add rolling z-score baseline detector ([#58](https://github.com/not-clover/distributed-telemetry/issues/58)) ([5e3324d](https://github.com/not-clover/distributed-telemetry/commit/5e3324d48e1446f7a6e3de3d950d89468857b7a2)), closes [#57](https://github.com/not-clover/distributed-telemetry/issues/57)
* **detector:** benchmark detectors on the SMD dataset ([#64](https://github.com/not-clover/distributed-telemetry/issues/64)) ([54075b5](https://github.com/not-clover/distributed-telemetry/commit/54075b58f2d0019627de84323cb260e2ae01c645)), closes [#63](https://github.com/not-clover/distributed-telemetry/issues/63)
* **edge-agent:** add C++ edge agent scaffold ([0efbf3a](https://github.com/not-clover/distributed-telemetry/commit/0efbf3a93775379a156cd2a27a94dd741c8901cc))
* **observability:** stream simulated cells live through gRPC to Prometheus with live detection ([#69](https://github.com/not-clover/distributed-telemetry/issues/69)) ([7d6529b](https://github.com/not-clover/distributed-telemetry/commit/7d6529b0058eef5291a31fef6c5485ae1b28176b)), closes [#68](https://github.com/not-clover/distributed-telemetry/issues/68)


### Bug Fixes

* **main:** restore ci labeler rule and tidy docs ([#35](https://github.com/not-clover/distributed-telemetry/issues/35)) ([4be4b19](https://github.com/not-clover/distributed-telemetry/commit/4be4b197943ae51d40649dfa21ca245681eb844e)), closes [#34](https://github.com/not-clover/distributed-telemetry/issues/34)


### Documentation

* add EDA notebook for simulated normal data ([#53](https://github.com/not-clover/distributed-telemetry/issues/53)) ([fd80584](https://github.com/not-clover/distributed-telemetry/commit/fd8058487ba82de3f1b68c0dca6604d05b94492e))
