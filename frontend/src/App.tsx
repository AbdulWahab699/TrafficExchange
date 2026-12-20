import Inspector from "./Inspector";
import Knowledge from "./Knowledge";
import { useEffect, useState, useRef, type ReactNode } from "react";
import {
  ArrowRight,
  ChevronDown,
  Database,
  LayoutGrid,
  Maximize2,
  Minimize2,
  Pause,
  Play,
  RotateCcw,
  X,
  GitFork,
} from "lucide-react";
import { MapView } from "./City";
import { clock, phase, traffic, useLive, base, type Frame } from "./live";
import { outbound, roads } from "./roads";
const ids = ["I-01", "I-02", "I-03", "I-04"];
type Panel = "incident" | "clear" | "ambulance" | "reset";
type Trace = {
  run_id: string;
  cycle: number;
  revision: number;
  junction: string;
  time_s: number;
  steps: string[];
  feedback: string;
  approaches: {
    approach: string;
    fired: string[];
    candidates: { status: string; rule: { name: string; id: string } }[];
  }[];
};
function Modal({
  title,
  close,
  children,
}: {
  title: string;
  close: () => void;
  children: ReactNode;
}) {
  const ref = useRef<HTMLDialogElement>(null);
  useEffect(() => {
    const dialog = ref.current!;
    dialog.showModal();
    return () => dialog.close();
  }, []);
  return (
    <dialog
      aria-label={title}
      ref={ref}
      onCancel={close}
      onClick={(e) => {
        if (e.target === ref.current) close();
      }}
    >
      <section>
        <header>
          <h2>{title}</h2>
          <button aria-label="Close" onClick={close}>
            <X />
          </button>
        </header>
        {children}
      </section>
    </dialog>
  );
}
function Range({
  value,
  change,
  disabled,
}: {
  value: number;
  change: (n: number) => void;
  disabled: boolean;
}) {
  const [draft, set] = useState<number | null>(null);
  const n = draft ?? value;
  function commit(v: number) {
    set(null);
    if (v !== value) change(v);
  }
  return (
    <label className="density">
      Traffic density
      <input
        type="range"
        min={0}
        max={100}
        value={n}
        disabled={disabled}
        style={{
          background:
            "linear-gradient(to right,#111 " + n + "%,#d5d5d1 " + n + "%)",
        }}
        onChange={(e) => set(+e.target.value)}
        onPointerUp={(e) => commit(+e.currentTarget.value)}
        onKeyUp={(e) => commit(+e.currentTarget.value)}
        onBlur={(e) => {
          if (draft !== null) commit(+e.currentTarget.value);
        }}
        onPointerCancel={() => set(null)}
      />
      <b>{n}%</b>
    </label>
  );
}
function Feed({
  frame,
  selected,
  inspect,
}: {
  frame: Frame | null;
  selected: string;
  inspect: (cycle: number) => void;
}) {
  const latest = useRef(frame);
  const [sample, set] = useState<Trace | null>(null);
  useEffect(() => {
    latest.current = frame;
  }, [frame]);
  const run = frame?.run_id,
    ai = frame?.ai,
    revision = frame?.revision;
  useEffect(() => {
    if (!ai || !run) return;
    const controller = new AbortController();
    let timer = 0,
      previous: number | undefined;
    const load = async () => {
      const cycle = latest.current?.cycle;
      if (cycle && cycle !== previous) {
        try {
          const response = await fetch(
            base + "/api/trace/" + run + "/" + cycle + "/" + selected,
            { signal: controller.signal },
          );
          if (response.ok) {
            const trace: Trace = await response.json();
            if (!controller.signal.aborted) {
              set(trace);
              previous = cycle;
            }
          }
        } catch {
          /* Live selections remain available if a trace expires. */
        }
      }
      if (!controller.signal.aborted) timer = window.setTimeout(load, 1000);
    };
    void load();
    return () => {
      clearTimeout(timer);
      controller.abort();
    };
  }, [selected, run, ai, revision]);
  const events: { cycle: number; id: string; time: number; label: string }[] =
    [];
  const recent = frame?.events
    .filter((e) => e.junction === selected && e.rule && e.cycle === frame.cycle)
    .at(-1);
  if (recent?.rule) {
    const names: Record<string, string> = {
      EMERGENCY: "Emergency phase",
      SERVE: "Serve approach",
      HOLD: "Hold green",
      EXTEND: "Extend green",
      IDLE: "Default rotation",
      YIELD: "Yield phase",
    };
    events.push({
      cycle: recent.cycle,
      id: recent.rule,
      time: recent.time_s,
      label:
        (names[recent.action ?? ""] ?? "Phase") +
        " · " +
        recent.state?.replaceAll("_", " ").toLowerCase(),
    });
  }
  if (
    sample?.junction === selected &&
    sample.run_id === run &&
    sample.revision === revision &&
    frame?.cycle &&
    frame.cycle - sample.cycle < 30
  ) {
    const candidates = sample.approaches
      .flatMap((a) => a.candidates)
      .filter((c) => c.status === "FIRED");
    for (const row of candidates) {
      if (events.length === 3) break;
      if (!events.some((e) => e.id === row.rule.id))
        events.push({
          cycle: sample.cycle,
          id: row.rule.id,
          time: sample.time_s,
          label: row.rule.name,
        });
    }
  }
  return (
    <section className="feed">
      <h2>Live AI activity</h2>
      {!frame?.ai ? (
        <p>{frame ? "AI control is off" : "Waiting for connection"}</p>
      ) : events.length ? (
        events.map((e) => (
          <button
            className="event"
            key={e.id}
            title={e.label}
            onClick={() => inspect(e.cycle)}
          >
            <time>{clock(e.time)}</time> <b>{e.id}</b>
            <br />
            {e.label}
          </button>
        ))
      ) : (
        <p>Waiting for a rule selection</p>
      )}
      <button
        className="orange reason"
        disabled={!frame?.cycle}
        onClick={() => frame?.cycle && inspect(frame.cycle)}
      >
        View reasoning <ArrowRight />
      </button>
    </section>
  );
}
export default function App() {
  const { frame: f, online, send, busy, message, alert } = useLive();
  const [selected, pick] = useState("I-02"),
    [panel, open] = useState<Panel | null>(null),
    [full, expand] = useState(false);
  const [road, choose] = useState(outbound[0]!),
    [severity, level] = useState("PARTIAL"),
    [route, path] = useState("HOSPITAL");
  const [inspector, enter] = useState(false);
  const [pin, freeze] = useState<{ run: string; cycle: number } | null>(null);
  const [knowledge, view] = useState(false);
  const disabled = busy || !online;
  const m = f?.metrics;
  useEffect(() => {
    const change = () => expand(!!document.fullscreenElement);
    document.addEventListener("fullscreenchange", change);
    return () => {
      document.removeEventListener("fullscreenchange", change);
    };
  }, []);
  const close = () => open(null);
  function inspect(cycle?: number) {
    freeze(cycle && f ? { run: f.run_id, cycle } : null);
    enter(true);
  }
  if (inspector)
    return (
      <Inspector
        frame={f}
        online={online}
        selected={selected}
        pick={pick}
        pin={pin?.run === f?.run_id ? pin?.cycle : undefined}
        setPin={(cycle) => freeze(cycle && f ? { run: f.run_id, cycle } : null)}
        home={() => enter(false)}
        library={() => {
          enter(false);
          view(true);
        }}
      />
    );
  if (knowledge)
    return (
      <Knowledge
        back={() => view(false)}
        inspector={() => {
          view(false);
          enter(true);
        }}
        live={f?.revision}
        online={online}
        seq={f?.seq}
        time={f?.time_s}
      />
    );
  const available = outbound.filter(
    (k) => !f?.incidents.some((i) => i.road === k),
  );
  const metrics = [
    ["Active vehicles", m?.active],
    [
      "Avg. wait",
      m?.avg_wait_s == null ? null : Math.round(m.avg_wait_s) + "s",
    ],
    ["Journeys", m?.completed],
    ["Congestion", m ? Math.round(m.congestion_pct) + "%" : null],
    ["Rule activations", m?.firings],
  ];
  const toggle = () => send("SET_AI", { ai: !f?.ai });
  const alerts = f?.vehicles.filter((v) => v.kind === "AMBULANCE" && v.blocked);
  return (
    <main
      className="stage"
      data-connection={online ? "online" : "offline"}
      data-seq={f?.seq}
    >
      <MapView frame={f} selected={selected} pick={pick} />
      <div className="logo" aria-label="TrafficMind">
        <svg viewBox="0 0 24 28">
          <path d="M2 2H22V9H15V21H9V9H2Z" fill="#101010" />
          <path d="M12 10V20" stroke="white" strokeWidth="1" />
          <circle cx="12" cy="24" r="2.1" fill="#ff6000" />
        </svg>
      </div>
      <header className="top">
        <h1>Nexus City</h1>
        <span className="pill">
          <i
            className={!online ? "offline" : f?.paused ? "Moderate" : "Normal"}
          />
          {!online ? "Reconnecting" : f?.paused ? "Paused" : "Live simulation"}
        </span>
        <time className="pill">{f ? clock(f.time_s) : "—"}</time>
        <button
          className={"pill " + (f?.ai ? "orange" : "")}
          disabled={disabled}
          onClick={toggle}
        >
          AI {f?.ai ? "on" : "off"}
        </button>
      </header>
      <button
        className="full"
        aria-label="Fullscreen"
        onClick={() => {
          void (
            document.fullscreenElement
              ? document.exitFullscreen()
              : document.documentElement.requestFullscreen()
          ).catch(() => alert("Fullscreen unavailable"));
        }}
      >
        {full ? <Minimize2 /> : <Maximize2 />}
      </button>
      <nav aria-label="Pages">
        <button
          aria-label="Command Center"
          aria-current="page"
          onClick={() => pick("I-02")}
        >
          <LayoutGrid />
        </button>
        <button
          title="Knowledge Base"
          aria-label="Knowledge Base"
          onClick={() => view(true)}
        >
          <Database />
        </button>
        <button
          title="AI Inspector"
          aria-label="AI Inspector"
          onClick={() => inspect()}
        >
          <GitFork />
        </button>
      </nav>
      <div className="identity">AW</div>
      <aside>
        <label className="selector">
          Intersection · <b>{selected}</b>
          <ChevronDown />
          <select
            aria-label="Intersection"
            value={selected}
            onChange={(e) => pick(e.target.value)}
          >
            {ids.map((id) => (
              <option key={id}>{id}</option>
            ))}
          </select>
        </label>
        <div className="cards">
          {ids.map((id) => {
            const j = f?.junctions.find((v) => v.id === id),
              lvl = j ? traffic(j) : "—";
            return (
              <button
                key={id}
                className="card"
                aria-pressed={selected === id}
                onClick={() => pick(id)}
              >
                <b>{id}</b>
                <span>{j?.waiting ?? "—"} waiting</span>
                <span>
                  <i
                    className={
                      j
                        ? j.phase.endsWith("YELLOW")
                          ? "Moderate"
                          : j.phase === "ALL_RED"
                            ? "Heavy"
                            : "Normal"
                        : "offline"
                    }
                  />{" "}
                  {lvl}
                </span>
                <time>
                  {j ? phase(j) + " " + Math.ceil(j.remaining_s) + "s" : "—"}
                </time>
              </button>
            );
          })}
        </div>
        <Feed frame={f} selected={selected} inspect={inspect} />
        <section className="metrics">
          {metrics.map(([name, n]) => (
            <div key={name}>
              <strong>{n ?? "—"}</strong>
              {name}
            </div>
          ))}
        </section>
      </aside>
      <section className="controls" aria-label="Simulation controls">
        <div className="transport">
          <button
            className="play"
            disabled={disabled}
            aria-label={f?.paused ? "Play" : "Pause"}
            onClick={() => send(f?.paused ? "PLAY" : "PAUSE")}
          >
            {f?.paused ? <Play /> : <Pause />}
          </button>
          <button
            className="reset"
            aria-label="Reset"
            disabled={disabled}
            onClick={() => open("reset")}
          >
            <RotateCcw />
          </button>
          {[0.5, 1, 2, 4].map((n) => (
            <button
              className="speed"
              key={n}
              aria-pressed={n === f?.speed}
              disabled={disabled}
              onClick={() => send("SET_SPEED", { speed: n })}
            >
              {n}×
            </button>
          ))}
          <button
            className="ai"
            role="switch"
            aria-checked={!!f?.ai}
            disabled={disabled}
            onClick={toggle}
          >
            AI mode <span />
          </button>
        </div>
        <Range
          value={f?.density ?? 0}
          disabled={disabled}
          change={(density) => send("SET_DENSITY", { density })}
        />
        <div className="actions">
          <button
            className="orange"
            disabled={disabled}
            onClick={() => open("ambulance")}
          >
            Spawn ambulance
          </button>
          <button
            disabled={disabled || !available.length}
            onClick={() => {
              choose(available[0]!);
              open("incident");
            }}
          >
            Create incident
          </button>
          <button
            disabled={disabled || !f?.incidents.length}
            onClick={() => {
              choose(f!.incidents[0]!.road);
              open("clear");
            }}
          >
            Clear incident
          </button>
        </div>
      </section>
      {(message ||
        !online ||
        !!alerts?.length ||
        (!!m?.pending && f?.paused)) && (
        <button className="notice" onClick={() => alert("")}>
          {message ||
            (!online
              ? "Disconnected · reconnecting…"
              : alerts?.length
                ? "Ambulance route blocked"
                : m?.pending + " pending · press Play")}
        </button>
      )}
      {panel && (
        <Modal
          close={close}
          title={
            {
              reset: "Reset simulation?",

              incident: "Create incident",
              clear: "Clear incident",
              ambulance: "Spawn ambulance",
            }[panel]
          }
        >
          <form
            onSubmit={async (e) => {
              e.preventDefault();
              if (
                await (panel === "reset"
                  ? send("RESET")
                  : panel === "ambulance"
                    ? send("SPAWN_AMBULANCE", { route })
                    : panel === "clear"
                      ? send("CLEAR_INCIDENT", { road })
                      : send("CREATE_INCIDENT", { road, severity }))
              )
                close();
            }}
          >
            {panel === "reset" ? (
              <p>
                Clear traffic, incidents and history. Saved rules will stay
                unchanged.
              </p>
            ) : panel === "ambulance" ? (
              <label>
                Hospital route
                <select value={route} onChange={(e) => path(e.target.value)}>
                  <option value="HOSPITAL">I-01 → I-02 · Eastbound</option>
                  <option value="HOSPITAL_NB">I-04 → I-02 · Northbound</option>
                </select>
              </label>
            ) : (
              <>
                <label>
                  Road
                  <select value={road} onChange={(e) => choose(e.target.value)}>
                    {(panel === "clear"
                      ? f?.incidents.map((i) => i.road)
                      : available
                    )?.map((k) => (
                      <option key={k} value={k}>
                        {roads[k]?.label}
                      </option>
                    ))}
                  </select>
                </label>
                {panel === "incident" && (
                  <label>
                    Restriction
                    <select
                      value={severity}
                      onChange={(e) => level(e.target.value)}
                    >
                      <option value="PARTIAL">Partial · slow traffic</option>
                      <option value="FULL">Full · close road</option>
                    </select>
                  </label>
                )}
              </>
            )}
            {message && <p role="alert">{message}</p>}
            <button className="orange" disabled={disabled}>
              {panel === "reset"
                ? "Reset"
                : panel === "ambulance"
                  ? "Spawn ambulance"
                  : panel === "clear"
                    ? "Clear incident"
                    : "Create incident"}
            </button>
          </form>
        </Modal>
      )}
    </main>
  );
}
