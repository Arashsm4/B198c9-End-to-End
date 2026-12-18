# Offline log import

The system should not need a complete redesign just because temperature and humidity come from a different workshop. This offline importer reuses the event validator and durable tables for fixed-rate CSV logs. The supplied TT-101 and RH-101 training example is fabricated; it is not hydraulic rig data or evidence of a tested production line.

## Field contract

| Field | Requirement |
|---|---|
| cycle | An integer from 1 through 2,205. This version retains the research schema. |
| tag | A tag defined in the job's JSON file. Use letters first, followed by letters, digits, underscores or hyphens. |
| sample | A zero-based integer for this channel in this cycle. |
| offset_ms | A within-cycle integer in [0, 60,000). The product of offset and frequency must equal sample × 1,000. |
| unit | The declared unit, including capitalization. No automatic conversion. |
| value | A finite numeric value. Do not use a blank to indicate zero. |

Use UTF-8 CSV and the exact headers in data/fixture.csv. Supply a JSON entry per tag with quantity, unit and hz. Only positive integer rates dividing 1,000 are accepted. A complete log requires all expected samples for each configured tag in every observed 60-second cycle. Entirely absent cycles are undetectable without a separate production schedule. CSV imports are memory-resident and intended for bounded logs.

## What to check

Run `python -m scripts.import_log data/workshop-tags.json data/fixture.csv runtime/training-01`. The sample includes a repeated TT-101 record and an out-of-order arrival. Five distinct rows are stored from six inputs. There are 120 expected samples across two one-hertz channels. The 115 omissions produce Review even though all supplied unique values match. A record can be perfectly correct and still be incomplete. The database and inspection.json remain available. A reused destination is refused. Invalid input fails before creating a job. A storage error can leave a partial directory for investigation. The output code is 0 for a matched scope, 2 for a review result and a nonzero error for a failed import.

The default mode commits pending records then drains batches inline. Use --mode sync to store directly. This utility exercises the same durability contract but does not benchmark concurrent acquisition. Keep the ingestion path read-only with respect to plant machinery. A future adapter can read an exported PLC log and publish a reviewed summary to a management application. Before taking a field deployment decision, establish a site tag register, instrument ranges, calibration references, clock synchronization, job identifiers, retention rules and the expected cycle schedule.
