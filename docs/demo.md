# Operation and verification

## Basic operating checks

1. Start the server using the root README. Open http://127.0.0.1:8000 and expand channel selection. Check the five selected signals and the remaining twelve definitions. A chart shows the latest 300 committed samples per channel, individually scaled to the visible range. The time alongside it is the last cycle-relative offset. Channels at different rates therefore cover different durations.
2. Select Direct, cycle 1 and 5×. Start the replay and press Block writes. The producer waits and retries. The direct path has no pending table entries. Stop the replay if needed. A manual stop can leave missing readings because the remaining schedule was never offered.
3. Select Buffered and start again at 5× with batch size 64. Press Pause worker. Compare the accepted, stored and pending counters. Press Restart worker and observe the backlog drain. A fresh replay cannot start with outstanding writes. Use the Block writes action for the equivalent final-write fault.
4. Trigger Duplicate and Bad unit. The former resubmits the first event twice and the latter changes a unit. Review the counters and check the final total. Out of order injects a later source pair in reverse. The original sequence may then encounter the same IDs. History is always sorted by event time.
5. In Run inspection, click Check against source. Check the right run ID and the selected cycle. Save both files. Find PS1 sample 25 in the CSV and compare its value with the 26th field of the first row of PS1.txt. At cycle 1 the value is 163.7 bar. One row is a spot check. The JSON reports the scope and the result for every channel.
6. Switch the benchmark comparison from Original to Repeat and then Full cycles. The four-second benchmark deadline is fixed, while the dashboard allows the full schedule to drain. Compare the restart CSV separately with the short-window numbers. A pending record is recoverable only if the underlying store can still be read.

The demonstration labels its locally injected pauses. A three-second UI fault is intentionally longer than the 750 ms timed fault to make the changes visible. Use a fresh run for latency interpretation because manual injections alter timings.

## API quick reference

| Method | Route | Response or action |
|---|---|---|
| GET | /api/sensors | Channel definitions and defaults |
| GET | /api/latest | Last committed value for each selected channel |
| GET | /api/history/PS1?limit=300 | Latest N ordered measurements, up to 6,000 |
| GET | /api/status or /api/stats | Counts, latencies, mode, configuration and worker state |
| GET | /api/benchmarks | Median statistics from the saved campaign |
| GET | /api/benchmarks/verification or /api/benchmarks/sustained | Repeat or full-cycle medians |
| GET | /api/runs | Recorded run IDs, outcomes and settings |
| GET | /api/runs/{id}/inspection | Source match, integrity, exceptions and control actions |
| GET | /api/runs/{id}/readings.csv | Recorded rows with pending or final state |
| POST | /api/replay/start | Fresh run. Example body below |
| POST | /api/replay/stop | Stop the producer and retain pending work |
| POST | /api/fault/{kind} | database, worker, restart, duplicate, malformed, reverse or clear |

```json
{"mode":"async","cycle":1,"seconds":60,"speed":5,"batch":64,"sensors":["PS1","EPS1","FS1","TS1","VS1"]}
```

## Verification evidence

The test plan checks source parsing first, then field validation, idempotency, rollback, forced termination, REST controls, restart, and independent matching. A malformed record must never enter either table. A failed transfer must keep the original pending rows. A process killed after acknowledgement must recover the recorded IDs. The independent checker must catch deliberately changed values as well as missing rows.

The recorded Pytest execution passed **37 tests**. Five Python 3.12 unittest timing warnings were emitted by the available Pytest 7.2.2 runner. They concern the optional addDuration hook. The full log is in [tests.txt](../results/tests.txt). Test execution used plain assertions with third-party plugin discovery disabled. Local installation paths have been shortened.

An actual Chrome smoke test at 1366 px paused the worker, observed 957 pending entries in a sample, restarted the worker and saw zero pending with a peak of 1,003. One invalid-unit event was rejected and two duplicate injections were recognized. A second check after chart generation verified five traces, twelve benchmark rows, the rendered SVG and a mobile page width of 390 px at a 390 px viewport. [Dashboard capture](dashboard.png).

The updated interface was also exercised in Chrome at 1,380 and 390 px. Both two-second replays matched 424 rows, with all CSV rows checked for run ID and state. The JSON results, file names and three benchmark views were checked. To repeat, use Node.js with Playwright available and run `node tests/browser.cjs` against an idle disposable local instance. B198_URL defaults to http://127.0.0.1:8000/ and CHROME_BIN optionally selects an installed Chrome executable. The test creates two records and changes the active run.

The original 60 timed trials used an independent source manifest. Ten additional trials caused a real abrupt Python process exit using os._exit(17) against fresh disposable databases and checked each acknowledged source key. These tests are separate from physical interruption of the host.

To repeat the supplementary cycle check, complete a fresh buffered replay with cycle 1, the five defaults, 60 seconds and 1× speed. Keep the same server open and run `python -m scripts.full_cycle`. It validates the buffered final table and starts a matched direct cycle with status polling. The output is results/full-cycle.json. The two live runs are descriptive observations outside the paired benchmark.

## Release check on the last source cycle

A clean extraction was tested with the original archive copied alongside the README. A fresh Python 3.14 environment was installed from the runtime requirements and passed pip check. The dataset scan returned 96,314,400 measurements. Its JSON SHA-256 was 70af7992c140de791c61b9321b1012eb40361b1b8a296917f289fd98287621ee, identical to the supplied result. The 37 tests and evidence checks also passed on the extracted source under the research runtime.

The last cycle was used to challenge the adapter at the end of each matrix. To repeat, set the cycle to 2205, select all 17 tags, enter one second and use 1×. Run both paths separately and check the recorded results. Seven 100 Hz signals, two 10 Hz signals and eight 1 Hz signals give 700 + 20 + 8 = 728 records. Both recorded inspections returned Matched for 728 of 728 readings across 17 channels. This check covers the first second of the last cycle only. It is separate from the five-channel performance study.
