import { expect, test } from "vitest";
import { p, series, summarize, type Trace } from "./data";
test("nearest rank includes the tail below 20 requests", () => {
  expect(p([9, 3, 1, 4], 0.5)).toBe(3);
  expect(p([9, 3, 1, 4], 0.95)).toBe(9);
  expect(p([], 0.95)).toBe(0);
});
test("bypass counts in traffic and chart runs oldest first", () => {
  const traces = ["bypass", "exact", "semantic", "miss"].map(
    (cache, i) =>
      ({ cache, latency_ms: i, cost_usd: 0, saved_usd: 0 }) as Trace,
  );
  expect(summarize(traces).ratio).toBe(0.5);
  expect(series(traces).map((x) => x.p50)).toEqual([3, 2, 1, 0]);
  expect(traces[0].cache).toBe("bypass");
});
