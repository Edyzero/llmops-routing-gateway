import { useState, useEffect } from "react";
import {
  AreaChart,
  Area,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
  CartesianGrid,
  PieChart,
  Pie,
  Cell,
} from "recharts";
import {
  Activity,
  DatabaseZap,
  Timer,
  Coins,
  ArrowUpRight,
  Search,
} from "lucide-react";
import { type Props } from "./main";
import {
  type State,
  type Trace,
  series,
  summarize,
  pct,
  money,
  ms,
  hit,
} from "./data";
export const colors = ["#087e73", "#6978df", "#eda448", "#b077be", "#95a4b7"];
export function Health({ state }: { state: State }) {
  return (
    <div className="health">
      {Object.entries(state.breakers).map(([tier, status]) => (
        <div key={tier}>
          <span className="capitalize">{tier}</span>
          <span
            className={
              "badge " +
              (status === "CLOSED" ? "" : status === "OPEN" ? "red" : "amber")
            }
          >
            ● {status}
          </span>
        </div>
      ))}
    </div>
  );
}
export function Overview({ state }: { state: State }) {
  const rows = state.traces;
  const { cost, saved, ratio, p50, p95 } = summarize(rows);
  const [metric, setMetric] = useState("latency");
  const points = series(rows);
  const tiers = [...new Set(rows.map((r) => r.tier || "unassigned"))].map(
    (name) => ({
      name,
      value: rows.filter((r) => (r.tier || "unassigned") === name).length,
    }),
  );
  const stats = [
    [
      Activity,
      "Requests",
      rows.length,
      rows.filter((r) => r.status >= 400).length + " errors",
    ],
    [Coins, "Simulated spend", money(cost), money(saved) + " saved"],
    [
      DatabaseZap,
      "Cache hit rate",
      pct(ratio),
      rows.filter(hit).length + " hits",
    ],
    [Timer, "Median latency", ms(p50), "p95 · " + ms(p95)],
  ] as const;
  return (
    <>
      <div className="stats">
        {stats.map(([Icon, title, value, detail]) => (
          <article key={title}>
            <div className="row">
              <Icon size={17} color="#087e73" />
              {title}
            </div>
            <b>{rows.length ? value : "—"}</b>
            <small>{detail}</small>
          </article>
        ))}
      </div>
      <div className="split">
        <article>
          <div className="row justify-between">
            <h2>Request trends</h2>
            <div className="tabs">
              {["latency", "cost"].map((m) => (
                <button
                  key={m}
                  className={metric === m ? "chosen" : ""}
                  onClick={() => setMetric(m)}
                >
                  {m}
                </button>
              ))}
            </div>
          </div>
          <p>
            Last {rows.length} requests ·{" "}
            {metric === "latency"
              ? "p50 and p95 in ms"
              : "simulated USD per group"}
          </p>
          {rows.length ? (
            <ResponsiveContainer width="100%" height={215}>
              <AreaChart
                data={points}
                margin={{ top: 20, left: -15, right: 15 }}
              >
                <defs>
                  <linearGradient id="fill" x1="0" y1="0" x2="0" y2="1">
                    <stop offset="0%" stopColor={colors[0]} stopOpacity=".24" />
                    <stop
                      offset="100%"
                      stopColor={colors[0]}
                      stopOpacity=".01"
                    />
                  </linearGradient>
                </defs>
                <CartesianGrid vertical={false} strokeDasharray="4 4" />
                <XAxis dataKey="request" axisLine={false} tickLine={false} />
                <YAxis
                  width={metric === "cost" ? 100 : 65}
                  axisLine={false}
                  tickLine={false}
                />
                <Tooltip labelFormatter={(v) => "Through request " + v} />
                {metric === "latency" && (
                  <Area
                    dataKey="p95"
                    stroke={colors[1]}
                    strokeWidth={2}
                    fill={colors[1]}
                    fillOpacity={0.06}
                    isAnimationActive={false}
                  />
                )}
                <Area
                  dataKey={metric === "latency" ? "p50" : "cost"}
                  fill="url(#fill)"
                  stroke={colors[0]}
                  strokeWidth={2}
                  isAnimationActive={false}
                />
              </AreaChart>
            </ResponsiveContainer>
          ) : (
            <Empty />
          )}
        </article>
        <article>
          <h2>Model distribution</h2>
          {rows.length ? (
            <>
              <ResponsiveContainer width="100%" height={160}>
                <PieChart>
                  <Pie
                    data={tiers}
                    dataKey="value"
                    innerRadius={52}
                    outerRadius={70}
                    paddingAngle={2}
                    stroke="none"
                    isAnimationActive={false}
                  >
                    {tiers.map((t, i) => (
                      <Cell key={t.name} fill={colors[i % 5]} />
                    ))}
                  </Pie>
                  <Tooltip />
                </PieChart>
              </ResponsiveContainer>
              <div className="flex flex-wrap gap-x-6 gap-y-1 justify-center">
                {tiers.map((t, i) => (
                  <span className="capitalize" key={t.name}>
                    <span style={{ color: colors[i % 5] }}>●</span> {t.name}{" "}
                    <strong>{pct(t.value / rows.length)}</strong>
                  </span>
                ))}
              </div>
            </>
          ) : (
            <Empty />
          )}
        </article>
      </div>
      <article className="breakers">
        <h2>Circuit breakers</h2>
        <Health state={state} />
      </article>
      <article>
        <div className="row justify-between">
          <h2>Recent requests</h2>
          <a href="/traces">
            All traces <ArrowUpRight size={15} />
          </a>
        </div>
        <Log rows={rows.slice(0, 6)} />
      </article>
    </>
  );
}
function Empty() {
  return (
    <p className="py-10">
      No requests yet. <a href="/playground">Open playground →</a>
    </p>
  );
}
function Log({ rows }: { rows: Trace[] }) {
  return rows.length ? (
    <div className="scroll">
      <table>
        <thead>
          <tr>
            {[
              "Trace ID",
              "Time",
              "Tenant",
              "Status",
              "Tier",
              "Cache",
              "Latency",
              "Sim. cost",
            ].map((h) => (
              <th key={h}>{h}</th>
            ))}
          </tr>
        </thead>
        <tbody>
          {rows.map((t) => (
            <tr key={t.id}>
              <td>
                <a
                  className="font-mono"
                  href={"/traces?id=" + encodeURIComponent(t.id)}
                >
                  {t.id.slice(0, 12)}
                </a>
              </td>
              <td>{new Date(t.created).toLocaleTimeString()}</td>
              <td>{t.tenant}</td>
              <td>
                <span className={"badge " + (t.status >= 400 ? "red" : "")}>
                  {t.status}
                </span>
              </td>
              <td>
                {t.tier}
                {t.escalated ? " ↑" : ""}
              </td>
              <td>{t.cache}</td>
              <td>{ms(t.latency_ms)}</td>
              <td>{money(t.cost_usd)}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  ) : (
    <p className="py-6">No matching traces</p>
  );
}
export function Traces({ state, api }: Props) {
  const [query, setQuery] = useState("");
  const [filter, setFilter] = useState("All events");
  const id = new URLSearchParams(location.search).get("id");
  const [trace, setTrace] = useState<Trace>();
  const [error, setError] = useState("");
  useEffect(() => {
    if (id)
      api<Trace>("traces/" + encodeURIComponent(id))
        .then(setTrace)
        .catch((e) => setError(e.message));
  }, [id, api]);
  const filters: Record<string, (r: Trace) => boolean> = {
    "All events": () => true,
    "Cache hit": hit,
    Escalated: (r) => r.escalated,
    "PII redacted": (r) => r.pii_redacted,
    Injection: (r) => r.injection,
    Errors: (r) => r.status >= 400,
  };
  const rows = state.traces.filter(
    (r) =>
      filters[filter](r) &&
      [r.tenant, r.id, r.status, r.tier, r.cache, r.policy]
        .join(" ")
        .toLowerCase()
        .includes(query.toLowerCase()),
  );
  const end = Math.max(
    1,
    ...(trace?.spans || []).map((s) => s.start_ms + s.duration_ms),
  );
  return (
    <>
      {error && <p role="alert">{error}</p>}
      {trace && (
        <article>
          <div className="row justify-between">
            <h2>Span waterfall</h2>
            <a href="/traces">Close ×</a>
          </div>
          <p className="font-mono break-all">{id}</p>
          <p>
            {trace.policy} · {trace.reason} · {trace.tokens} tokens
          </p>
          <div className="my-5">
            {trace.spans?.map((span, i) => (
              <div className="span" key={i}>
                <span>{span.name}</span>
                <div className="track">
                  <div
                    style={{
                      marginLeft: pct(span.start_ms / end),
                      width: pct(span.duration_ms / end),
                      background: colors[i % 5],
                    }}
                  />
                </div>
                {ms(span.duration_ms)}
              </div>
            ))}
          </div>
          <div className="pair">
            <div>
              Input<pre>{trace.input}</pre>
            </div>
            <div>
              Output<pre>{trace.output}</pre>
            </div>
          </div>
        </article>
      )}
      <article>
        <div className="row">
          <Search size={17} />
          <input
            aria-label="Search"
            placeholder="Trace ID, tenant, status, tier or policy"
            value={query}
            onChange={(e) => setQuery(e.target.value)}
          />
          <select
            aria-label="Event"
            value={filter}
            onChange={(e) => setFilter(e.target.value)}
          >
            {Object.keys(filters).map((v) => (
              <option key={v}>{v}</option>
            ))}
          </select>
        </div>
        <Log rows={rows} />
      </article>
    </>
  );
}
