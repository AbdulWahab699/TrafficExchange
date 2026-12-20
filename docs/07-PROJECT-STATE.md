# TrafficMind | Initial checkpoint

- Current phase — awaiting M00 read-only planning authorization.
- Accepted development modules — none.
- Local repository, Git HEAD, environment, dependencies and UI source — unknown.
- Available — three-page visual reference, requirements, proposed architecture, workflow and four starter JSON arrays.
- Verified in handoff preparation — JSON parsing, module totals 100/140/90/80, exact unique IDs R001 through R410. No Windows application run verified.
- Pending — M00 through M10. No authorized source edits or Git actions.
- Open issues — verify academic counting of decision-table cells, actual rule reachability, and availability of existing frontend source.
- Next step — use START-HERE.md in an ordinary chat.

## Append after each accepted milestone

Record scope, decisions, changed paths, baseline, test commands and observed outcomes, unresolved limitations, verified commit evidence and next permitted action. Never infer a future authorization.

## M01 foundation accepted | 19 December 2026

This entry supersedes the initial checkpoint above. The verified baseline was
an unborn main branch with an empty index and 26 untracked paths. The initial
commit ID belongs in the external finalization report after Git verification.

### Scope and decisions

The fresh Windows repository uses a project-local Python environment and
a React foundation screen. The original Downloads references remain intact.
M01 verified all 12 handoff fingerprints twice. The seed arrays remain
outside the repository. The seven reference documents were copied unchanged
before this checkpoint was appended. Both dependency locks are included.

The initial commit covers these paths.

- .editorconfig
- .gitattributes
- .gitignore
- README.md
- backend/app/__init__.py
- backend/pyproject.toml
- backend/requirements.lock
- backend/tests/test_foundation.py
- docs/01-MASTER-INSTRUCTIONS.md
- docs/02-PROJECT-SPECIFICATION.md
- docs/03-VISUAL-REFERENCES.pdf
- docs/04-ARCHITECTURE.md
- docs/05-IMPLEMENTATION-ROADMAP.md
- docs/06-DEVELOPMENT-RULES.md
- docs/07-PROJECT-STATE.md
- frontend/eslint.config.js
- frontend/index.html
- frontend/package-lock.json
- frontend/package.json
- frontend/src/App.test.tsx
- frontend/src/App.tsx
- frontend/src/index.css
- frontend/src/main.tsx
- frontend/src/test/setup.ts
- frontend/tsconfig.json
- frontend/vite.config.ts

### Windows verification

The M01-20261219-173844.log run used PowerShell 5.1.26100.10248,
Python 3.15.0 x64, Node 26.13.1 and npm 11.20.0.

- Backend verification used the isolated interpreter. pip check passed
  and pip freeze matched 30 locked distributions. Both runs of pytest -q
  passed seven tests. Ruff check and format --check on app and tests passed.
  mypy app tests passed with strict checking enabled.
- npm ci installed 240 packages. npm run typecheck, lint, format:check,
  test and build passed. One rendering test passed in each run. Production
  HTML, JavaScript and generated Tailwind CSS were verified.
- No live server or browser review was performed. Some console glyphs
  displayed incorrectly. No application failure was observed.

### Open decisions

M00 flagged 15 unreachable seed rows under the proposed definitions, R337
metering, admission precedence and fixture realism. Rule-count acceptance
by the instructor and reconciliation of the separate TrafficMind.md remain
unconfirmed. Simulation reachability has not been measured.

Verify the local commit and clean Git status from the finalization report.
Wait for explicit authorization before planning M02. No push authorized.

## M02 knowledge base and blackboard accepted | 19 December 2026

The verified parent is d0cac4aec2824752eb6128130781801113daf058 on main.
See the external finalization report for the resulting commit and Git status.

The four modules retain 100, 140, 90 and 80 rules. Thirty records changed
to correct infeasible green and credit cells and partial metering. The new
Python components validate rules, publish immutable revisions under one
worker and preserve scoped fact provenance. Runtime revision 1 is ignored
by Git. All 410 initial rules are enabled.

### Windows evidence

- M02-20261219-180313-605.log recorded 530 passing pytest cases before repair.
  The static knowledge audit produced 410 local input examples.
- M02-R-20261219-181226-756.log reproduced and fixed absent ambulance ETA
  and impossible queue/wait combinations. The joint integrity test and 18
  focused regressions passed. The full suite was not rerun after repair.
- Ruff, mypy, pip check and npm typecheck, lint, formatting, test and build
  passed. The original eight source files and runtime revision were preserved.

Simulation reachability, instructor counting and the separate TrafficMind.md
review remain open. No inference runtime was implemented. Await commit
verification and explicit M03 planning authorization. No push authorized.

### Changed paths

- .gitignore
- README.md
- backend/app/blackboard/__init__.py
- backend/app/blackboard/contracts.py
- backend/app/blackboard/memory.py
- backend/app/blackboard/provenance.py
- backend/app/knowledge/__init__.py
- backend/app/knowledge/audit.py
- backend/app/knowledge/bands.py
- backend/app/knowledge/contracts.py
- backend/app/knowledge/dependencies.py
- backend/app/knowledge/errors.py
- backend/app/knowledge/persistence.py
- backend/app/knowledge/registry.py
- backend/app/knowledge/repository.py
- backend/app/knowledge/service.py
- backend/app/knowledge/validation.py
- backend/knowledge/emergency_management.json
- backend/knowledge/incident_management.json
- backend/knowledge/signal_management.json
- backend/knowledge/traffic_analysis.json
- backend/tests/conftest.py
- backend/tests/test_bands.py
- backend/tests/test_blackboard.py
- backend/tests/test_dependencies.py
- backend/tests/test_fact_registry.py
- backend/tests/test_joint_integrity.py
- backend/tests/test_knowledge_service.py
- backend/tests/test_persistence.py
- backend/tests/test_provenance.py
- backend/tests/test_repository.py
- backend/tests/test_rule_schema.py
- backend/tests/test_rule_validation.py
- backend/tests/test_seed_corrections.py
- backend/tests/test_seed_integrity.py
- backend/tools/audit_knowledge.py
- backend/tools/initialize_knowledge.py
- docs/07-PROJECT-STATE.md

## M03 through M10 | 20 December 2026

This entry supersedes earlier pending-work notes. The preceding verified
commit on main is 4b296ef84583d531561eb25de845d1faa9173c52 (M02).
The finalization report records the resulting commit and tree.

### Delivered scope

- M03 implements forward chaining, arbitration, provenance and captured history.
  The emergency scope repair was verified with two successive ambulances.
- M04 and M05 implement a four-junction simulation, guarded signal timing,
  adaptive control, emergency priority and incident recovery.
- M06 provides local HTTP commands, rule operations and WebSocket snapshots.
- M07 through M09 provide the Command Center, Knowledge Base and AI Inspector.
  Use Start-TrafficMind.cmd with the built frontend.
- M10 adds verification evidence and release documentation. Its external
  PowerShell runner, screenshots, logs and runtime store stay outside Git.

### Windows evidence

The operator supplied M10-20261220-094307-575.log and the corresponding
evidence summary. The SHA-256 of the reported SHA256.txt manifest was
74da93fd27b1cecacaa022b8e5bf6013c0dc7fbf888a742a952e1e9975021319.

- 540 pytest cases passed. Ruff, mypy, pip, frontend checks, tests and
  production build passed. All three isolated browser replays passed.
- 410 positive and 410 negative matcher probes passed. Two seeded replays
  observed 189 rules fired or selected. The other 221 remain unobserved.
- At 90 seconds, fixed control completed 39 of 73 trips with 16.64 s mean
  wait. Adaptive control completed 45 with 17.67 s mean wait. Both completed
  73 by 240 seconds. These results are specific to this demand schedule.
- The 900-second 1x run at 55% demand advanced 899.7 simulated seconds.
  It recorded 1,009 completed, 79 active and 903 pending. No page errors,
  disconnects or snapshot invariant failures were observed during load.
  Mean snapshot rate was 8.59/s and the longest gap was 372 ms.
  Sampled server and harness RSS peaked at 99.3 MiB. Page JS heap peaked
  at 12.2 MiB. Headless animation callbacks averaged 59.95/s.
- Visible fullscreen performance and physically disconnected startup remain
  unverified. Decision-table counting is subject to instructor review.
  This classroom simulation does not establish real-road safety.

### Consolidated changes

The 54 application paths verified in M10 follow. This checkpoint and README.md
are the two documentation updates made during finalization.

- Start-TrafficMind.cmd
- backend/app/api/__init__.py
- backend/app/api/contracts.py
- backend/app/api/runtime.py
- backend/app/api/server.py
- backend/app/api/views.py
- backend/app/blackboard/contracts.py
- backend/app/blackboard/memory.py
- backend/app/blackboard/provenance.py
- backend/app/inference/__init__.py
- backend/app/inference/agenda.py
- backend/app/inference/controller.py
- backend/app/inference/coverage.py
- backend/app/inference/engine.py
- backend/app/inference/matcher.py
- backend/app/inference/trace.py
- backend/app/simulation/__init__.py
- backend/app/simulation/adaptive.py
- backend/app/simulation/network.py
- backend/app/simulation/policy.py
- backend/app/simulation/sensors.py
- backend/app/simulation/signals.py
- backend/app/simulation/world.py
- backend/pyproject.toml
- backend/requirements.lock
- backend/tests/test_adaptive.py
- backend/tests/test_api.py
- backend/tests/test_inference.py
- backend/tests/test_simulation.py
- backend/tools/__init__.py
- backend/tools/audit_inference.py
- backend/tools/command_center.py
- backend/tools/verify_dashboard.py
- backend/tools/verify_inspector.py
- backend/tools/verify_knowledge_ui.py
- frontend/public/fonts/Inter-OFL.txt
- frontend/public/fonts/Inter_400Regular.woff
- frontend/public/fonts/Inter_700Bold.woff
- frontend/public/fonts/SpaceGrotesk-OFL.txt
- frontend/public/fonts/SpaceGrotesk_400Regular.woff
- frontend/public/fonts/SpaceGrotesk_700Bold.woff
- frontend/src/App.test.tsx
- frontend/src/App.tsx
- frontend/src/City.tsx
- frontend/src/Editor.tsx
- frontend/src/Inspector.tsx
- frontend/src/Knowledge.tsx
- frontend/src/facts.json
- frontend/src/index.css
- frontend/src/inspector.css
- frontend/src/knowledge.css
- frontend/src/live.ts
- frontend/src/roads.ts
- frontend/src/rules.ts
