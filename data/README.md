# Source data: UCI 447

The complete package already includes the original hydraulic-system archive. No download is required. Leave the file compressed beside the main README: the adapter opens the original ZIP and reads only the needed source rows.

For a source-only checkout, download [Condition monitoring of hydraulic systems](https://archive.ics.uci.edu/dataset/447/condition+monitoring+of+hydraulic+systems) from UCI. Save it at the project root using the filename `condition+monitoring+of+hydraulic+systems.zip`. Run `python scripts/validate.py` before using it. Check the original-archive flag and matrix audit. If the publisher repackages the archive, its SHA-256 can change even when individual TSV files do not. Compare member digests rather than casually changing the baseline.

**Dataset attribution:** Helwig, N., Pignanelli, E. and Schütze, A. (2015) [Condition monitoring of hydraulic systems](https://doi.org/10.24432/C5CW21), UCI Machine Learning Repository. [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Derived work includes statistical summaries, resampled display windows and reconstructed replay offsets. Original samples are unchanged. Retain the credit and licence link when redistributing, and identify any further changes.

The workshop fixture and tag register are a separate fabricated example. Do not combine them with the hydraulic experiment.
