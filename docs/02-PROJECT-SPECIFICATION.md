# TrafficMind | Requirements and screen contracts

## 1. Project decisions

**Goal.** Show how observed facts lead to decisions through a Python forward-chaining expert system. A professor should be able to introduce a scenario, watch the consequences, inspect the winning rule, change its condition and replay the scenario.

| Requirement | Fulfillment and evidence |
|---|---|
| At least 400 rules, maximum target 420 | Start with 410 stored productions. Show total, enabled and per-module counts separately. Demonstrate a rule change. |
| Rule entry | Visual IF / THEN editor with validated writes and reload after restart |
| Knowledge base | Four local JSON arrays plus a version number. Python owns all writes. |
| Inference | Custom Python matcher, agenda, chaining, competing actions and termination |
| Blackboard | Shared per-tick facts with scope, source, timestamp and provenance |
| User interface | Command Center, Knowledge Base, AI Inspector |
| Explainability | Show evaluated values, winning and deferred proposals, controller feedback and cycle history |

**Stack.** Python 3.11+ with FastAPI, Uvicorn, Pydantic and pytest. React, TypeScript, Vite, Tailwind, PixiJS and Lucide on the client. Use the existing frontend toolchain if supplied. Serve locally with one Python worker. Bundle assets and fonts locally before presenting. No accounts, cloud services, ML, LLM API, database server, real sensors or internet dependency during the demo.

**Scope.** Four connected junctions, cars and ambulances, fixed routes, adaptive signals, partial/full incidents, recovery, fixed-time baseline. No free-form pathfinding, complex lane changes, pedestrians, weather, 3D, extra dashboards or backward chaining. Keep the optional comparison inside Command Center. Prioritize reasoning correctness over decorative work.

## 3. UI handoff from the supplied PDF

| Page | Preserve | Bind to live data |
|---|---|---|
| 1 · Command Center | Black canvas, white floating navigation, orange active outlines, rounded map cutouts, park in center, water southwest, hospital east. Match the simplified top-down map in the PDF. | Clock, AI toggle, selected junction, four cards, activity, five metrics, pause/reset, 0.5/1/2/4×, demand slider, ambulance, create and clear incident, fullscreen |
| 2 · Knowledge Base | Category pills, search, priority and enabled filters, nine visible rows, active peach row, right editor with IF, THEN and preview | 410 records initially, 46 pages at nine per page. Filter before pagination. Add/edit/delete with confirmation, toggles, condition/action rows, AND/OR, validation and Save. |
| 3 · AI Inspector | Decision tile, blackboard, agenda, selected-rule details, six-step trace, cycle navigation | Bind every panel to the same run, cycle and junction. Historical rule details must survive edits. Resume returns to latest. |

**Resolve mockup ambiguities.** A junction card shows total waiting across approaches. The Inspector shows a single approach, so 24 waiting across I-02 and a queue of 16 on its eastbound approach can coexist. Use one canonical congestion value per approach and label junction summaries separately. Display EW or NS for a phase, EB/WB/NB/SB for a vehicle direction. A selected request is distinct from a granted green. Use “selected” for a winning proposal and “fired” for a rule that already wrote a fact. The R138 toggle is off in the illustration. Ship it enabled as an advisory rule and demonstrate disabling it. Physical timing guards always stay active.

**Interaction.** Selecting a marker updates its sidebar card. View reasoning opens the matching cycle. Clicking an agenda row opens actual operands and results. Pausing the Inspector freezes its viewed cycle only. Global Pause stops simulation time. Historical browsing never rewinds the world. Show disconnected state on failure. No invented telemetry.


## Source inventory

The PDF provides visual references only. Inspect frontend code separately if available. The handoff includes four starting arrays under backend/knowledge. Keep this copy separate from any live project until M01 is authorized.

| Module | IDs | Initial count |
|---|---|---:|
| Traffic analysis | R001–R100 | 100 |
| Signal management | R101–R240 | 140 |
| Emergency management | R241–R330 | 90 |
| Incident management | R331–R410 | 80 |

The intended starting total is 410. Preserve the range of 400–420 meaningful rules. Verify academic acceptance of decision tables in M00. A valid JSON record does not establish reachability or a correct policy.
## 8. Verification and presentation

| Test | Required evidence |
|---|---|
| Seed integrity | 410 unique IDs, 100/140/90/80 counts, valid fact and action registry, no duplicate logical pairs |
| Rule coverage | One positive and one failing boundary fixture per production. Record separately whether real simulation states can reach it. Review gaps and revise unnecessary cells. |
| Dynamic chaining | R241 → R267 with fresh facts. Remove ambulance, verify stale priority disappears. |
| Signal safety | No conflicting greens, no entry on red, closure or full exit, no vehicle overlap. Exercise at 4×. |
| Fairness | Uneven queues, extended red, competing emergencies, no indefinite starvation under finite eligible demand |
| Incident lifecycle | Partial metering, full closure, alternate unavailable, clearance, recovery expiry |
| Persistence | Edit, disable, restart, reload, invalid input, duplicate IDs, stale revision and deletion |
| UI consistency | All three pages agree on cycle, intersection and rule revision. History stays unchanged after edits. |
| Reliability | Pause, resume, reset, reconnect, repeated commands, offline startup, 15-minute loaded run |
| Baseline | Same seed and duration. Record throughput, waits, queues and remaining demand for each mode. |

**Presentation order.** Start with fixed-time signals. Increase demand. Enable AI. Spawn the ambulance. Pause at I-02. Open View reasoning. Explain the trace. Edit R267 and replay. Restore the seed threshold. Block and clear a road. End with measured results and limitations.

**Coding assistant handoff.** Inspect current files first. Treat the PDF as visual authority. Preserve working UI and unrelated changes. Implement one vertical slice at a time. Keep decisions in Python and facts inspectable. Report files changed, commands run, actual results, failures and next step. Never claim the 410 records prove 410 reachable scenarios. Start with the section 6 fixture and the exporter below.
