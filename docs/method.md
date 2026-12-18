# Experimental method and data dictionary

## Workload

The comparison has to be fair before it can mean anything. Each pair uses the same source cycle (1 through 5) in both paths, giving 60 trials across six scenarios. The first path alternates by scenario and repetition, and every trial starts with an empty database. The first 2, 10 or 20 seconds of a cycle are scheduled for normal, 5× and 10× playback respectively. The two-second input phase is followed by two seconds for retries and draining. The same producer and 5 ms retry delay apply to both paths. The queue is a WAL-backed pending table. The worker polls approximately every 10 ms and yields for 1 ms after a full 64-row batch.

The fault cases use 5× speed. A final-write gate or worker pause is active from 500 to 1,250 ms after the scheduled start. The direct path has no worker and serves as the uninterrupted reference for that pair. The duplicate case repeats the first and then every tenth reading at the same due time. Malformed and out-of-order events are separate correctness tests. The timed code excludes ZIP loading, schema creation, external API transport and final verification. The dataset was audited before implementation.

## Measures

| CSV fields | Meaning |
|---|---|
| offered, expected | Scheduled items including intentional duplicates, then unique source events |
| attempts, retries | Producer calls including repeats, then transient failures including worker retries |
| accepted, committed | Unique durable ACKs and unique final commits at or before 4 s |
| committed_load, eps | Final commits by 2 s and that count divided by two seconds |
| window_eps | Final commits by 4 s divided by four seconds, including idle recovery time |
| pending, peak | ACKs awaiting final commit at cutoff and high-water count observed by the engine |
| ack_*, commit_* | Delay from scheduled release to successful pending or final commit in ms. Direct ACK equals final commit. Includes waiting behind earlier writes |
| complete | 100 × exact expected tuples present at the deadline divided by the expected unique count |
| missing, mismatch, unexpected | Absent source IDs, changed payloads and unknown IDs at cutoff |
| unrecovered | ACKed IDs without an exact final tuple at cutoff, including pending records |
| duplicates, stored_duplicates | Duplicate calls recognized and excess final rows respectively |
| recovery_ms | Time after gate release until all earlier due unique events have committed. Zero indicates no outstanding work. Blank means not applicable or unfinished at cutoff |
| backlog_at_restore | Due events missing when the simulated gate opens |
| cpu_percent, rss_mib | Process CPU seconds divided by four seconds × 100 and maximum sampled resident MiB, approximately every 50 ms |
| late_commits | Inserts finishing after cutoff, excluded from timely commit and completeness calculations |

The producer follows the original release targets even when it falls behind. Under saturation it may not attempt the full offered schedule. Offered means demand, not accepted work. Each event's ACK and commit timestamps use the monotonic performance counter immediately after COMMIT returns. Admission retries preserve the original due time. Means and medians are arithmetic and midpoint statistics. Tail quantiles use the nearest rank. Group summaries use the median of five per-run statistics, never pooled events. Survivors alone contribute latency, so completeness must be interpreted alongside tails. Peak, attempts and retry counters can include one transaction in flight at cutoff. Memory is process-wide and may reflect earlier trials. Trials share one Python process and OS cache. A short browser smoke test overlapped part of the workstation campaign, so this is a shared-host measurement. Re-run under isolated conditions for publication.

## Independent verification and restart

The manifest reopens the ZIP, parses each source row independently, and uses a separately transcribed five-channel specification. Every final row is compared by ID, quantity, unit, value, sample, offset, channel and cycle. An integrity check follows each run. In the original campaign the temporary database was discarded after completeness was recorded. Pending at four seconds does not prove permanent loss.

The separate restart experiment creates a child process with a fresh database. Its stdout records ACK IDs after durable writes. The worker is deliberately withheld for buffered trials. The child exits with code 17 without closing the database. The parent compares all reopened rows with the independent manifest after a bounded drain. This proves only the tested process-exit behavior. It does not simulate power interruption, controller failure, corrupt media or a severed sensor connection.

## Repeat and full-cycle checks

Each repeat preserves the deadline result before any additional drain. An ID list records outstanding acknowledgements at the deadline. The writer is allowed to leave its in-flight call, then the pending count is recorded at close. The same file is reopened for a bounded recovery check. This separation prevents a late commit from improving the measured deadline count. See [the repeat rows](../results/verification/runs.csv). A blank recovery time is excluded from a median. For a fault scenario the number of observed recoveries must accompany the time.

The full-cycle series uses a 12-second load and a 10-second recovery allowance. Five source cycles are each run through both paths with the default sensors. Each path is offered 12,720 unique readings per cycle. The complete window is 22 seconds. Events per second in the display uses the load window, while complete percentage uses the deadline. A 100% complete trial can have low load throughput and a high p95 delay.

A further five paired trials in benchmarks/contention.py instrument acquisition of the writer lock under the usual mutex and a ticket policy. Lock wait begins at entry to the lock wrapper. Delays before the thread reaches that wrapper are excluded. The ticket policy is confined to this experiment. Run it in a separate checkout if the supplied contention.csv must be preserved.
