import { useCallback, useEffect, useState } from "react";
import { createRoot } from "react-dom/client";
import {
  LayoutDashboard,
  SquareTerminal,
  ChartNoAxesGantt,
  Waypoints,
  ChartScatter,
  FlaskConical,
  Menu,
  KeyRound,
  ChevronRight,
  RefreshCw,
  Server,
} from "lucide-react";
import { type State } from "./data";
import { Overview, Traces } from "./monitor";
import { Playground, Routing } from "./controls";
import { Evaluation } from "./evaluation";
import "./style.css";
const pages = [
  [
    "",
    "Overview",
    LayoutDashboard,
    "Traffic, performance and simulated spend across the gateway.",
  ],
  [
    "playground",
    "Playground",
    SquareTerminal,
    "Send a chat completion and inspect the routing decision.",
  ],
  [
    "traces",
    "Traces",
    ChartNoAxesGantt,
    "Inspect request payloads, routing decisions and span timings.",
  ],
  [
    "routing",
    "Routing & cache",
    Waypoints,
    "Manage routing defaults, similarity thresholds and tenant usage.",
  ],
  [
    "evaluation",
    "Evaluation",
    ChartScatter,
    "Compare benchmark performance and inspect regression checks.",
  ],
  [
    "chaos",
    "Chaos lab",
    FlaskConical,
    "Inject controlled provider failures and test input protections.",
  ],
] as const;
const route = location.pathname.slice(1);
const current = pages.find((p) => p[0] === route) || pages[0];
export type API = <T>(
  path: string,
  body?: object,
  headers?: Record<string, string>,
) => Promise<T>;
export type Props = { state: State; api: API; refresh: () => void };
function App() {
  const [open, setOpen] = useState(false);
  const [key, setKey] = useState(
    sessionStorage.getItem("key") || "strata-local",
  );
  const [state, setState] = useState<State>();
  const [error, setError] = useState("");
  const [stamp, setStamp] = useState("");
  const api = useCallback<API>(
    async (path, body, headers) => {
      const r = await fetch(path.startsWith("/v1") ? path : "/api/v1/" + path, {
        method: body ? "POST" : "GET",
        body: JSON.stringify(body),
        headers: {
          "X-API-Key": key,
          "Content-Type": "application/json",
          ...headers,
        },
      });
      const result = await r.json().catch(() => null);
      if (!r.ok || !result)
        throw Error(
          String(
            result?.detail ||
              result?.error?.message ||
              "Gateway unavailable (" + r.status + ")",
          ),
        );
      return result;
    },
    [key],
  );
  const refresh = useCallback(
    () =>
      api<State>("state")
        .then((data) => {
          setState(data);
          setError("");
          setStamp(new Date().toLocaleTimeString());
        })
        .catch((e) => setError(e.message)),
    [api],
  );
  useEffect(() => {
    refresh();
    const handle = setInterval(refresh, 5000);
    return () => clearInterval(handle);
  }, [refresh]);
  function access() {
    const value = prompt("Tenant API key · stored for this tab only");
    if (value) {
      sessionStorage.setItem("key", value);
      setKey(value);
      location.assign("/");
    }
  }
  const props = { state: state!, api, refresh };
  return (
    <>
      {open && (
        <button
          aria-label="Dismiss"
          className="overlay"
          onClick={() => setOpen(false)}
        />
      )}
      <aside className={open ? "open" : ""}>
        <div className="brand">
          <svg width="32" height="34" viewBox="0 0 32 34" fill="none">
            <path
              d="M1 23L16 31L31 23M1 16L16 24L31 16"
              stroke="#71d8bc"
              strokeWidth="3.5"
            />
            <path d="M0 9L16 1L32 9L16 17Z" fill="#71d8bc" />
          </svg>
          Strata
        </div>
        <div className="caption">Workspace</div>
        {pages.map(([path, title, Icon], i) => (
          <div key={path}>
            {i === 3 && <div className="caption">Operations</div>}
            <a
              className={current[0] === path ? "active" : ""}
              href={"/" + path}
            >
              <Icon size={18} />
              {title}
            </a>
          </div>
        ))}
        <button className="mt-auto" onClick={access}>
          <KeyRound size={17} />
          API key
        </button>
        <div className="environment">
          <Server size={19} />
          <div>
            <strong>Gateway</strong>
            <div className="text-xs capitalize">
              {state?.mode || "Connecting"}
            </div>
          </div>
        </div>
      </aside>
      <main>
        <header>
          <button
            className="mobile"
            aria-label="Menu"
            onClick={() => setOpen(true)}
          >
            <Menu size={18} />
          </button>
          Gateway <ChevronRight size={14} />
          <strong>{current[1]}</strong>
          <span className="grow" />
          <span className="stamp">{stamp}</span>
          <span className={"badge " + (error ? "red" : "")}>
            ● {error ? "Offline" : state ? "Live" : "Connecting"}
          </span>
          <button aria-label="Refresh" onClick={refresh}>
            <RefreshCw size={15} />
          </button>
        </header>
        <section>
          <div>
            <h1>{current[1]}</h1>
            <p>{current[3]}</p>
          </div>
          {error && (
            <div role="alert">
              {error} <button onClick={access}>Change API key</button>
            </div>
          )}
          {state &&
            (route === "traces" ? (
              <Traces {...props} />
            ) : route === "evaluation" ? (
              <Evaluation api={api} />
            ) : route === "routing" ? (
              <Routing {...props} />
            ) : route === "playground" || route === "chaos" ? (
              <Playground {...props} chaos={route === "chaos"} />
            ) : (
              <Overview {...props} />
            ))}
        </section>
      </main>
    </>
  );
}
createRoot(document.getElementById("root")!).render(<App />);
