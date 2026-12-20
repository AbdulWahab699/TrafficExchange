export type Point = [number, number];
export type Segment = {
  from: Point;
  to: Point;
  direction: string;
  label: string;
};
export const centers: Record<string, Point> = {
  "I-01": [356.7, 233.7],
  "I-02": [679.3, 233.7],
  "I-03": [356.7, 496.5],
  "I-04": [679.3, 496.5],
};
export const roads: Record<string, Segment> = {};
export const outbound: string[] = [];
for (const [a, b, d, dx, dy] of [
  [1, 2, "EB", 1, 0],
  [2, 1, "WB", -1, 0],
  [3, 4, "EB", 1, 0],
  [4, 3, "WB", -1, 0],
  [1, 3, "SB", 0, 1],
  [3, 1, "NB", 0, -1],
  [2, 4, "SB", 0, 1],
  [4, 2, "NB", 0, -1],
] as const) {
  let prev = "IN",
    last: Point = [0, 0];
  for (const n of [a, b]) {
    const id = "I-0" + n,
      short = "I0" + n,
      [x, y] = centers[id]!;
    const start: Point = [x - 16 * dy - 34 * dx, y + 15 * dx - 34 * dy];
    const end: Point = [x - 16 * dy + 34 * dx, y + 15 * dx + 34 * dy];
    const key = prev + "_" + short + "_" + d;
    if (prev === "IN")
      last = dx ? [dx > 0 ? 12 : 901, start[1]] : [start[0], dy > 0 ? 12 : 664];
    else outbound.push(key);
    roads[key] = {
      from: last,
      to: start,
      direction: d,
      label: prev.replace("I0", "I-0") + " → " + id + " · " + d,
    };
    roads["X_" + id + "_" + d] = {
      from: start,
      to: end,
      direction: d,
      label: id,
    };
    prev = short;
    last = end;
  }
  const key = prev + "_OUT_" + d;
  roads[key] = {
    from: last,
    to: dx ? [dx > 0 ? 901 : 12, last[1]] : [last[0], dy > 0 ? 664 : 12],
    direction: d,
    label: prev.replace("I0", "I-0") + " → Exit · " + d,
  };
  outbound.push(key);
}
roads.HOSPITAL = {
  from: [699, 248.7],
  to: [699, 356],
  direction: "SB",
  label: "Hospital · East entrance",
};
roads.HOSPITAL_NB = {
  from: [695.3, 210],
  to: [810, 210],
  direction: "EB",
  label: "Hospital · North entrance",
};
outbound.push("HOSPITAL", "HOSPITAL_NB");
export function project(lane: string, p: number, route: string): Point {
  const r = roads[lane]!;
  const [x, y] = r.from;
  let [u, v] = r.to;
  if (lane === "X_I-02_EB" && route === "HOSPITAL") u = 699;
  if (lane === "X_I-02_NB" && route === "HOSPITAL_NB") v = 210;
  return [x + (u - x) * p, y + (v - y) * p];
}
