# Software requirements and verification

For this project, the first priority is to know exactly what was accepted and what was finally stored. The application must make a direct-versus-buffered comparison possible on a local workstation, without requiring the actual hydraulic equipment. The operator must be able to check the original measurement rather than trusting a graph or a row count. The following requirements define what is meant by a working system and what evidence supports each check.

| ID | Acceptance condition | Implementation | Verification |
|---|---|---|---|
| F01 | Inspect all 20 archive entries and identify wrong widths, invalid numbers and out-of-domain labels. | `scripts/validate.py` | Dataset tests, `results/dataset.json` |
| F02 | Decode any selection of the 17 channels using the cycle-relative time grid. | `app/adapters/hydraulic.py` | `test_decode`, `test_schedule` |
| F03 | Verify instrument identity, type, engineering unit and time before storage. | `app/schemas/event.py` | `test_bad_event` |
| F04 | Acknowledge a direct write only after its final commit. | `app/storage/sqlite.py`, `app/processing/engine.py` | Direct and outage tests |
| F05 | Commit pending data before ACK and promote batches atomically. | `Engine.drain` | Rollback and process-exit tests |
| F06 | Recognise an exact duplicate and reject conflicting values for the same ID. | `sqlite.insert` | Outage and duplicate tests |
| F07 | Offer 1×, 5× and 10× replay with stop control. | Replay service and API | Schedule/API tests, `runs.csv` |
| F08 | Show final measurements ordered by source time and report worker state, latency and counts. | Frontend and API | API and desktop/mobile smoke tests |
| F09 | Inject controlled local faults and restart the worker or app. | Session, engine, restart experiment | API, end-to-end recovery, `restart.csv` |
| F10 | Compare the stored values with an independently decoded source manifest. | `benchmarks/run.py` | Manifest and mismatch tests |
| F11 | Inspect a recorded run and retain its operator actions and exportable rows. | Inspection service and records API | Inspection tests and browser check |
| F12 | Import a fixed-rate workshop CSV with declared instrument units. | Workshop adapter and importer | Workshop tests |
| F13 | Keep baseline, repeat and full-cycle campaigns separately visible. | Benchmark API and dashboard | Recorded-series and browser checks |
| N01 | One final row per source key within each run. | SQLite primary and unique keys | Duplicate tests, `stored_duplicates` in trial CSV |
| N02 | Recover the externally recorded ACK set after the tested process exit. | Engine, WAL database | Process-death test and restart CSV |
| N03 | Operate without external services and deny remote requests. | Local server, API middleware and assets | API and browser tests |
| N04 | Expose measured throughput, tail delays, completeness, CPU and RSS. | Benchmark driver | Raw runs, medians and environment records |
| N05 | Retain source identity and repeatable experiment settings. | Validator, paired trial configuration | Hash and five paired repetitions |
| N06 | Account for outstanding accepted IDs after reopening the same database. | Benchmark and evidence verifier | Verification and sustained trial CSVs |

No contractual hard real-time deadline is claimed. The cutoff is an experimental measurement condition. If an event has been acknowledged but is still pending at the cutoff, it must be reported as such, even when it is later recovered. Counting it as finished because it will *probably* be finished is not an acceptance criterion.

The project does not control machinery, operate safety systems, validate physical calibration, or train a fault-prediction model.
