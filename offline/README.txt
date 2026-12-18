Offline dashboard setup — Windows x64 / standard CPython 3.14

These 14 original wheels are included so the local dashboard can be installed without an internet connection. Python itself is a prerequisite. Run Setup-Windows.cmd from the root so the correct wheel directory is used.

Do not attempt to install these wheels on a different interpreter or platform and hope for the best. This is the runtime bundle, not the research/test setup. Python 3.12, Pytest, Node.js, Playwright and a browser are separate development prerequisites as applicable.

Each wheel includes its own third-party licence in its .dist-info directory. Package versions are part of the filenames. Keep the wheel files and licences intact and leave the offline directory out of the source repository.
