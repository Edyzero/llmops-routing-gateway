import { useEffect, useState } from "react";
import {
  ResponsiveContainer,
  ScatterChart,
  Scatter,
  LineChart,
  Line,
  CartesianGrid,
  Tooltip,
  XAxis,
  YAxis,
  Legend,
} from "recharts";
import { type API } from "./main";
import { colors } from "./monitor";
import { ms, pct } from "./data";
type Report = {
  mode: string;
  policies: {
    policy: string;
    accuracy: number;
    p50_ms: number;
    p95_ms: number;
    usd_per_1k: number;
    escalation_rate: number;
  }[];
  neural_ablation?: {
    threshold: number;
    hit_rate: number;
    false_hit_rate: number;
    raw_false_hit_rate: number;
  }[];
  ablation: { threshold: number; hit_rate: number; false_hit_rate: number }[];
  gate: {
    passed: boolean;
    checks: {
      name: string;
      baseline: number;
      candidate: number;
      passed: boolean;
    }[];
  };
};
export function Evaluation({ api }: { api: API }) {
  const [report, setReport] = useState<Report>();
  const [metric, setMetric] = useState("usd_per_1k");
  const [error, setError] = useState("");
  useEffect(() => {
    api<Report>("reports")
      .then(setReport)
      .catch((e) => setError(String(e)));
  }, [api]);
  if (!report?.policies?.length)
    return (
      <article>
        {error || "No benchmark loaded. Run the benchmark to populate reports."}
      </article>
    );
  return (
    <>
      <div className="row">
        <span className="badge">{report.mode}</span>
        reports/pareto_benchmark.json
      </div>
      <div className="pair">
        <article>
          <h2>
            Accuracy vs.{" "}
            {metric === "usd_per_1k" ? "simulated USD / 1k" : "p95 latency"}
          </h2>
          <div className="tabs my-3">
            <button
              className={metric === "usd_per_1k" ? "chosen" : ""}
              onClick={() => setMetric("usd_per_1k")}
            >
              Cost
            </button>
            <button
              className={metric === "p95_ms" ? "chosen" : ""}
              onClick={() => setMetric("p95_ms")}
            >
              Latency
            </button>
          </div>
          <ResponsiveContainer width="100%" height={295}>
            <ScatterChart margin={{ right: 25, top: 12 }}>
              <CartesianGrid strokeDasharray="4 4" />
              <XAxis type="number" dataKey={metric} domain={["auto", "auto"]} />
              <YAxis
                type="number"
                dataKey="accuracy"
                domain={["auto", "auto"]}
                tickFormatter={pct}
              />
              <Tooltip />
              <Legend height={58} wrapperStyle={{ paddingTop: 10 }} />
              {report.policies.map((r, i) => (
                <Scatter
                  key={r.policy}
                  name={r.policy}
                  data={[r]}
                  fill={colors[i]}
                  isAnimationActive={false}
                />
              ))}
            </ScatterChart>
          </ResponsiveContainer>
        </article>
        <article>
          <h2>Semantic cache calibration</h2>
          <p className="my-4">
            {report.neural_ablation?.length ? "MiniLM" : "Lexical"} · Hit rates
            by cosine threshold
          </p>
          <ResponsiveContainer width="100%" height={295}>
            <LineChart
              data={
                report.neural_ablation?.length
                  ? report.neural_ablation
                  : report.ablation
              }
              margin={{ right: 18, top: 12 }}
            >
              <CartesianGrid strokeDasharray="4 4" />
              <XAxis dataKey="threshold" />
              <YAxis domain={[0, 1]} tickFormatter={pct} />
              <Tooltip />
              <Legend height={58} wrapperStyle={{ paddingTop: 10 }} />
              <Line
                dataKey="hit_rate"
                name="Hit"
                stroke={colors[0]}
                strokeWidth={3}
                isAnimationActive={false}
              />
              <Line
                dataKey="false_hit_rate"
                name="False hit"
                stroke="#cc4756"
                strokeWidth={3}
                isAnimationActive={false}
              />
              {report.neural_ablation?.length ? (
                <Line
                  dataKey="raw_false_hit_rate"
                  name="Unguarded false hit"
                  stroke={colors[2]}
                  strokeDasharray="5 5"
                  strokeWidth={2}
                  isAnimationActive={false}
                />
              ) : null}
            </LineChart>
          </ResponsiveContainer>
        </article>
      </div>
      <article>
        <h2>Policy comparison</h2>
        <div className="scroll">
          <table>
            <thead>
              <tr>
                <th>Policy</th>
                <th>Accuracy</th>
                <th>p50</th>
                <th>p95</th>
                <th>USD / 1k</th>
                <th>Escalation</th>
              </tr>
            </thead>
            <tbody>
              {report.policies.map((r) => (
                <tr key={r.policy}>
                  <td>{r.policy}</td>
                  <td>{pct(r.accuracy)}</td>
                  <td>{ms(r.p50_ms)}</td>
                  <td>{ms(r.p95_ms)}</td>
                  <td>{r.usd_per_1k.toFixed(5)}</td>
                  <td>{pct(r.escalation_rate)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </article>
      {report.gate && (
        <article>
          <h2>Regression gate · {report.gate.passed ? "Passed" : "Failed"}</h2>
          <div className="scroll">
            <table>
              <thead>
                <tr>
                  <th>Check</th>
                  <th>Baseline</th>
                  <th>Candidate</th>
                  <th>Result</th>
                </tr>
              </thead>
              <tbody>
                {report.gate.checks.map((r) => (
                  <tr key={r.name}>
                    <td>{r.name}</td>
                    <td>
                      {r.name === "p95_ms"
                        ? ms(r.baseline)
                        : ["accuracy", "false_hit_rate"].includes(r.name)
                          ? pct(r.baseline)
                          : r.baseline}
                    </td>
                    <td>
                      {r.name === "p95_ms"
                        ? ms(r.candidate)
                        : ["accuracy", "false_hit_rate"].includes(r.name)
                          ? pct(r.candidate)
                          : r.candidate}
                    </td>
                    <td>
                      <span className={"badge " + (r.passed ? "" : "red")}>
                        {r.passed ? "Pass" : "Fail"}
                      </span>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </article>
      )}
    </>
  );
}
