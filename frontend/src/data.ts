export type Trace = {
  id: string;
  created: string;
  tenant: string;
  status: number;
  tier: string;
  policy: string;
  reason: string;
  cache: string;
  escalated: boolean;
  pii_redacted: boolean;
  injection: boolean;
  latency_ms: number;
  cost_usd: number;
  saved_usd: number;
  input: string;
  output: string;
  tokens: number;
  spans?: { name: string; start_ms: number; duration_ms: number }[];
};
export type State = {
  mode: string;
  policy: string;
  threshold: number;
  breakers: Record<string, string>;
  faults: Record<string, string>;
  chaos_enabled: boolean;
  quota: {
    rpm: number;
    tpm: number;
    daily_usd: number;
    spent_usd: number;
    daily_tokens: number;
    used_tokens: number;
  };
  cache: Record<string, string | number>[];
  traces: Trace[];
};
export const policies = [
  "static_fast",
  "static_strong",
  "heuristic_router",
  "learned_cascade_router",
];
export const money = (n: number) => "$" + n.toFixed(6);
export const ms = (n: number) =>
  n.toLocaleString("en-US", { maximumFractionDigits: 2 }) + " ms";
export const pct = (n: number) => (n * 100).toFixed(1) + "%";
export const hit = (t: Trace) =>
  ["exact", "semantic", "hit"].includes(t.cache.toLowerCase());
export function p(values: number[], q: number) {
  return (
    [...values].sort((a, b) => a - b)[Math.ceil(values.length * q) - 1] ?? 0
  );
}
export function summarize(traces: Trace[]) {
  const times = traces.map((t) => t.latency_ms);
  return {
    cost: traces.reduce((a, t) => a + t.cost_usd, 0),
    saved: traces.reduce((a, t) => a + t.saved_usd, 0),
    ratio: traces.filter(hit).length / (traces.length || 1),
    p50: p(times, 0.5),
    p95: p(times, 0.95),
  };
}
export function series(traces: Trace[]) {
  const rows = [...traces].reverse();
  const size = Math.ceil(rows.length / 40) || 1;
  return Array.from({ length: Math.ceil(rows.length / size) }, (_, i) => {
    const chunk = rows.slice(i * size, (i + 1) * size);
    const { p50, p95, cost } = summarize(chunk);
    return {
      request: Math.min(rows.length, (i + 1) * size),
      p50,
      p95,
      cost: Number(cost.toFixed(8)),
    };
  });
}
