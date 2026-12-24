# CellPulse

A 5G radio cell can stop serving people while still reporting that everything is fine. This is called a sleeping cell, and since no alarm goes off, nobody notices until users complain.

CellPulse watches live data from simulated cells and raises the alarm itself. I also wanted to know if a neural network is really better at this than simple statistics, so I tested three detectors under the same rules:

- **On my simulated cells, the simplest one won.** A rolling z-score caught 64 of 75 faults, and the autoencoder caught 31.
- **On 28 real servers, it flipped.** The autoencoder scored an F1 of 0.63, and the z-score 0.37.

So the best model depends on the data, and good results on simulated data alone can be misleading.

![Live demo: a sleeping cell is flagged](docs/demo.gif)

## What it does

- Simulator: It generates realistic data, four weeks of minute-by-minute data for 12 radio cells at 3 sites (8 KPIs). The traffic for a day follows a rhythm (morning, lunch and evening peaks on weekdays, one afternoon peak at weekends) and these KPIs move together the way they would move in a real network. This is done by having a hidden load (0 = empty, 1 = full) and calculating 7 KPIs from it: more load means more users, more radio resources used, less speed per user and more delay. This way the KPIs agree with each other. SINR (signal quality) is not calculated from load because it depends on other factors like distance. A seed is also introduced to make every run reproducible.
- Fault injection: A sleeping cell is a cell that fails to perform while appearing fine and active. Because no alarms are raised, service degrades silently. However, a total outage can be caught with a trivial rule like "users < 5", so the simulator uses partial outages (60–100 % of traffic lost) to make detection harder. Where and when each fault happens is saved in a separate file, so it can never accidentally be used to train a detector, which prevents data leakage.
- Three detectors: These help answer the question whether a more complex model actually gives better results than a simpler one.
  - Rolling z-score: How far is each minute from the average of the last hour?
  - Isolation Forest (scikit-learn): How easy is this minute to separate from normal ones? Optionally also told the time of day.
  - Autoencoder (PyTorch): A small neural network that learns to rebuild normal 30-minute windows of all metrics. Badly rebuilt minutes are anomalies.
- Fair evaluation: All three detectors are fairly judged as they all go through the same procedure on the simulated cells (5 seeds) and on a public dataset of 28 real servers (SMD benchmark).
- Live pipeline: Agents stream the simulated KPIs over gRPC to a collector that scores every cell as the data arrives. Prometheus stores the results and a Grafana dashboard shows the alarm when a sleeping cell appears.

## Architecture

```mermaid
flowchart LR
  A1[agent site-a] -- gRPC stream --> C
  A2[agent site-b] -- gRPC stream --> C
  A3[agent site-c] -- gRPC stream --> C
  C["collector<br/>(live rolling z-score per cell)"] -- /metrics --> P[(Prometheus)]
  P --> G[Grafana dashboard]
```

- Agent: Replays one simulated site and sends that site's KPIs every (simulated) minute over one long-lived gRPC stream.
- gRPC: A way for programs to call each other over a network. The message format (API) is defined in a [.proto file](proto/cellpulse/v1/telemetry.proto).
- Collector: Receives the messages and keeps each cell's activity from the last 60 minutes in its memory. It scores every new minute with the rolling z-score and raises an alarm (0/1) when the score is above the threshold. KPIs, scores and alarms are shown on a web page, `/metrics`.
- Prometheus: It pulls the collector's data from `/metrics` every second and stores what it sees with a timestamp.
- Grafana: Draws dashboards from Prometheus's database.
- With this architecture, the detector runs inside the collector, which makes the system simple but also gives the collector two jobs. In a larger system detection would be a separate service that can scale on its own.

## Quick start

```bash
make dev            # virtual env, dependencies, generated gRPC code, git hooks
make test           # 71 tests
make up             # live demo; open http://localhost:3000 (fault appears after ~3 min)
make down
```

Reproduce the results:

```bash
cellpulse-evaluate                    # simulated data, 5 seeds (~2 min)
git clone --depth 1 --filter=blob:none --sparse https://github.com/NetManAIOps/OmniAnomaly.git data/omnianomaly
git -C data/omnianomaly sparse-checkout set ServerMachineDataset
cellpulse-evaluate --dataset smd      # real servers (~3 min)
```

## How the detectors are evaluated

The goal is to compare detectors so that the only difference is the detector itself.

- Time-ordered split without shuffling, so that the future can't help predict the past (shuffling would mix future minutes into training). Each series is split into Train / Tune / Test: 2 weeks / 1 week / 1 week on the simulated data (SMD has its own train file, and its test file is split into two halves for tune and test).
- The training data is normal behaviour. The detector only learns what normal looks like, and faults are only placed in the tune and test weeks. Scaling is also fitted on the training data only, because to rescale a KPI you need its mean and spread; using test data for that would lead to data leakage.
- Every choice is made on the tune part with the same rule for every detector. Each detector gives each minute a score, and to turn these scores into alarms there is a cut-off (the threshold, a percentile of the detector's own scores on normal training data, so it works on whatever scale a detector's scores have). The setting (e.g. the z-score window) and the threshold are both picked by the best F1 on the tune part. The test part is only used once, at the end.
- Scoring is per fault (event-level), not per minute. A fault is caught if at least one alarm falls inside it, and an alarm counts as false if it overlaps no fault. False alarms per day and how many minutes it takes to raise the alarm are also reported.
- No point-adjust scoring is used, as it inflates the scores: if even one minute of an anomaly is flagged, point-adjust counts every minute of that anomaly as correctly detected.
- Several seeds are used. With one seed there were only 13 test faults; 5 seeds give more test faults, which makes the result fairer so that one lucky or unlucky fault placement doesn't matter as much. Mean ± standard deviation shows how much the results vary between the seeds.

## Results

**Simulated cells** (5 seeds, 75 test faults)

| Detector | Faults caught | Precision | Recall | F1 | False alarms / cell / day |
|---|---|---|---|---|---|
| Rolling z-score | 64/75 | 0.29 ± 0.03 | 0.86 ± 0.11 | **0.43 ± 0.04** | 0.37 |
| Isolation Forest + time of day | 64/75 | 0.26 ± 0.06 | 0.84 ± 0.10 | 0.39 ± 0.07 | 5.51 |
| Autoencoder | 31/75 | 0.24 ± 0.06 | 0.42 ± 0.09 | 0.30 ± 0.05 | 0.30 |
| Isolation Forest | 37/75 | 0.06 ± 0.02 | 0.49 ± 0.09 | 0.11 ± 0.03 | 5.30 |

**SMD: 28 real servers** (197 test anomalies)

| Detector | Anomalies caught | Precision | Recall | F1 | False alarms / server / day |
|---|---|---|---|---|---|
| **Autoencoder** | 123/197 | 0.64 | 0.62 | **0.63** | 2.0 |
| Rolling z-score | 94/197 | 0.30 | 0.48 | 0.37 | 1.3 |
| Isolation Forest | 125/197 | 0.16 | 0.63 | 0.25 | 18.4 |

Full tables, including the chosen settings, day/night split and detection delay:
[results/simulated.md](results/simulated.md), [results/smd.md](results/smd.md).

## Findings

- *The better model depends on the data.* The simple z-score is the best detector on my simulated cells, but on real servers the autoencoder almost doubles its F1 (0.63 vs 0.37). The sleeping-cell fault is a sudden drop, which is exactly what a z-score is best at. As the results show, synthetic benchmarks can be misleading, and testing on real data is what really matters.
- *Isolation Forest needs context.* Without the time of day it reached only 0.11 F1 on the simulated cells. A dead afternoon looks like a normal night, which is why knowing the time is relevant; with it, F1 rises to 0.39.
- *Night faults are hard.* At night there are fewer users, so the drop is small. The z-score caught 17 of 26 night faults and the autoencoder only 2. Isolation Forest with the time of day caught 24, but it raised about 15 times as many false alarms.
- *Catching more does not make the detector more useful.* On the real-server data Isolation Forest caught the most anomalies (125/197), but it also raised a lot of false alarms (about 18 per server per day). The autoencoder caught almost as many (123/197) with far fewer false alarms (about 2 per server per day), which is what made it the best on the SMD benchmark.
- *Settings should be chosen, not guessed.* The best z-score window was 120 minutes on the real servers but 30–60 minutes on the simulated cells. Earlier I picked the window by looking at test results, which is a form of data leakage; now it's chosen on the tune part.

## Limitations

- Normal behaviour and faults are both simulated by me, which makes the simulated results partly circular. That's why a real-server benchmark is included.
- In the simulated data only one type of fault is present (sleeping cells).
- For the simulated data the training data is normal, but the SMD training files are not labelled: the detectors assume the training data is normal, but it may contain anomalies.
- The autoencoder's settings are not tuned.
- The autoencoder's results can differ by about ±0.01 between CPU types.
- Live pipeline:
  - The threshold (6.5) is calibrated on simulated normal data only.
  - The collector keeps history in memory, so a restart loses it.

## Tech stack

Python 3.12 · NumPy, pandas · scikit-learn · PyTorch · gRPC / Protocol Buffers · Prometheus ·
Grafana · Docker Compose · pytest, ruff, mypy (strict) · GitHub Actions

## How it was built

I built CellPulse by planning weekly sprints with Github issues and a project board. Every change went in through a pull request with automatic checks (linting, strict type checking, tests on Python 3.12 and 3.13, and a Docker build).


## Future work

- More fault types, like interference and slow hardware degradation.
- Tune the autoencoder on the tune week, and compare it with an LSTM version.
- Keep the collector's history saved even after the live pipeline restarts.

## License

[MIT](LICENSE)
