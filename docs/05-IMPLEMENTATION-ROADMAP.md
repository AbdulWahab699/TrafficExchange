# TrafficMind | Milestones

One module per authorization. The first runnable reasoning test belongs to M03. Day targets are provisional.

| Day | ID | Deliverable | Minimum evidence for acceptance |
|---|---|---|---|
| 1 | M00 | Read-only inventory and specification review | Actual environment report, verified source inventory, discrepancy list, agreed constraints and recorded decisions |
| 1 | M01 | Foundation | Preserve existing files. Verify toolchain, isolated Python environment, frontend build and test runners. |
| 1 | M02 | Knowledge base and blackboard | Load 410 records. Test CRUD, invalid writes, atomic persistence, stale revision, scoped snapshots and provenance. |
| 1 | M03 | Inference and explanation | Run section 6 of 04 as a headless fixture. Test chaining, deterministic conflicts, missing values, termination and removal of stale facts. |
| 2 | M04 | Traffic simulator | Four junctions. Seeded routes, fixed phases, blocked exit and red light tests. No overlaps. |
| 2 | M05 | Adaptive control | Exercise all four modules. Test incident lifecycle, two ambulances, pending vs granted, fairness, recovery and coverage gaps. |
| 2 | M06 | FastAPI and WebSocket | Commands, snapshots, reconnect, revision conflicts, traces, pause and reset pass integration tests. |
| 2–3 | M07 | Command Center | Preserve existing page 1 UI. Show real telemetry, controls, map and live reasoning links. |
| 3 | M08 | Knowledge Base UI | Page 2. Filter, add, edit, toggle and delete a temporary rule. Replay threshold edit after reload and restore original. |
| 3 | M09 | AI Inspector | Page 3. Same junction and cycle across panels. Inspect actual rule operands and historical snapshots. |
| 3 | M10 | Release rehearsal | Run regression tests, offline launch, laptop layout check, 15-minute simulation and viva demonstration. Record remaining limitations. |

## M00 checklist

- Compare the PDF, guide, seed arrays and actual local inventory. Identify any existing frontend before scaffolding.
- Trace every input to a sensor or producer, and every output to a consumer. Check ranges, nulls, conflicting writes, cyclic derivations, duplicate conditions and unreachable combinations. Separate static checks from simulation evidence.
- Resolve whether an emergency with a green already active is an extension or a pending clearance request. Define the state transitions shown on page 3.
- Verify the rule-count convention with the course rubric if available. There are 42 individually specified rules and 368 decision-table rows.
- Specify a safe fresh project root or an existing root to preserve. Offer one read-only environment check. Wait for real output and acceptance.
- Cut decorative assets and optional charts first if behind schedule. Keep the essential expert system gates.
