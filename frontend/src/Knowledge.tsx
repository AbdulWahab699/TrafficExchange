import { useEffect, useState, useRef } from "react";
import {
  LayoutGrid,
  Database,
  GitFork,
  ChevronLeft,
  ChevronRight,
} from "lucide-react";
import { Editor, Pick, Toggle } from "./Editor";
import {
  api,
  categories,
  fresh,
  sorted,
  problem,
  type Category,
  type Rule,
  type List,
} from "./rules";
import "./knowledge.css";

const tabs: Record<string, string> = {
  "": "All rules",
  traffic_analysis: "Traffic Analysis",
  signal_management: "Signal Mgmt",
  emergency_management: "Emergency",
  incident_management: "Incident",
};
type Confirm = { title: string; label: string; go: () => void };
type Change = {
  id: string;
  revision: number;
  rule: Rule | null;
  warnings: string[];
  enabled_count: number;
};
function Confirmation({
  dialog,
  close,
}: {
  dialog: Confirm;
  close: () => void;
}) {
  const ref = useRef<HTMLDialogElement>(null);
  useEffect(() => {
    const el = ref.current!;
    el.showModal();
    return () => el.close();
  }, []);
  return (
    <dialog ref={ref} onCancel={close} aria-label={dialog.title}>
      <section>
        <h2>{dialog.title}</h2>
        <footer>
          <button onClick={close}>Cancel</button>
          <button
            className="confirm"
            onClick={() => {
              close();
              dialog.go();
            }}
          >
            {dialog.label}
          </button>
        </footer>
      </section>
    </dialog>
  );
}
export default function Knowledge({
  back,
  inspector,
  live,
  online,
  seq,
  time,
}: {
  back: () => void;
  inspector: () => void;
  live?: number;
  online: boolean;
  seq?: number;
  time?: number;
}) {
  const [db, set] = useState<List | null>(null),
    [draft, edit] = useState<Rule | null>(null);
  const [error, report] = useState(""),
    [busy, lock] = useState(false),
    [dialog, ask] = useState<Confirm | null>(null);
  const [page, move] = useState(1),
    [search, find] = useState(""),
    [category, tab] = useState(""),
    [priority, rank] = useState(""),
    [enabled, filter] = useState("");
  const [refresh, reload] = useState(0);
  const original = draft?.id ? db?.items.find((r) => r.id === draft.id) : null;
  const dirty = !!draft && JSON.stringify(draft) !== JSON.stringify(original);
  const stale = !!db && live !== undefined && live > db.revision;
  const blocked = busy || !db || !online || stale;
  const id = draft?.id;
  useEffect(() => {
    const controller = new AbortController();
    api<List>("GET", "?page_size=420", undefined, controller.signal)
      .then((data) => {
        if (controller.signal.aborted) return;
        data.items = sorted(data.items);
        set(data);
        edit(data.items.find((x) => x.id === "R267") ?? data.items[0] ?? null);
        report("");
      })
      .catch((e) => {
        if (!controller.signal.aborted) report(problem(e));
      });
    return () => controller.abort();
  }, [refresh]);
  useEffect(() => {
    if (!dirty && !busy) return;
    const warn = (e: BeforeUnloadEvent) => {
      e.preventDefault();
      e.returnValue = true;
    };
    window.addEventListener("beforeunload", warn);
    return () => window.removeEventListener("beforeunload", warn);
  }, [dirty, busy]);
  const all = db?.items ?? [];
  const rows = all.filter(
    (r) =>
      (!category || category === r.category) &&
      (!priority || r.priority === Number(priority)) &&
      (!enabled || String(r.enabled) === enabled) &&
      (r.id + " " + r.name).toLowerCase().includes(search.trim().toLowerCase()),
  );
  const total = Math.max(1, Math.ceil(rows.length / 9)),
    current = Math.min(page, total),
    start = (current - 1) * 9;
  function guard(go: () => void) {
    if (busy) return;
    if (dirty) ask({ title: "Discard unsaved changes?", label: "Discard", go });
    else go();
  }
  function clearFilters() {
    find("");
    tab("");
    rank("");
    filter("");
    move(1);
  }
  function retry() {
    guard(() => {
      set(null);
      edit(null);
      report("");
      clearFilters();
      reload((n) => n + 1);
    });
  }
  async function write(method: string, r: Rule, toggle = false) {
    if (!db || blocked) return;
    lock(true);
    report("");
    try {
      const change = await api<Change>(method, r.id ? "/" + r.id : "", {
        expected_revision: db.revision,
        ...(method === "DELETE"
          ? { confirmed: true }
          : { draft: toggle ? { enabled: !r.enabled } : r }),
      });
      const items = sorted(
        all
          .filter((x) => x.id !== change.id)
          .concat(change.rule ? [change.rule] : []),
      );
      set({
        items,
        revision: change.revision,
        enabled_count: change.enabled_count,
        total: items.length,
        warnings: change.warnings,
      });
      if (!toggle || id === r.id) edit(change.rule);
      else if (dirty) edit(original ?? null);
      if (method === "POST") {
        clearFilters();
        move(1 + Math.floor(items.findIndex((x) => x.id === change.id) / 9));
      }
    } catch (e) {
      report(problem(e));
    } finally {
      lock(false);
    }
  }
  const notice = !online
    ? "Disconnected · changes unavailable"
    : error ||
      (stale
        ? "A newer revision is available."
        : db?.warnings.length
          ? "Fewer than 400 rules enabled."
          : "");
  return (
    <main
      className="stage kb"
      data-seq={seq}
      data-time={time}
      data-revision={db?.revision}
      data-enabled={db?.enabled_count}
    >
      <div className="sheet">
        <div />
        <div />
      </div>
      <div className="logo" aria-label="TrafficMind">
        <svg viewBox="0 0 24 28">
          <path d="M2 2H22V9H15V21H9V9H2Z" fill="#101010" />
          <path d="M12 10V20" stroke="white" />
          <circle cx="12" cy="24" r="2.1" fill="#ff6000" />
        </svg>
      </div>
      <header className="khead">
        <h1>Knowledge Base</h1>
        <button
          disabled={blocked || all.length >= 420}
          className="orange"
          onClick={() =>
            guard(() =>
              edit(fresh((category || "traffic_analysis") as Category)),
            )
          }
        >
          + New rule
        </button>
      </header>
      <nav aria-label="Pages">
        <button aria-label="Command Center" onClick={() => guard(back)}>
          <LayoutGrid />
        </button>
        <button aria-label="Knowledge Base" aria-current="page">
          <Database />
        </button>
        <button
          onClick={() => guard(inspector)}
          aria-label="AI Inspector"
          title="AI Inspector"
        >
          <GitFork />
        </button>
      </nav>
      <div className="identity">AW</div>
      <section className="catalog" aria-label="Rule library">
        <div className="tabs">
          {Object.entries(tabs).map(([k, v]) => (
            <button
              key={k}
              aria-pressed={category === k}
              onClick={() => {
                tab(k);
                move(1);
              }}
            >
              {v} {db ? all.filter((r) => !k || r.category === k).length : "—"}
            </button>
          ))}
        </div>
        <div className="filters">
          <input
            type="search"
            value={search}
            aria-label="Search rules"
            placeholder="Search by rule ID or name"
            onChange={(e) => {
              find(e.target.value);
              move(1);
            }}
          />
          <Pick
            label="Priority filter"
            value={priority}
            arrow
            options={[
              "",
              ...Array.from({ length: 100 }, (_, i) => String(i + 1)),
            ]}
            caption={(v) => (v ? "Priority " + v : "Priority")}
            onPick={(v) => {
              rank(v);
              move(1);
            }}
          />
          <Pick
            label="Enabled filter"
            arrow
            value={enabled}
            options={["", "true", "false"]}
            caption={(v) =>
              v === "true"
                ? "Enabled only (" + (db?.enabled_count ?? 0) + ")"
                : v === "false"
                  ? "Disabled (" + (all.length - (db?.enabled_count ?? 0)) + ")"
                  : "Enabled"
            }
            onPick={(v) => {
              filter(v);
              move(1);
            }}
          />
        </div>
        <div className="columns">
          <span>Rule ID</span>
          <span>Rule name</span>
          <span>Category</span>
          <span>Priority</span>
          <span>Status</span>
        </div>
        <div className="tablebody">
          {rows.slice(start, start + 9).map((r) => (
            <div
              className="krow"
              key={r.id}
              data-id={r.id}
              data-active={r.id === id}
            >
              <button
                className="cells"
                title={r.name}
                onClick={() => {
                  if (r.id !== id) guard(() => edit(r));
                }}
              >
                <b>{r.id}</b>
                <span>{r.name}</span>
                <span>{categories[r.category]}</span>
                <time>{r.priority}</time>
              </button>
              <Toggle
                label={"Toggle " + r.id}
                enabled={r.enabled}
                disabled={blocked}
                click={() => guard(() => void write("PUT", r, true))}
              />
            </div>
          ))}
          {!rows.length && (
            <p>
              {db
                ? "No matching rules"
                : error
                  ? "Unable to load rules"
                  : "Loading rules…"}
            </p>
          )}
        </div>
        <div className="pager">
          <span>
            {rows.length ? start + 1 : 0}–{Math.min(start + 9, rows.length)} of{" "}
            {rows.length}
          </span>
          <button
            aria-label="Previous page"
            disabled={current === 1}
            onClick={() => move(current - 1)}
          >
            <ChevronLeft />
          </button>
          {Array.from({ length: total }, (_, i) => i + 1).map((n) =>
            n === 1 ||
            n === total ||
            Math.abs(n - current) <= 1 ||
            (current === 1 && n === 3) ? (
              <button
                key={n}
                aria-current={n === current ? "page" : undefined}
                onClick={() => move(n)}
              >
                {n}
              </button>
            ) : (n === current + 2 && current !== 1) ||
              n === current - 2 ||
              (n === 4 && current === 1) ? (
              <span key={n}>…</span>
            ) : null,
          )}
          <button
            aria-label="Next page"
            disabled={current === total}
            onClick={() => move(current + 1)}
          >
            <ChevronRight />
          </button>
        </div>
        <div className="knotice" role="status">
          {notice ? (
            <>
              {notice} {online && <button onClick={retry}>Reload rules</button>}
            </>
          ) : busy ? (
            "Saving…"
          ) : null}
        </div>
      </section>
      {draft ? (
        <Editor
          key={id ?? "new"}
          rule={draft}
          edit={edit}
          revision={db!.revision}
          disabled={blocked}
          dirty={dirty}
          close={() => guard(() => edit(null))}
          save={() =>
            ask({
              title: id ? "Save changes to " + id + "?" : "Create this rule?",
              label: id ? "Save" : "Create",
              go: () => void write(id ? "PUT" : "POST", draft),
            })
          }
          remove={() =>
            ask({
              title: "Delete " + id + " permanently?",
              label: "Delete",
              go: () => void write("DELETE", draft),
            })
          }
        />
      ) : (
        <div className="editor empty">Select a rule or create a new one.</div>
      )}
      {dialog && <Confirmation dialog={dialog} close={() => ask(null)} />}
    </main>
  );
}
