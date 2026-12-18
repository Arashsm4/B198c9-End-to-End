# Reading the evidence

[Baseline summary](../results/summary.json) · [Raw trials](../results/runs.csv) · [Experimental method](method.md)

![Measured comparison](../frontend/comparison.svg)

Of 131,440 scheduled unique events in the timed campaign, 119,077 were acknowledged and 119,018 were finalized within four seconds. The 12,422 missing final records included 59 acknowledged events. No altered final payload, unexpected event ID or duplicated final record was found. All outstanding acknowledgements at the deadline occurred at 10×. Independent forced-exit trials later tested equivalent recovery behavior with new data. They did not recover the original 59 records from the discarded timed databases.

The point is not to crown async as the winner simply because it sounds better. Direct storage offered lower ordinary final latency. The buffered design continued accepting readings when the final writer paused, but no general throughput advantage is established. The comparison combines worker scheduling, queuing, batching, serialized writes and different transaction counts. Refer to [the method](method.md) for denominator and timing definitions.

## What changed when the test was repeated

The [repeat](../results/verification/runs.csv) used the same six scenarios. Of 105,829 accepted readings, 103,612 were final by four seconds. The 2,217 outstanding IDs were preserved for comparison. By database close the queue held 1,814 rows as in-flight transactions had continued. After the same files were reopened and drained, every acknowledged ID was accounted for. The readings that had never been accepted remain outside this recovery claim.

The original median recovery after the write interruption was faster with buffering. The order reversed on the repeat. Recovery was observed within the repeat window in four of five trials for each path. The displayed medians describe only observed recoveries. One favourable recovery result is not enough to make an engineering decision.

All ten [full-cycle runs](../results/sustained/runs.csv) finished with 12,720 matching rows by 22 seconds. The median of the five per-run 95th percentile commit delays was 3.49 seconds for direct writes and 8.03 seconds for buffered writes. For a retrospective inspection the complete record matters. For a display, a correct reading that arrives eight seconds late can still mislead an operator.

The separate [lock experiment](../results/contention.csv) compares two admission policies for the buffered path. Its ten trials are exploratory. They are excluded from the three dashboard series.

## Keeping the evidence separate

Use a fresh output directory with `python -m benchmarks.run --out results/new-run`. The default is results/replication. The original figure is rebuilt from results/summary.json by `python -m benchmarks.charts`. Each saved series has its own environment, raw CSV and medians. Recheck the figures and the written interpretation if the underlying campaign changes.
