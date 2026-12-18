# Project scope and research question

An operator reviewing an abnormal hydraulic cycle needs a complete record of the readings around the incident. If a database stops accepting writes, the acquisition service can either delay confirmation until each reading reaches the database or acknowledge readings after saving them to a separate durable buffer. The second design can keep acquisition running during some outages. It also adds a write, a recovery procedure and a delay before readings become visible. The engineering decision is whether the additional complexity is justified by measurable improvements in continuity.

**Research question**  How does an asynchronous data processing architecture with persistent buffering compare with a conventional synchronous architecture in terms of throughput, latency, data integrity, scalability and recovery after software failures?

The primary criterion will be the number of acknowledged measurements that cannot be recovered correctly. The comparison will then examine the time required to make each acknowledged event available to the operator. A fast receipt with a long delay before the final commit would have different implications for live monitoring and for an archive used after an incident.

**Data validation.** The original archive, widths, numeric values and profile-label domains have been checked. The detailed output is in [dataset.md](dataset.md) and the original audit JSON. Numeric validity does not establish physical calibration.

# Experimental protocol

Each paired comparison uses the same recorded cycle for both paths. At normal speed the five channels offer 212 events per second on average. At 5× and 10× the scheduled loads rise to 1,060 and 2,120 events per second. Events with identical offsets will retain a fixed order. The producer will record the scheduled release time separately from the time of the first validation attempt. This preserves evidence of delays if the consumer falls behind.

For each speed, five paired repetitions are performed. Each pair uses the same source interval, retry schedule, batch settings where applicable, observation period and recovery allowance. Each repetition starts with fresh storage. The order of the two architectures alternates between pairs. A direct, independent scan of source values supplies the expected identifiers, units, offsets and measurements. Counting rows alone would miss substitutions and corruption.

The direct path acknowledges only after the final transaction commits. The buffered path acknowledges after the pending record commits in the same SQLite WAL database. The worker promotes a batch to the final table and deletes its pending copies in one atomic transaction. Failed promotion rolls back both steps. An existing identifier with different content must be flagged as a conflict. Both paths will use WAL and FULL synchronization (SQLite, n.d.a, n.d.b).

Comparisons will separate offered attempts, accepted unique events, committed unique events and rejected payloads. For expected events E, acknowledgements A and correctly matched final records C, completeness is |E ∩ C| / |E|. The number of acknowledged but unrecovered events is |A ∖ C|. Both measures will be recorded at a fixed deadline. Missing events will remain visible even when latency summaries include successful commits only.

The proposed primary database outage blocks writes to the final store in software. Worker suspension applies only to the buffered design, so the direct path will serve as an uninterrupted control in that scenario. A separate restart test interrupts the process after acknowledgement and before the worker drains the queue. These tests cannot establish resistance to disk loss or physical power failure. Any observed difference between designs also includes the effect of batching.

# Source register

Helwig, N., Pignanelli, E. and Schütze, A. (2015a) ‘Condition monitoring of a complex hydraulic system using multivariate statistics’, 2015 IEEE International Instrumentation and Measurement Technology Conference, Pisa, pp. 210–215. [doi:10.1109/I2MTC.2015.7151267](https://doi.org/10.1109/I2MTC.2015.7151267).

Helwig, N., Pignanelli, E. and Schütze, A. (2015b) Condition monitoring of hydraulic systems [dataset]. UCI Machine Learning Repository. [doi:10.24432/C5CW21](https://doi.org/10.24432/C5CW21). [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Retain attribution, identify transformations and link the licence when sharing derived measurements.

SQLite (n.d.a) [PRAGMA synchronous](https://www.sqlite.org/pragma.html#pragma_synchronous). Accessed 15 December 2026.
