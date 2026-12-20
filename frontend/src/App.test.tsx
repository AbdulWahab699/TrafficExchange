import { expect, test } from "vitest";
import { project, roads, outbound } from "./roads";
import { clock } from "./live";
test("network connectors and simulation clock", () => {
  expect(outbound).toHaveLength(18);
  for (const [lane, route] of [
    ["X_I-02_EB", "HOSPITAL"],
    ["X_I-02_NB", "HOSPITAL_NB"],
  ] as const) {
    expect(project(lane, 1, route)).toEqual(roads[route]!.from);
  }
  expect(clock(0)).toBe("08:42:16");
  expect(clock(86400)).toBe(clock(0));
});
