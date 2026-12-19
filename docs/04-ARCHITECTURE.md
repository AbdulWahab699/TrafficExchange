# TrafficMind | Proposed architecture for M00 review

Freeze contracts only after review. Appendix A means the four supplied JSON arrays.

## 4. Simulation and state ownership

Python is authoritative for movement, time, rules, results and statistics. React sends commands and interpolates snapshots. Use a fixed 50 ms simulation step, ordinary reasoning every 250 simulated ms and immediate reevaluation for incidents, emergency threshold crossings and accepted rule changes. Publish up to 10 snapshots per wall-clock second. Rendering targets 60 FPS. These are targets to measure. Speed changes advance simulated time, never enlarge a physics step.

**Map.** Suggested 1200×800 world. I-01 (444,300), I-02 (900,300), I-03 (444,620), I-04 (900,620). Scale to match actual assets. Connect rows and columns bidirectionally with straight perimeter entries/exits. Define routes as ordered lane IDs. Store progress along lanes, not screen pixels. Use one transform for graphics, picking and overlays. Prohibit simultaneous occupation of a lane slot. Keep active vehicles under 80. Traffic density controls proposed arrival rate, never teleports existing vehicles.

**Movement.** Process leading vehicles first. Advance by speed × dt, capped by the next leader's clearance, stop line or reserved exit. Count a queued vehicle below 0.5 world units/s on approach. Keep fractional movement. Use a seeded arrival schedule and stable IDs. Emergency vehicles use the same collision rules. The PDF shows a turn toward the hospital. Use a predefined hospital spur, visually outside the conflict area, with its own reserved connector. Only use it when clear.

**Signals.** EW green → EW yellow → all red → NS green → NS yellow → all red. Proposed minimum green 8 s, maximum 45 s under competing demand, yellow 3 s, all-red minimum 1 s plus actual clearance. A newly yellow approach admits no new vehicle. Allow vehicles already inside to exit. When clearance or exit capacity is unavailable, hold the affected entry. Never switch directly between conflicting greens. Check occupancy and closures every movement step, including fixed-time mode. Fixed-time mode alternates 25 s greens with the same physical guards and no adaptive extensions.

**Incidents.** Select a directed outbound road. FULL prevents new entries. PARTIAL admits at a slower headway. Existing vehicles can drain. R366 can redirect future spawns to a predefined open alternative only. Do not teleport or reroute vehicles already committed. Clear triggers recovery for up to 30 s or until the queue clears. Expose blocked emergency routes in the UI.

**Measurements.** Active vehicles are admitted and unfinished. Completed journeys count unique exits including hospital arrivals. Average wait is mean cumulative queued seconds per completed journey, blank before first completion. Congestion percentage is 100 × occupied approach slots / total approach slots. Rule activations count fired rule-instance events since reset, excluding mere matches. Use the same seed, demand schedule, incident times and simulated duration for baseline comparisons. Report pending and unadmitted demand too. Never claim an improvement without measurements.

## 5. Expert system contract

### 5.1 Facts and scopes

Key records by (run_id, cycle_id, junction, approach, fact). Store value, source kind, source ID and supporting fact keys. Use an ambulance ID for ambulance events. Store shared connector capacity once. Neighbor notices arrive in the next snapshot, expire, and cannot recursively change the snapshot that issued them. All time fields are simulated seconds.

| Observed fields | Meaning |
|---|---|
| vehicle_count, queue_length, waiting_time, occupancy | Present vehicles, stopped vehicles, oldest current wait, occupied capacity in percent. Use 0 wait for an empty queue. |
| arrivals, departures, incoming | Counts in last 20 s entering/leaving this approach, and upstream vehicles predicted within 10 s |
| free_slots, red_age, elapsed | Unreserved receiving slots, consecutive red time, current phase age |
| green_here, axis_count, axis_blocked, rival_queue | Serving this axis, total same-axis vehicles, both exits unavailable, conflicting axis queue |
| ambulance_present, ambulance_eta, ahead | Inbound ambulance detected, estimated seconds to stop line, vehicles ahead. Use closest eligible ambulance per approach. Missing ETA is unknown. |
| has_next, advance_notice, rival_emergency, intersection_clear | Route continues, upstream reservation received, conflicting request, physical clearance feedback |
| ambulance_passed, pending_emergencies, at_hospital, reservation_expired | One-cycle passage pulse, remaining requests at junction, arrival pulse, stale notice flag |
| incident, incident_age, alternate_open, just_cleared, recovering | NONE/PARTIAL/FULL, seconds since creation, valid alternate, clearance pulse, active recovery timer |

Booleans are true/false. Counts are nonnegative integers. Durations are nonnegative numbers. Set missing comparisons to unknown, including !=. A rule fires only when its complete expression is true. Missing derived flags default to false after their producer stage finishes. Missing scores contribute zero. Default road status OPEN, entry NORMAL, congestion NORMAL. For queue lengths 5–9 use MODERATE and 10+ HEAVY as display fallbacks unless R054 asserts SEVERE.

### 5.2 Band definitions for Appendix A

A field ending in _bN is a zero-based band index. Count how many thresholds the raw value meets or exceeds. For example, queue_length 16 has queue_length_b4 = 3. Comparisons are inclusive at thresholds. Never band missing values. Recompute derived score bands after producers fire.

| Inputs | b4 thresholds | b5 thresholds | b6 thresholds |
|---|---|---|---|
| queue_length, rival_queue, ahead | 2,6,12 | 1,3,6,12 | 1,3,6,10,15 |
| waiting_time, red_age, incident_age | 10,30,60 | 5,15,30,60 | 5,10,20,40,60 |
| arrivals, departures, incoming | 1,3,6 | 1,2,4,6 | 1,2,3,5,7 |
| free_slots | 1,4,8 | 1,3,6,10 | 1,2,4,7,10 |
| ambulance_eta | — | 3,6,10,16 | — |
| pressure, stress, constraint, debt | — | 12,25,40,55 | — |

Provision approaches with at least 18 slots and receiving links with at least 12. The catalog uses 42 individually specified productions plus 368 decision-table cells. Each cell is a separate editable condition/action pair for two measured variables, sometimes gated by context. No rule is cloned per intersection. These are proposed expert heuristics. Confirm whether your instructor counts expanded decision-table cells as separate rules. Syntactic uniqueness alone does not establish practical reachability or expert validity.

### 5.3 Forward chaining and arbitration

1. Freeze sensor snapshot and rule revision. Rebuild transient derived facts. Retain only explicitly timed state, queues, event history and world state.
2. Index enabled rules by required facts. Evaluate comparisons with typed values. Evaluate all AND conditions or any OR condition. Match against a single approach at a time.
3. Fire fact producers before choosing actions. Re-evaluate only affected dependents after a change. For competing writes to one scalar, prefer higher priority, then more matching conditions, then lower numeric rule ID. Tie-break between equivalent approaches by oldest wait then stable approach ID.
4. Gather phase proposals across all approaches of the junction. Resolve competing requests after inference stabilizes. A sole winner per junction requests a phase. Track losing matches and reasons. Entry restrictions remain independent of phase priority. STOP dominates METER.
5. Record a firing only once per rule, scope and input version. Skip unchanged writes. Reject cyclic derived dependencies at save. Cap each evaluation at 32 passes and 1,000 firings per approach. On failure discard tentative actions, retain physical guards, log error and fall back to fixed-time control where possible.
6. Submit proposals to the controller. Record acceptance, deferral or rejection with reason. Persist the trace, then publish UI state. Every cycle gets a monotonic sequence within its run.

### 5.4 How rule outputs affect traffic

| Outputs | Consumer |
|---|---|
| pressure, stress, constraint, debt | Intermediate scores feeding rank, credit and fairness. Recompute their bands on change. |
| density_high, growing, demand, congestion | Inputs for boosts, empty skipping, display and extension eligibility |
| rank, fairness, credit, boost | Sum per eligible approach. Compare best score on each axis when no higher-priority request decides the phase. Ignore skipped or blocked entries. |
| green_s, extra_s, recovery_s | Set target at phase start. EXTEND adds extra_s once per green. Add recovery_s only during recovery. Clamp total to 8–45 s. Default 25 s. |
| request_phase | SERVE requests candidate axis, HOLD retains current until minimum, EXTEND adds time, YIELD requests opposing axis, IDLE uses default rotation, EMERGENCY nominates ambulance axis. Same-axis emergency can retain green if legal. |
| entry, skip, road_status | Restrict admissions, remove empty candidates, label closures. METER uses headway_s or 3 s default. Always enforce physical capacity. |
| emergency_active, urgent, rescue_rank, arbitrate | Eligible inbound ambulance. Among simultaneous emergency requests prefer urgent, then highest rescue_rank, oldest request and stable ID. |
| lead_s, clear_queue, prepare | If ETA ≤ lead_s, prioritize discharging queued vehicles ahead when legal. A notice provides advance preparation only. Never grant a green solely on an unconfirmed notice. |
| notify_next, reserve_s, handoff, cancel | Send one notice per ambulance and next junction, expire after reserve_s, refresh on handoff and remove on cancellation. |
| emergency_state, emergency_hold | Display and enforce blocked exit, diversion required or pending clearance. Keep requests pending until valid. |
| release, retain, journey_state | Clear prior priority, retain other requests, complete ambulance once at hospital |
| headway_s, warning_score | Minimum entry spacing for partial road, full-closure warning order in activity feed |
| divert_new, spawn_hold | Route new demand to predefined alternate or hold upstream. Full closures always prevent admission. |
| start_recovery, end_recovery | Start or stop a timer in the next world state, never mutate immutable sensor input. |

A rule can request an action but cannot remove a physical guard. Never use eval or exec for rule evaluation. For edits, whitelist fact names, operators, types, bounds, enum members and writable outputs. Keep sensor fields read-only.

## 6. Acceptance fixture from all three screens

Use the following partial sensor snapshot for a focused test. Both axes can be occupied. An earlier conflicting vehicle is still leaving the junction. The current eastbound green has already passed its minimum. These are test inputs, not measured outcomes.

~~~json
{"junction":"I-02","approach":"EB","vehicle_count":24,"queue_length":16,
 "waiting_time":65,"green_here":true,"elapsed":18,"free_slots":6,
 "ambulance_present":true,"ambulance_eta":8,"intersection_clear":false,
 "incident":"NONE","ahead":2,"rival_queue":4}
~~~

1. R054 derives congestion = SEVERE. R241 derives emergency_active = true.
2. R101 matches an extension at priority 65. R267 matches emergency priority 95 because 8 ≤ 10.
3. R267 wins the phase request. R246 independently sets emergency_hold. The Inspector shows the wait for clearance. Do not report granted passage.
4. With intersection_clear true and no other guard, permit the passage. After a passage pulse and zero pending emergencies R318 releases priority.
5. In the editor change R267's ETA threshold from 10 to 5. Replay the original 8 s fixture. R267 must no longer match, even though R241 still fires. Restore 10 before the demo.

**Teaching point.** A detector establishes a fact, a second production uses that fact, arbitration resolves the conflict, and the controller checks whether the request can execute. This is the core viva demonstration.

## 7. Proposed integration contract

Reuse any existing verified contract. These names are defaults for a new project.

| Route | Behavior |
|---|---|
| GET /api/health | Return readiness, active rule revision and count |
| GET /api/rules | Search, module, priority, enabled, page and page_size. Return filtered count, global counts, revision and items. |
| POST /api/rules/validate | Validate draft and preview against supplied facts with no write or world effect |
| POST /api/rules | Allocate a unique ID and persist a validated rule |
| PUT /api/rules/{id} | Edit or toggle with expected revision |
| DELETE /api/rules/{id} | Explicit confirmed delete, never renumber survivors |
| POST /api/commands | Accept command_id, run_id, kind, payload. Acknowledge once or give field-level error. |
| GET /api/trace/{run}/{cycle}/{junction} | Return captured facts, candidates, fired records, winning proposal and controller feedback. Expired history returns 410 Gone. |
| WS /ws | Initial full snapshot and subsequent bounded live snapshots. Resync after reconnect. |

Command kinds: PLAY, PAUSE, RESET, SET_SPEED, SET_DENSITY, SET_AI, SPAWN_AMBULANCE, CREATE_INCIDENT, CLEAR_INCIDENT. Validate speed against the four controls, density 0–100, routes/roads against the map. Deduplicate command IDs. Allow changes while paused and refresh displayed state without advancing time. Reset creates a new run and clears world history, preserving saved rules.

Example abbreviated snapshot. Always send full collections on a snapshot in production.

~~~json
{"type":"snapshot","run_id":"demo-1","seq":42,"cycle":1284,"revision":1,
 "time_s":321,"paused":false,"speed":1,"ai":true,"density":60,
 "junctions":[{"id":"I-02","phase":"EW_GREEN","remaining_s":18,"waiting":24}],
 "vehicles":[{"id":"A1","kind":"AMBULANCE","lane":"I01_I02_EB","progress":0.8}],
 "incidents":[],"events":[{"cycle":1284,"rule":"R267","state":"SELECTED"}],
 "metrics":{"active":64,"avg_wait_s":23,"completed":186,"congestion_pct":32,"firings":128}}
~~~

Use a fixed display clock offset if desired. Vehicle progress is 0–1 along a lane. Reject old sequences within a run. Keep the latest snapshot per slow client and the last 120 inference cycles in memory. Store minimal trace deltas or compact records. The rule editor writes through one lock. Validate the whole candidate set, write a temporary file and atomically replace the affected module. Keep module and ID immutable on edits. Publish the new revision at a cycle boundary. Reject stale versions with 409 and malformed input with 422. Preserve the prior revision on failure. Warn if enabled count falls below 400. Do not silently recreate deleted rules on restart.
