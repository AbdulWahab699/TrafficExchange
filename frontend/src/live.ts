import { useEffect, useRef, useState } from "react";
export type Proposal = {
  approach: string;
  kind: string;
  axis: string;
  rule_id: string | null;
};
export type Junction = {
  id: string;
  phase: string;
  remaining_s: number;
  waiting: number;
  feedback: string;
  selected: Proposal | null;
  approaches: {
    direction: string;
    lane: string;
    waiting: number;
    congestion: string | null;
  }[];
};
export type Vehicle = {
  id: string;
  lane: string;
  kind: string;
  progress: number;
  route: string;
  blocked: boolean;
};
export type Frame = {
  type: "snapshot";
  run_id: string;
  revision: number;
  cycle: number | null;
  seq: number;
  time_s: number;
  paused: boolean;
  speed: number;
  ai: boolean;
  density: number;
  junctions: Junction[];
  vehicles: Vehicle[];
  incidents: { road: string; severity: string; age_s: number }[];
  recovery: Record<string, number>;
  events: {
    time_s: number;
    kind?: string;
    junction?: string;
    rule?: string;
    state?: string;
    cycle: number;
    action?: string;
  }[];
  metrics: {
    active: number;
    avg_wait_s: number | null;
    completed: number;
    congestion_pct: number;
    firings: number;
    pending: number;
  };
};
export const base =
  location.port === "5173" ? "http://127.0.0.1:8000" : location.origin;
export const clock = (time: number) =>
  new Date((8 * 3600 + 42 * 60 + 16 + Math.floor(time)) * 1000)
    .toISOString()
    .slice(11, 19);
export const phase = (j: Junction) =>
  j.phase === "ALL_RED"
    ? "All red"
    : j.phase.slice(0, 2) + (j.phase.endsWith("YELLOW") ? " yellow" : "");
export function traffic(j: Junction) {
  const levels = ["NORMAL", "MODERATE", "HEAVY", "SEVERE"];
  const rank = Math.max(
    ...j.approaches.map((a) => levels.indexOf(a.congestion ?? "")),
  );
  return ["Normal", "Moderate", "Heavy", "Severe"][rank] ?? "Unrated";
}
export function useLive() {
  const [frame, update] = useState<Frame | null>(null);
  const [online, connected] = useState(false);
  const [message, alert] = useState("");
  const [busy, setBusy] = useState(false);
  const inFlight = useRef(false);
  useEffect(() => {
    let active = true,
      timer = 0,
      ws: WebSocket,
      backoff = 500;
    function connect() {
      let seq = -1;
      ws = new WebSocket(base.replace(/^http/, "ws") + "/ws");
      ws.onmessage = (e) => {
        if (!active) return;
        try {
          const f: Frame = JSON.parse(e.data);
          if (f.type !== "snapshot" || f.seq <= seq) return;
          seq = f.seq;
          backoff = 500;
          update(f);
          connected(true);
        } catch {
          ws.close();
        }
      };
      ws.onclose = () => {
        if (active) {
          connected(false);
          timer = window.setTimeout(connect, backoff);
          backoff = Math.min(5000, backoff * 2);
        }
      };
    }
    connect();
    return () => {
      active = false;
      clearTimeout(timer);
      ws.close();
    };
  }, []);
  async function send(kind: string, payload: Record<string, unknown> = {}) {
    if (!online || !frame || inFlight.current) return false;
    setBusy(true);
    inFlight.current = true;
    alert("");
    try {
      const r = await fetch(base + "/api/commands", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          run_id: frame.run_id,
          command_id: crypto.randomUUID(),
          kind,
          payload,
        }),
        signal: AbortSignal.timeout(8000),
      });
      if (!r.ok) {
        const error = await r.json();
        throw new Error(
          error.detail?.code?.replaceAll("_", " ") ?? "Command rejected",
        );
      }
      return true;
    } catch (e) {
      alert(e instanceof Error ? e.message : "Unable to send command");
      return false;
    } finally {
      setBusy(false);
      inFlight.current = false;
    }
  }
  return { frame, online, send, busy, message, alert };
}
