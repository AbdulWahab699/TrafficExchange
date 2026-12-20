import { useState, useEffect, useRef } from "react";
import {
  Database,
  LayoutGrid,
  GitFork,
  ChevronLeft,
  ChevronRight,
  Pause,
  Play,
  Hourglass,
  Route,
} from "lucide-react";
import { base, clock, type Frame, type Proposal } from "./live";
import type { Rule, Value } from "./rules";
import "./inspector.css";

type Fact = {
  name: string;
  value: Value | null;
  source: string;
  source_id: string;
  ambulance_id: string | null;
  supports: { key: string[]; value: Value }[];
};
type Candidate = {
  rule: Rule & { id: string; priority: number };
  status: string;
  reason: string;
  field: string;
  value: Value;
  operands: {
    fact: string;
    operator: string;
    actual: Value | null;
    expected: Value;
    result: boolean | null;
  }[];
};
type Row = {
  approach: string;
  facts: Fact[];
  passed_route: Fact | null;
  candidates: Candidate[];
};
type Snapshot = {
  run_id: string;
  cycle: number;
  junction: string;
  revision: number;
  time_s: number;
  approaches: Row[];
  selected: Proposal | null;
  feedback: string;
  reasons: string[];
  steps: string[];
};
type Props = {
  frame: Frame | null | undefined;
  online: boolean;
  selected: string;
  pick: (j: string) => void;
  pin?: number;
  setPin: (n?: number) => void;
  home: () => void;
  library: () => void;
};
const names: Record<string, string> = {
  EB: "Eastbound",
  WB: "Westbound",
  NB: "Northbound",
  SB: "Southbound",
};
const label = (value: string) =>
  value.charAt(0) + value.slice(1).toLowerCase().replaceAll("_", " ");
const fmt = (v: Value | null) =>
  v == null
    ? "Unknown"
    : typeof v === "boolean"
      ? v
        ? "True"
        : "False"
      : String(v);
const first = [
  "vehicle_count",
  "queue_length",
  "waiting_time",
  "congestion",
  "emergency_active",
  "ambulance_eta",
  "intersection_clear",
];
const order = (f: Fact) =>
  first.includes(f.name) ? first.indexOf(f.name) : 99;
const key = (c: Candidate) => c.rule.id + "-" + c.field;
const headings = [
  "Sensor inputs",
  "Blackboard facts",
  "Conditions evaluated",
  "Phase proposal",
  "Conflict resolution",
  "Controller response",
];

type Selection = {
  direction: string;
  choose: (value: string) => void;
  focus: string;
  select: (value: string) => void;
};
function Panels({
  s,
  direction,
  choose,
  focus,
  select,
}: { s: Snapshot } & Selection) {
  const p = s.selected;
  const row =
    s.approaches.find((a) => a.approach === (direction || p?.approach)) ??
    s.approaches[0]!;
  const candidates = [...row.candidates].sort(
    (a, b) =>
      Number(b.status === "SELECTED") - Number(a.status === "SELECTED") ||
      b.rule.priority - a.rule.priority,
  );
  const active = candidates.find((c) => key(c) === focus) ?? candidates[0];
  const winner = s.approaches
    .find((a) => a.approach === p?.approach)
    ?.candidates.find((c) => c.status === "SELECTED");
  const facts = [
    ...row.facts,
    ...(row.passed_route ? [row.passed_route] : []),
  ].sort((a, b) => order(a) - order(b));
  const title =
    p?.kind === "EMERGENCY"
      ? "Emergency phase requested"
      : !p || p.kind === "IDLE"
        ? "Fixed-time rotation"
        : ((
            {
              SERVE: "Approach selected",
              HOLD: "Green phase held",
              YIELD: "Transition requested",
            } as Record<string, string>
          )[p.kind] ?? label(p.kind) + " requested");
  const deferred = candidates.find(
    (c) => c.status === "DEFERRED" && c.field === "request_phase",
  );
  const caption =
    active?.status === "SELECTED" && deferred
      ? deferred.rule.id + " deferred · " + deferred.reason
      : active?.reason;
  return (
    <div
      className="inspect-grid"
      data-run={s.run_id}
      data-cycle={s.cycle}
      data-revision={s.revision}
      data-junction={s.junction}
      data-approach={row.approach}
    >
      <section className="decision">
        <Route />
        <h2>{title}</h2>
        <small>
          {s.junction} · {p ? names[p.approach] + " / " + p.axis : "Junction"}
          {winner &&
            " · " + winner.rule.id + " · priority " + winner.rule.priority}
        </small>
        <p>{winner?.rule.explanation || winner?.rule.name || s.steps[0]}</p>
        <div>
          <Hourglass /> {label(s.feedback)}
          {s.reasons.length > 0 && " · " + s.reasons.join(", ")}
        </div>
      </section>
      <section className="memory">
        <h3>
          Blackboard memory
          <select
            aria-label="Approach"
            value={direction}
            onChange={(e) => {
              choose(e.target.value);
              select("");
            }}
          >
            <option value="">Auto · {row.approach}</option>
            {s.approaches.map((a) => (
              <option key={a.approach} value={a.approach}>
                {names[a.approach]}
              </option>
            ))}
          </select>
        </h3>
        <div className="ir labels">
          <span>Fact</span>
          <span>Value</span>
          <span>Source</span>
        </div>
        <div className="iscroll">
          {facts.map((f, i) => (
            <div
              className="ir"
              key={i}
              data-fact={f.name}
              data-used={active?.operands.some((o) => o.fact === f.name)}
              title={[
                f.source_id,
                f.ambulance_id,
                ...f.supports.map((a) => a.key[4] + " = " + fmt(a.value)),
              ]
                .filter(Boolean)
                .join(" · ")}
            >
              <span>{f.name}</span>
              <span title={fmt(f.value)}>
                {typeof f.value === "number" && !Number.isInteger(f.value)
                  ? f.value.toFixed(2)
                  : fmt(f.value)}
              </span>
              <span>
                {f.source === "rule"
                  ? f.source_id + " · derived"
                  : f.source === "sensor"
                    ? "Sensor · observed"
                    : f.source === "controller"
                      ? "Controller · feedback"
                      : label(f.source)}
              </span>
            </div>
          ))}
        </div>
      </section>
      <section className="agenda">
        <h3>
          Inference agenda{" "}
          <small>
            {row.approach} · {candidates.length} actions
          </small>
        </h3>
        <div className="ir labels">
          <span>Rule</span>
          <span>Priority</span>
          <span>Status</span>
        </div>
        <div className="iscroll">
          {candidates.map((c) => (
            <button
              className="ir"
              key={key(c)}
              data-id={c.rule.id}
              data-field={c.field}
              aria-pressed={active === c}
              title={c.rule.name + " · " + c.field + " · " + c.reason}
              onClick={() => select(key(c))}
            >
              <strong>{c.rule.id}</strong>
              <span>{c.rule.priority}</span>
              <span data-status={c.status}>
                {c.status === "DEFERRED" ? "○" : "●"} {label(c.status)}
              </span>
            </button>
          ))}
        </div>
        <p>
          {active ? (
            <>
              <strong>{active.rule.id}</strong> · {caption}
            </>
          ) : (
            "No actions recorded for this approach."
          )}
        </p>
      </section>
      <section className="operands">
        <h3>
          Rule {active?.rule.id ?? "details"}{" "}
          <small>
            {active && label(active.status)} · {clock(s.time_s)}
          </small>
        </h3>
        <div className="iscroll" key={active && key(active)}>
          {active ? (
            <>
              {active.operands.map((o, i) => (
                <div
                  className="operand"
                  data-actual={JSON.stringify(o.actual)}
                  key={i}
                >
                  <small>
                    {i > 0 && active.rule.logic + " "}Condition {i + 1}
                  </small>
                  {o.fact} {o.operator} {fmt(o.expected)}
                  <br />
                  Actual: {fmt(o.actual)} →{" "}
                  <b data-result={String(o.result)}>
                    {fmt(o.result)}{" "}
                    {o.result === true ? "✓" : o.result === false ? "✕" : "?"}
                  </b>
                </div>
              ))}
              {active.rule.actions.map((a) => (
                <div className="iaction" key={a.fact}>
                  <small>
                    Action
                    {a.fact === active.field
                      ? " · " + label(active.status)
                      : ""}
                  </small>
                  {a.fact} = {fmt(a.value)}
                </div>
              ))}
            </>
          ) : (
            <p>Choose an approach with recorded actions.</p>
          )}
        </div>
      </section>
      <section className="reasoning">
        <h3>
          Reasoning trace{" "}
          <small>
            {p?.approach} · Revision {s.revision}
          </small>
        </h3>
        <ol className="iscroll">
          {s.steps.map((step, i) => (
            <li key={i}>
              <b>{String(i + 1).padStart(2, "0")}</b>
              <div>
                <strong>
                  {s.steps.length === 6
                    ? i === 5
                      ? "Execution · " + label(s.feedback)
                      : headings[i]
                    : i === 0
                      ? "Decision"
                      : "Controller evidence"}
                </strong>
                <p>{step}</p>
              </div>
            </li>
          ))}
        </ol>
      </section>
    </div>
  );
}

export default function Inspector(props: Props) {
  return (
    <Session key={[props.frame?.run_id, props.selected].join("/")} {...props} />
  );
}
function Session(props: Props) {
  const [direction, choose] = useState(""),
    [focus, select] = useState("");
  return (
    <Viewer
      selection={{ direction, choose, focus, select }}
      key={[
        props.frame?.run_id,
        props.selected,
        props.pin,
        props.online,
        !!props.frame?.cycle,
      ].join("/")}
      {...props}
    />
  );
}

function Viewer({
  selection,
  frame,
  online,
  selected,
  pick,
  pin,
  setPin,
  home,
  library,
}: Props & { selection: Selection }) {
  const [sample, show] = useState<Snapshot>(),
    [error, fail] = useState("");
  const latest = useRef(frame?.cycle);
  useEffect(() => {
    latest.current = frame?.cycle;
  }, [frame?.cycle]);
  const run = frame?.run_id;
  useEffect(() => {
    if (!run || !online) return;
    const controller = new AbortController();
    let timer = 0,
      previous = 0;
    async function read() {
      const n = pin ?? latest.current;
      if (!n) return;
      try {
        if (n !== previous) {
          const res = await fetch(
            base + "/api/trace/" + run + "/" + n + "/" + selected,
            { signal: controller.signal, cache: "no-store" },
          );
          if (!res.ok)
            throw Error(
              res.status === 410
                ? "Cycle expired. Resume to see the latest decision."
                : "Trace unavailable.",
            );
          const data: Snapshot = await res.json();
          if (
            data.cycle !== n ||
            data.junction !== selected ||
            data.run_id !== run ||
            !data.approaches.length
          )
            throw Error("Trace mismatch.");
          if (!controller.signal.aborted) {
            show(data);
            fail("");
            previous = n;
          }
        }
      } catch (e) {
        if (!controller.signal.aborted)
          fail(e instanceof Error ? e.message : "Trace unavailable");
      }
      if (!pin && !controller.signal.aborted)
        timer = window.setTimeout(read, 200);
    }
    void read();
    return () => {
      controller.abort();
      window.clearTimeout(timer);
    };
  }, [run, selected, pin, online]);
  const n = sample?.cycle ?? pin;
  const message = !online
    ? "Disconnected · reconnecting…"
    : !pin && !frame?.cycle
      ? frame?.ai
        ? "Waiting for a decision…"
        : "AI is off. Enable AI in Command Center."
      : error;
  return (
    <main
      className="stage inspector"
      data-live={frame?.cycle}
      data-time={frame?.time_s}
      data-mode={pin ? "history" : "live"}
    >
      <div className="sheet">
        <div />
        <div />
      </div>
      <div className="notch" />
      <div className="logo" aria-label="TrafficMind">
        <svg viewBox="0 0 24 28">
          <path d="M2 2H22V9H15V21H9V9H2Z" fill="#101010" />
          <path d="M12 10V20" stroke="white" />
          <circle cx="12" cy="24" r="2.1" fill="#ff6000" />
        </svg>
      </div>
      <header className="khead">
        <h1>AI Inspector</h1>
        <select
          className="pill"
          aria-label="Intersection"
          value={selected}
          onChange={(e) => pick(e.target.value)}
        >
          {frame?.junctions.map((j) => (
            <option key={j.id} value={j.id}>
              Intersection {j.id}
            </option>
          ))}
        </select>
        <span className="pill">
          <i className={message ? "offline" : pin ? "Moderate" : "Normal"} />
          {!online ? "Offline" : pin ? "Frozen" : message ? "Waiting" : "Live"}
        </span>
        <small>Cycle {n ?? "—"}</small>
      </header>
      <div className="inav">
        <button
          aria-label="Previous cycle"
          disabled={!online || !n || n <= 1}
          onClick={() => n && setPin(n - 1)}
        >
          <ChevronLeft />
        </button>
        <button
          className="orange"
          aria-label={pin ? "Resume live" : "Freeze cycle"}
          disabled={!pin && (!sample || !!message)}
          onClick={() => setPin(pin ? undefined : n)}
        >
          {pin ? <Play /> : <Pause />}
        </button>
        <button
          aria-label="Next cycle"
          disabled={!online || !n || !frame?.cycle || n >= frame.cycle}
          onClick={() => n && setPin(n + 1)}
        >
          <ChevronRight />
        </button>
      </div>
      <nav aria-label="Pages">
        <button aria-label="Command Center" onClick={home}>
          <LayoutGrid />
        </button>
        <button aria-label="Knowledge Base" onClick={library}>
          <Database />
        </button>
        <button aria-label="AI Inspector" aria-current="page">
          <GitFork />
        </button>
      </nav>
      <div className="identity">AW</div>
      {message || !sample ? (
        <div className="iempty" role="status">
          {message || "Loading decision…"}
        </div>
      ) : (
        <Panels s={sample} {...selection} />
      )}
    </main>
  );
}
