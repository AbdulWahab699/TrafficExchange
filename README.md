# TrafficMind

M01 provides the Python package, React foundation screen and test runners.
There is no simulation, API, rule loader or live telemetry in this milestone.
The seven documents in docs are unchanged handoff references. The original
checkpoint stays unchanged until separate acceptance and finalization.

## Windows development

Use PowerShell 5.1 from the repository root. The initial reference environment
uses 64-bit Python 3.15, Node 26 and npm 11. Python requires at least 3.11.
The Python lock captures the exact packages for the environment that produced it.
Use the same Python minor version and Windows architecture when reproducing it.

For a fresh checkout with Python on PATH, restore the environments with

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r backend\requirements.lock
Set-Location frontend
npm.cmd ci --include=dev --no-audit --no-fund
Set-Location ..
```

Run backend checks from backend using the isolated interpreter.

```powershell
Set-Location backend
..\.venv\Scripts\python.exe -m pip check
..\.venv\Scripts\python.exe -m pytest -q
..\.venv\Scripts\python.exe -m ruff check app tests
..\.venv\Scripts\python.exe -m ruff format --check app tests
..\.venv\Scripts\python.exe -m mypy app tests
Set-Location ..
```

Run frontend checks from frontend.

```powershell
Set-Location frontend
npm.cmd run typecheck
npm.cmd run lint
npm.cmd run format:check
npm.cmd run test
npm.cmd run build
Set-Location ..
```

For a manual preview run `npm.cmd run dev` inside frontend. Stop with Ctrl+C.
The installer leaves no preview process running. Local verification reports,
virtual environments, caches and generated output are ignored by Git.
Review the installation report before accepting a milestone.
