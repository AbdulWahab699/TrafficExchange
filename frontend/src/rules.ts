import { base } from "./live";
import facts from "./facts.json";
export type Value = boolean | string | number;
export type Term = {
  fact: string;
  value: Value;
  operator?: string;
  type?: "SET_FACT";
};
export const categories = {
  traffic_analysis: "Traffic Analysis",
  signal_management: "Signal Management",
  emergency_management: "Emergency Management",
  incident_management: "Incident Management",
};
export type Category = keyof typeof categories;
export type Rule = {
  id?: string;
  name: string;
  category: Category;
  priority: number | "";
  enabled: boolean;
  logic: "AND" | "OR";
  conditions: Term[];
  actions: Term[];
  scope: "approach";
  explanation?: string;
};
export type List = {
  revision: number;
  total: number;
  enabled_count: number;
  items: Rule[];
  warnings: string[];
};
export const featured = "R012 R054 R101 R138 R241 R267 R318 R351 R366".split(
  " ",
);
function order(r: Rule) {
  const i = featured.indexOf(r.id ?? "");
  return i < 0 ? 100 + Number(r.id?.slice(1)) : i;
}
export function sorted(items: Rule[]) {
  return [...items].sort((a, b) => order(a) - order(b));
}
export const specs: Record<
  string,
  {
    kind: string;
    min: number;
    max: number | null;
    choices: string[];
    ops: string[];
    write: boolean;
  }
> = facts;
export const fields = Object.keys(specs).sort();
export const outputs = fields.filter((f) => specs[f]!.write);
export function term(name: string, action = false): Term {
  const s = specs[name]!;
  const value = s.kind === "bool" ? true : (s.choices[0] ?? s.min);
  return action
    ? { fact: name, type: "SET_FACT", value }
    : { fact: name, operator: "==", value };
}
export function fresh(category: Category): Rule {
  return {
    name: "",
    category,
    priority: 50,
    enabled: true,
    logic: "AND",
    scope: "approach",
    conditions: [term("queue_length")],
    actions: [term("boost", true)],
  };
}
export function printRule(r: Rule) {
  return [
    ...r.conditions.map(
      (c, i) =>
        (i ? r.logic : "IF") +
        " " +
        c.fact +
        " " +
        c.operator +
        " " +
        String(c.value),
    ),
    ...r.actions.map(
      (a, i) => (i ? "AND" : "THEN") + " " + a.fact + " = " + String(a.value),
    ),
  ].join("\n");
}
export async function api<T>(
  method: string,
  path: string,
  body?: object,
  signal?: AbortSignal,
): Promise<T> {
  const res = await fetch(base + "/api/rules" + path, {
    method,
    headers: body ? { "Content-Type": "application/json" } : {},
    body: body ? JSON.stringify(body) : undefined,
    signal: signal ?? AbortSignal.timeout(15000),
  });
  const data = await res.json();
  if (!res.ok) {
    const detail = Array.isArray(data.detail) ? data.detail[0] : data.detail;
    const reason = String(detail?.code ?? "Request failed")
      .replaceAll("_", " ")
      .toLowerCase();
    throw Error(
      res.status === 409
        ? "Revision conflict. Reload the latest rules before saving."
        : (detail?.field ? detail.field + " · " : "") + reason,
    );
  }
  return data;
}
export const problem = (e: unknown) =>
  e instanceof Error ? e.message : "Request failed";
