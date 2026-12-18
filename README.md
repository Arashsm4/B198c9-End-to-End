# B198 – Industrial sensor data processing

data-set link to download:    https://www.transfernow.net/dl/20261218xFa7xuC0

**Design and Performance Evaluation of a Fault-Tolerant Real-Time Industrial Sensor Data Processing System**

The main question behind the project is simple. If the software says that a pressure reading has been accepted, can that reading actually be found after an interruption? A nice-looking dashboard is useful, but it does not help much if the important measurement has disappeared somewhere between the sensor and the database.

This is a local application for replaying and inspecting actual hydraulic test-rig measurements. Two approaches use the same source, validation rules and database settings:

- **Direct:** Validate the reading, write it directly into the final table and acknowledge it after the commit.
- **Buffered:** Commit the reading into a persistent pending table, acknowledge it and let the worker transfer it to the final table in batches.

The idea is to compare the two paths under normal operation, higher load and controlled software interruptions. The objective is not to declare that one approach is always better. The actual result depends on what is more important for the application: immediate visibility, continuity of accepted data, or complete records for later inspection.

## Get it running

Open [START-HERE.html](START-HERE.html) for the short installation page or read the [installation instructions](INSTALLATION.md) for the research environment and other platforms.

For a fresh **64-bit Windows installation with CPython 3.14**:

1. Extract the outer project ZIP to a writable folder.
2. Keep the inner `condition+monitoring+of+hydraulic+systems.zip` beside this README. Do not unzip it. The adapter will read it directly; there is no need to make the hard drive cry.
3. Double-click `Setup-Windows.cmd` once. The included wheels install offline.
4. Double-click `Start-B198.cmd`. Keep the console open and go to [http://127.0.0.1:8000/](http://127.0.0.1:8000/).

Use Ctrl+C in the console when finished. Do not start a second server because the first one looked lonely.

The bundled dashboard installation is for Python 3.14 x64 on Windows. The recorded research runs used Python 3.12.16 and Pydantic 2.14.3. Keep the research environment in a separate extraction or virtual environment, as explained in the installation instructions.

## First check: 424 readings

Select cycle 1, duration 2 seconds, 1× speed, the five default channels and batch size 64. Run each mode separately. Under **Run inspection**, select the finished run and check it against the source. The expected scope is 424 readings.

If it matches, good. If it does not, the interesting part has just started. Look at the exceptions in the JSON record instead of assuming the count is close enough. The selected run's readings can also be exported as CSV. In that CSV, sample `1:PS1:25` should be 163.70 bar at 250 ms.

Manual fault controls are available for the demonstration. The display shows acceptance, pending rows, final storage and latency separately. A stopped schedule may leave absent readings; the status is not the same as a fully matched inspection.

## Project structure

| Folder | Purpose |
| --- | --- |
| `app/` | Source adapters, measurement validation, processing, database, HTTP API and inspection |
| `frontend/` | Local monitoring dashboard and recorded comparison |
| `benchmarks/` | Paired performance trials, restart and contention experiments |
| `scripts/` | Dataset audit, evidence checks, workshop import and full-cycle checks |
| `tests/` | Functional, recovery, dataset and browser tests |
| `data/` | Dataset retrieval and a small fabricated workshop-log fixture |
| `results/` | Original recorded measurements, summaries, environment details and test evidence |
| `docs/` | Requirements, architecture, methodology, data audit, results and operation |

There are no external database servers or cloud services required by the application. The local API accepts loopback requests only. Runtime databases and JSON records are placed in `runtime/`; they are not source files. Keep them private.

## Run the research

Use the Python 3.12 research environment and run the following from the project root:

```powershell
python scripts/validate.py
python -m pytest -v
python -m scripts.verify_evidence
python -m benchmarks.run --reps 5 --out results/new-run
python -m benchmarks.run --full --reps 5 --out results/new-full
```

The two benchmark commands take about four minutes each, plus overhead. The source audit can also take a while because it really checks the data. Use a fresh output directory for new trials and an otherwise idle machine. `python -m benchmarks.restart` rewrites the restart CSV, so run it in a separate extraction if retaining the supplied evidence.

The live dashboard does not use a fixed four-second benchmark deadline. The three stored campaigns are displayed separately: baseline, verification repeat and full-cycle replay. Do not mix the results simply to get a nicer number.

See the [experimental method](docs/method.md) for timing definitions and the [findings](docs/results.md) for the original measured comparison.

## Workshop log import

A separate CSV importer uses the same event validation and storage. It is an offline log-review tool, not a PLC controller.

```powershell
python -m scripts.import_log data/workshop-tags.json data/fixture.csv runtime/training-01
```

This small fixture is fabricated, not factory evidence. Its expected exit code is 2 (Review), because 115 readings are intentionally missing. A fresh destination is required for every import. See [the workshop input contract](docs/workshop.md).

## Technical documentation

- [Requirements and verification matrix](docs/requirements.md)
- [Project scope and research question](docs/proposal.md)
- [System design and database](docs/architecture.md)
- [Dataset structure and audit](docs/dataset.md)
- [Experimental method](docs/method.md)
- [Results and limitations](docs/results.md)
- [Operation, tests and API](docs/demo.md)
- [Source dataset and licence](data/README.md)
- [Package checksums](SHA256SUMS.txt)

Source comments and documentation are intended to explain the engineering decisions; the existing benchmark data and test evidence remain separate from any new runs. The software is a prototype for local acquisition and inspection, not a safety system or guaranteed hard real-time controller.

There is no repository remote configured in the supplied package. The ZIP, offline wheels, virtual environment and runtime databases are excluded by `.gitignore` from source control. The formal report is a separate submission.

The hydraulic dataset is credited to Helwig, Pignanelli and Schütze (2015), [UCI Machine Learning Repository](https://doi.org/10.24432/C5CW21), licensed under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). The original measurements are unchanged. See [LICENSE](LICENSE).
