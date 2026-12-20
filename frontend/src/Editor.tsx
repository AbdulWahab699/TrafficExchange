import { X, ChevronDown } from "lucide-react";
import { useState, useEffect } from "react";
import {
  api,
  categories,
  outputs,
  fields,
  specs,
  printRule,
  term,
  problem,
  type Rule,
  type Term,
  type Value,
} from "./rules";

export function Toggle({
  label,
  enabled,
  click,
  disabled,
}: {
  label: string;
  enabled: boolean;
  click: () => void;
  disabled?: boolean;
}) {
  return (
    <button
      className="ktoggle"
      role="switch"
      aria-label={label}
      aria-checked={enabled}
      disabled={disabled}
      onClick={click}
    >
      <span />
    </button>
  );
}
export function Pick({
  label,
  value,
  options,
  onPick,
  caption,
  arrow = false,
  disabled = false,
}: {
  label: string;
  value: string;
  options: string[];
  onPick: (v: string) => void;
  caption?: (s: string) => string;
  arrow?: boolean;
  disabled?: boolean;
}) {
  const display = (s: string) => (caption ? caption(s) : s);
  return (
    <label className="pick">
      {display(value)}
      {arrow && <ChevronDown />}
      <select
        aria-label={label}
        disabled={disabled}
        value={value}
        onChange={(e) => onPick(e.target.value)}
      >
        {options.map((k) => (
          <option key={k} value={k}>
            {display(k)}
          </option>
        ))}
      </select>
    </label>
  );
}
function Entry({
  value,
  onValue,
  label,
  fact,
}: {
  value: Value;
  onValue: (v: Value) => void;
  label: string;
  fact: string;
}) {
  const s = specs[fact]!;
  if (s.kind === "bool" || s.kind === "enum")
    return (
      <Pick
        label={label}
        value={String(value)}
        options={s.kind === "bool" ? ["true", "false"] : s.choices}
        caption={(v) => (v === "true" ? "True" : v === "false" ? "False" : v)}
        onPick={(v) => onValue(s.kind === "bool" ? v === "true" : v)}
      />
    );
  return (
    <input
      className="num"
      aria-label={label}
      style={{ width: Math.max(34, String(value).length * 7 + 20) + "rem" }}
      type="number"
      value={value as number}
      min={s.min}
      max={s.max ?? undefined}
      step={s.kind === "int" ? 1 : "any"}
      onChange={(e) =>
        onValue(e.target.value === "" ? "" : Number(e.target.value))
      }
    />
  );
}
function Lines({
  action,
  rule,
  patch,
}: {
  action: boolean;
  rule: Rule;
  patch: (p: Partial<Rule>) => void;
}) {
  const key = action ? "actions" : "conditions",
    rows = rule[key],
    title = action ? "action" : "condition",
    names = action ? outputs : fields;
  function change(i: number, t: Term) {
    patch({ [key]: rows.map((x, j) => (j === i ? t : x)) });
  }
  return (
    <section className={action ? "lines then" : "lines"}>
      <strong>{action ? "THEN" : "IF"}</strong>
      {rows.map((t, i) => {
        const tag = title + " " + (i + 1);
        return (
          <div key={i}>
            {i > 0 && !action && (
              <Pick
                label={"Logic " + i}
                value={rule.logic}
                options={["AND", "OR"]}
                onPick={(v) => patch({ logic: v as Rule["logic"] })}
                arrow
              />
            )}
            <div className="term">
              <Pick
                label={tag + " fact"}
                value={t.fact}
                options={names}
                onPick={(v) => change(i, term(v, action))}
              />
              {action ? (
                <span>=</span>
              ) : (
                <Pick
                  label={tag + " operator"}
                  value={t.operator!}
                  options={specs[t.fact]!.ops}
                  onPick={(v) => change(i, { ...t, operator: v })}
                />
              )}
              <Entry
                value={t.value}
                fact={t.fact}
                label={tag + " value"}
                onValue={(v) => change(i, { ...t, value: v })}
              />
              {rows.length > 1 && (
                <button
                  title={"Remove " + tag}
                  aria-label={"Remove " + tag}
                  onClick={() =>
                    patch({ [key]: rows.filter((_, j) => j !== i) })
                  }
                >
                  <X />
                </button>
              )}
            </div>
          </div>
        );
      })}
      {rows.length < (action ? 4 : 8) && (
        <button
          className="add"
          onClick={() =>
            patch({
              [key]: [
                ...rows,
                term(
                  names.find((n) => !rows.some((t) => t.fact === n))!,
                  action,
                ),
              ],
            })
          }
        >
          + Add {title}
        </button>
      )}
    </section>
  );
}
export function Editor({
  rule,
  edit,
  save,
  remove,
  close,
  revision,
  dirty,
  disabled,
}: {
  rule: Rule;
  edit: (r: Rule) => void;
  save: () => void;
  remove: () => void;
  close: () => void;
  revision: number;
  dirty: boolean;
  disabled: boolean;
}) {
  const [status, set] = useState<{
    rule: Rule;
    rev: number;
    error: string;
  } | null>(null);
  const patch = (p: Partial<Rule>) => edit({ ...rule, ...p });
  useEffect(() => {
    const controller = new AbortController();
    const timer = setTimeout(async () => {
      let error = "";
      try {
        if (!rule.name.trim()) throw Error("Enter a rule name.");
        if (
          rule.priority === "" ||
          [...rule.conditions, ...rule.actions].some((t) => t.value === "")
        )
          throw Error("Fill in every value.");
        await api(
          "POST",
          "/validate",
          { draft: rule, id: rule.id, expected_revision: revision, facts: {} },
          controller.signal,
        );
      } catch (e) {
        error = problem(e);
      }
      if (!controller.signal.aborted) set({ rule, rev: revision, error });
    }, 250);
    return () => {
      controller.abort();
      clearTimeout(timer);
    };
  }, [rule, revision]);
  const pending = status?.rule !== rule || status?.rev !== revision;
  return (
    <div className="editor">
      <header>
        <h2>
          {rule.id ? (
            <>
              Edit rule <b>{rule.id}</b>
            </>
          ) : (
            "New rule"
          )}
        </h2>
        <button aria-label="Close editor" onClick={close}>
          <X />
        </button>
      </header>
      <fieldset key={rule.id ?? "new"} disabled={disabled}>
        <input
          className="rname"
          aria-label="Rule name"
          placeholder="Rule name"
          value={rule.name}
          maxLength={120}
          onChange={(e) => patch({ name: e.target.value })}
        />
        <div className="props">
          <Pick
            label="Rule category"
            arrow
            disabled={!!rule.id}
            value={rule.category}
            options={Object.keys(categories)}
            caption={(v) => categories[v as Rule["category"]]}
            onPick={(v) => patch({ category: v as Rule["category"] })}
          />
          <label className="priority">
            Priority{" "}
            <input
              aria-label="Rule priority"
              type="number"
              min="1"
              max="100"
              value={rule.priority}
              onChange={(e) =>
                patch({
                  priority: e.target.value === "" ? "" : +e.target.value,
                })
              }
            />
          </label>
          <span>Enabled</span>
          <Toggle
            label="Rule enabled"
            enabled={rule.enabled}
            click={() => patch({ enabled: !rule.enabled })}
          />
        </div>
        <Lines action={false} rule={rule} patch={patch} />
        <Lines action rule={rule} patch={patch} />
        <pre>{printRule(rule)}</pre>
        <p
          className={pending ? "checking" : status.error ? "invalid" : "valid"}
          role="status"
        >
          {pending
            ? "Checking rule…"
            : status.error || (
                <>
                  {" "}
                  <span>✓</span> Valid rule
                </>
              )}
        </p>
      </fieldset>
      <footer>
        <button
          className="save"
          disabled={!dirty || disabled || pending || !!status?.error}
          onClick={save}
        >
          {rule.id ? "Save changes" : "Create rule"}
        </button>
        <button onClick={close}>Cancel</button>
        {rule.id && (
          <button className="remove" disabled={disabled} onClick={remove}>
            Delete rule
          </button>
        )}
      </footer>
    </div>
  );
}
