# Installation and operation

There are two setups: one for running the dashboard, and one for reproducing the research. Please keep them separate. Mixing incompatible Python versions is not a new experimental scenario.

## A. Windows x64, offline dashboard (recommended for normal use)

**Prerequisite:** standard 64-bit CPython 3.14 on Windows x86-64. Python itself is not included. The 14 original dependency wheels are provided in `offline/win64-py314/`.

1. Extract the outer package somewhere writable (for example `Documents\B198`). Open the inner B198 directory containing `Setup-Windows.cmd` and `README.md`.
2. Leave `condition+monitoring+of+hydraulic+systems.zip` compressed, with its original name at the project root.
3. Run **Setup-Windows.cmd** once. It creates `.venv`, installs the runtime packages from the included wheels without accessing PyPI, runs the dependency check and verifies the recorded evidence.
4. When setup succeeds, close that window and run **Start-B198.cmd**.
5. Open [http://127.0.0.1:8000/](http://127.0.0.1:8000/). Keep the console running while using the application. Ctrl+C stops it.

If setup reports that `.venv` already exists, it has deliberately left that environment untouched. If it belongs to a working dashboard installation, go directly to the launcher. Otherwise, make a clean extraction. The script does not magically repair an unrelated virtual environment.

## B. Research and development environment

Use Python 3.12 for reproducing the recorded benchmark configuration. This option needs the dependencies to be available for installation, including Pytest. The offline Windows 3.14 runtime bundle is not a full research environment.

From a new extraction on Windows (PowerShell):

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe scripts/validate.py
.\.venv\Scripts\python.exe -m pytest -v
.\.venv\Scripts\python.exe -m scripts.verify_evidence
.\.venv\Scripts\python.exe -m uvicorn app.api.main:app --host 127.0.0.1 --port 8000
```

On Linux or macOS with Python 3.12 installed:

```bash
python3.12 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python scripts/validate.py
.venv/bin/python -m pytest -v
.venv/bin/python -m scripts.verify_evidence
.venv/bin/python -m uvicorn app.api.main:app --host 127.0.0.1 --port 8000
```

If using a source-only checkout, obtain the source archive following [data/README.md](data/README.md). Do not alter the published measurements or the expected hash. The full dataset audit scans all sensor matrices and writes `results/dataset.json` and `docs/dataset.md`; preserve those recorded files separately if comparing a new audit.

For a manual Python 3.14 dashboard-only installation, use `requirements-runtime.txt` instead of `requirements.txt`. On Windows use the bundled setup where possible.

## C. Check that the application is working

| Setting | Initial check |
| --- | --- |
| Cycle | 1 |
| Time interval | 2 seconds |
| Speed | 1× |
| Channels | Default five |
| Batch size | 64 |
| Write path | Direct, then Buffered in separate runs |
| Expected source readings | 424 per run |

When a run is finished, select it under **Run inspection**, click **Check against source**, and inspect the result. A normal completed run is expected to contain 424 matched readings with zero pending and zero missing. Even a perfectly green graph is not a substitute for checking the actual records.

For benchmark commands read the main README and [experimental method](docs/method.md).

## D. If something goes wrong

- **Python not found:** install the correct Python interpreter for the chosen setup and check that `py -3.14` or `py -3.12` works, as applicable.
- **Dataset not found:** check its exact filename and location. The program opens the inner ZIP; it is not looking for a directory of extracted TXT files.
- **Offline install fails:** confirm the interpreter is CPython 3.14 x64 on Windows x86-64. The bundled wheels are not suitable for another operating system or interpreter ABI.
- **Port 8000 already in use:** close the previous local server before retrying. Keep only one server for a runtime directory.
- **Pending rows remain:** wait for the worker to finish; a new replay is blocked while pending rows remain. If the worker was paused, clear the fault or restart the worker using the local controls.
- **Review instead of Matched:** inspect the scope and exception IDs, especially after intentionally stopping the producer. Do not delete the database just because the result is inconvenient.

The local server retains individual run databases. Reopening the application reopens the most recent run and drains pending measurements in buffered mode. It does not replay the unoffered future schedule. In-memory timing counters are reset at application restart.

## E. Optional browser verification

With Node.js, Playwright and a compatible browser available separately, run `node tests/browser.cjs` against an idle disposable local instance. This creates two replay records, checks the exports and confirms the mobile layout. `CHROME_BIN` can select an installed Chrome executable.

The supplied `results/` files are original evidence. Use new output folders for any additional campaigns, and never overwrite an old result merely to make the comparison look better.
