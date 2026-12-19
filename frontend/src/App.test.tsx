import { render, screen } from "@testing-library/react";
import { expect, test } from "vitest";
import App from "./App";

test("renders the foundation heading and milestone", () => {
  render(<App />);
  expect(
    screen.getByRole("heading", { name: "TrafficMind", level: 1 }),
  ).toBeVisible();
  expect(screen.getByText("M01 foundation")).toBeVisible();
});
