# TrafficMind

TrafficMind is a classroom expert system for four connected intersections.
Python simulates traffic and evaluates rules. React and PixiJS render the
Command Center, Knowledge Base and AI Inspector.

## Launch on Windows

On a configured machine, double-click `Start-TrafficMind.cmd`. The server
opens http://127.0.0.1:8000 in your browser. Press Play to start and Ctrl+C
in the server window to stop. Run only one instance.

For a fresh checkout, restore both environments as shown below. Then run
these commands from the project root before using the launcher.

```powershell
Push-Location backend
try {
    & ..\.venv\Scripts\python.exe -m tools.initialize_knowledge
    if ($LASTEXITCODE) { throw 'Knowledge initialization failed' }
} finally { Pop-Location }
Push-Location frontend
try {
    npm.cmd run build
    if ($LASTEXITCODE) { throw 'Frontend build failed' }
} finally { Pop-Location }
.\Start-TrafficMind.cmd
```

Rebuild after frontend edits. Saved rule changes survive reset. Keep the
ignored runtime directory backed up separately.

## Demonstration

Select a junction and spawn an ambulance. View reasoning opens a captured
cycle. Inspect the winning proposal, the operand values and controller
feedback. Freezing the Inspector leaves the simulation clock running.
The Knowledge Base editor publishes a new revision on save.

See docs/07-PROJECT-STATE.md for the M10 measurements, limits and evidence
locations. The external M10 rehearsal script and machine-specific verification
outputs are separate from the application source.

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
..\.venv\Scripts\python.exe -m ruff check app tests tools
..\.venv\Scripts\python.exe -m ruff format --check app tests tools
..\.venv\Scripts\python.exe -m mypy app tests tools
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

Local reports, virtual environments, caches and generated builds are ignored.

## M02 knowledge and working memory

The four tracked arrays in backend/knowledge are the corrected starting catalog.
The Windows installer checks both external M00 collections before and after delivery.
It creates revision 1 in backend/runtime/knowledge, which Git ignores. The installer
requires the clean M01 baseline. Keep the Downloads originals for verification.

From backend, use the project interpreter for these repeatable checks.

```powershell
..\.venv\Scripts\python.exe -m tools.audit_knowledge
..\.venv\Scripts\python.exe -m pytest -q
..\.venv\Scripts\python.exe -m ruff check app tests tools
..\.venv\Scripts\python.exe -m ruff format --check app tests tools
..\.venv\Scripts\python.exe -m mypy app tests tools
```

On a separate fresh checkout, run
`..\.venv\Scripts\python.exe -m tools.initialize_knowledge` from backend to
initialize an empty store or verify an existing one. A missing pointer with
existing revision data requires review. Preserve the entire runtime directory
if an operation fails. Never silently reseed an existing store.

### Policy and evidence

- R102 through R106 use incoming traffic when the stopped queue is zero.
- Eleven infeasible credit cells now split eleven feasible regions at
  receiving-capacity boundaries. The upper branch gains one point. The
  corrected credit table has 25 disjoint regions. It is no longer a 5 by 5 grid.
- R336, R337 and R343 use two seconds of metering. One second is the proposed
  ordinary headway for later physical implementation.
- The audit records one local static input example per production. Some
  examples contain derived inputs. They do not demonstrate a runnable chain,
  controller action or reachable physical scenario. Instructor acceptance of
  decision-table counting and separate TrafficMind.md reconciliation remain open.

### Interfaces

Use KnowledgeService(Store()) for list_rules, get, snapshot, validate, create,
update, toggle and confirmed delete. Pass the current integer revision with every
mutation. Validation returns a hypothetical snapshot without writing. Pin a
returned immutable snapshot for a whole cycle. Use its actual revision since
a failed publication may leave a gap. IDs never reuse a published deletion.
Warnings distinguish enabled count from the 400 to 420 stored-rule limits.

One Python worker owns writes. Its process-wide lock serializes store publication
and rechecks the revision. Do not run multiple writer processes. Each candidate
has four synced JSON files, module hashes and a manifest. CURRENT.json is
replaced only after reloading the candidate. Old and abandoned directories
remain for diagnosis. Back up the runtime directory separately. No guarantee
of universal power-loss durability is made.

One Blackboard instance covers one run, cycle, junction and approach. Supply
one immutable Revision, a Scope and observed measurements. Missing observations
stay unknown. Band values are derived on insertion. Use write to record already
authorized evidence with supporting Fact objects from the same instance, view
for a snapshot, and freeze to seal the cycle. The inference engine matches and arbitrates proposals. The simulator applies
physical timing constraints and reports execution feedback.
