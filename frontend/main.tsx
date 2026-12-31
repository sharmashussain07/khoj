import { Panels, labels } from "./Panels";
document.body.className = localStorage.theme || "Dark";
import Geo from "./Geo";
import React, { useState as state, useEffect as effect } from "react";
import { createRoot } from "react-dom/client";
import {
  LayoutDashboard,
  ChartNoAxesCombined,
  MapPinned,
  Files,
  Database,
  ShieldCheck,
  Settings,
  LogOut,
  Menu,
  ArrowRight,
  ScanLine,
  Layers,
  MapPin,
  Tags,
  FileChartColumn,
  MessagesSquare,
  RefreshCcw,
  Activity,
} from "lucide-react";
import {
  ResponsiveContainer,
  AreaChart,
  Area,
  BarChart,
  Bar,
  CartesianGrid,
  XAxis,
  YAxis,
  Tooltip,
  PieChart,
  Pie,
  Cell,
  Line,
  LineChart,
} from "recharts";
import { motion, MotionConfig } from "framer-motion";
import "./style.css";
import Investigation from "./Investigation";
const paths = [
  "Overview",
  "Assistant",
  "Crime map",
  "Analytics",
  "Case explorer",
  "Reports",
  "Datasets",
  "Audit logs",
  "Settings",
];
const icons = [
  LayoutDashboard,
  MessagesSquare,
  MapPinned,
  ChartNoAxesCombined,
  Files,
  FileChartColumn,
  Database,
  ShieldCheck,
  Settings,
];
const colors = [
  "#3678fa",
  "#10b9ac",
  "#f7ae45",
  "#9276ec",
  "#f37379",
  "#7092a6",
];
const Brand = () => (
  <div className="brand">
    <ScanLine size={34} color="#4ddace" />
    Khoj
  </div>
);
async function api(path: string, body?: any, method?: string) {
  let r = await fetch("/api/" + path, {
    method: method || (body ? "POST" : "GET"),
    headers: {
      ...(body instanceof FormData
        ? {}
        : { "Content-Type": "application/json" }),
      Authorization: "Bearer " + sessionStorage.jwt,
    },
    body: body instanceof FormData ? body : JSON.stringify(body),
  });
  if (!r.ok) {
    if (r.status === 401 && sessionStorage.jwt) {
      sessionStorage.clear();
      location.reload();
    }
    const d = (await r.json()).detail;
    throw Error(typeof d === "string" ? d : "Check your input and permissions");
  }
  if (path.startsWith("reports/") && path.includes("download")) return r.blob();
  if (path === "chat/stream") return r.body;
  return r.json();
}
function Login() {
  const [reg, R] = state(false),
    [err, E] = state("");
  return (
    <div className="gate">
      <div className="art">
        <Brand />
        <div className="cross"></div>
        <div className="intro">
          <small>01 / KARNATAKA &nbsp; + &nbsp; INDIA</small>
          <h1>
            Crime intelligence
            <br />
            in context<span>.</span>
          </h1>
          <p>
            Explore historical records, geographic patterns
            <br />
            and regional trends in one workspace.
          </p>
        </div>
        <small>12°58′ N &nbsp; 77°35′ E &nbsp; / &nbsp; BENGALURU</small>
      </div>
      <form
        onSubmit={async (e) => {
          e.preventDefault();
          try {
            sessionStorage.jwt = (
              await api(
                "auth/" + (reg ? "register" : "login"),
                Object.fromEntries(new FormData(e.currentTarget)),
              )
            ).token;
            location.href = "/";
          } catch (x) {
            E(x.message);
          }
        }}
      >
        <div className="mobile">
          <Brand />
        </div>
        <small>KHOJ &nbsp; / &nbsp; SECURE ACCESS</small>
        <h1>{reg ? "Create account" : "Welcome back"}</h1>
        <p>
          {reg
            ? "Use 3–32 letters, numbers, dots, dashes or underscores."
            : "Sign in to your intelligence workspace."}
        </p>
        Username
        <input required name="name" placeholder="Enter your username" />
        Password
        <input
          required
          type="password"
          minLength={10}
          name="password"
          placeholder="At least 10 characters"
        />
        <strong>{err}</strong>
        <button className="primary">
          {reg ? "Register" : "Sign in"} <ArrowRight size={18} />
        </button>
        <button
          type="button"
          onClick={() => {
            R(!reg);
            E("");
          }}
        >
          {reg ? "Back to sign in" : "Create local account"}
        </button>
        <p className="text-center text-xs">
          Academic prototype · Official &amp; demo crime data
        </p>
      </form>
    </div>
  );
}
function Plot({ data, type = "Area" }) {
  const C: any =
      type === "Area" ? AreaChart : type === "Bar" ? BarChart : LineChart,
    S: any = type === "Area" ? Area : type === "Bar" ? Bar : Line;
  return (
    <ResponsiveContainer width="100%" height={245}>
      <C data={data} margin={{ top: 18, right: 16, left: -20, bottom: 4 }}>
        <defs>
          <linearGradient id="blue" x2="0" y2="1">
            <stop stopColor="#387cfa" stopOpacity=".35" />
            <stop offset="100%" stopColor="#387cfa" stopOpacity="0" />
          </linearGradient>
        </defs>
        <CartesianGrid
          vertical={false}
          stroke="var(--border)"
          strokeDasharray="4 4"
        />
        <XAxis
          dataKey="name"
          tickLine={false}
          axisLine={false}
          interval={type === "Bar" ? 0 : undefined}
          angle={type === "Bar" ? -38 : 0}
          textAnchor={type === "Bar" ? "end" : "middle"}
          height={type === "Bar" ? 85 : 32}
          minTickGap={24}
        />
        <YAxis axisLine={false} tickLine={false} />
        <Tooltip contentStyle={{ background: "var(--panel)" }} />
        <S
          isAnimationActive={
            !matchMedia("(prefers-reduced-motion: reduce)").matches
          }
          animationDuration={450}
          type="monotone"
          dataKey="value"
          name="Records"
          stroke="#3984ff"
          strokeWidth={3}
          fill={type === "Area" ? "url(#blue)" : "#3984ff"}
          dot={false}
        />
      </C>
    </ResponsiveContainer>
  );
}
function Overview({ s, full, lang }) {
  const [year, Y] = state(false);
  const words = [
    [],
    [
      "ಒಟ್ಟು ದಾಖಲೆಗಳು",
      "ಜಿಲ್ಲೆಗಳು",
      "ವರ್ಗಗಳು",
      "ನಕ್ಷೆಯ ದಾಖಲೆಗಳು",
      "ದಾಖಲೆಗಳ ಸಂಖ್ಯೆ",
      "ವರ್ಗ ವಿತರಣೆ",
      "ಜಿಲ್ಲೆಗಳ ಹೋಲಿಕೆ",
      "ವಾರ್ಷಿಕ ಹೋಲಿಕೆ",
    ],
    [
      "कुल रिकॉर्ड",
      "ज़िले",
      "श्रेणियाँ",
      "मानचित्र पर रिकॉर्ड",
      "रिकॉर्ड की संख्या",
      "श्रेणी वितरण",
      "ज़िला तुलना",
      "वार्षिक तुलना",
    ],
    [
      "మొత్తం రికార్డులు",
      "జిల్లాలు",
      "వర్గాలు",
      "మ్యాప్ రికార్డులు",
      "రికార్డుల సంఖ్య",
      "వర్గాల పంపిణీ",
      "జిల్లాల పోలిక",
      "వార్షిక పోలిక",
    ],
  ][lang];
  return (
    <>
      <div className="metrics">
        {[
          ["Total records", s.total, Layers],
          ["Districts", s.districts.length, MapPin],
          ["Categories", s.categories.length, Tags],
          ["Mapped records", s.mapped, MapPinned],
        ].map(([label, n, I]: any, i) => (
          <article key={label}>
            <I color={colors[i]} />
            <p>{words[i] || label}</p>
            <motion.h2 initial={{ opacity: 0 }} animate={{ opacity: 1 }}>
              {n.toLocaleString()}
            </motion.h2>
          </article>
        ))}
      </div>
      {!s.total ? (
        <article>No matching records. Adjust the filters.</article>
      ) : (
        <>
          <div className="grid2">
            <article>
              <button className="float-right" onClick={() => Y(!year)}>
                {year ? "Yearly" : "Monthly"} ↕
              </button>
              <h3>{words[4] || "Record volume"}</h3>
              <Plot
                type={full ? "Line" : "Area"}
                data={year ? s.years : s.months}
              />
            </article>
            <article>
              <h3>{words[5] || "Category breakdown"}</h3>
              <div className="flex items-center flex-wrap">
                <PieChart width={168} height={212}>
                  <Pie
                    isAnimationActive={
                      !matchMedia("(prefers-reduced-motion: reduce)").matches
                    }
                    animationDuration={450}
                    data={s.categories}
                    dataKey="value"
                    innerRadius={54}
                    outerRadius={78}
                    paddingAngle={2}
                    stroke="none"
                  >
                    {s.categories.map((x, i) => (
                      <Cell key={i} fill={colors[i % colors.length]} />
                    ))}
                  </Pie>
                  <Tooltip />
                </PieChart>
                <div className="grow">
                  {s.categories.map((x, i) => (
                    <div key={i} className="row">
                      <i style={{ background: colors[i % colors.length] }} />
                      {x.name}
                      <b>{x.value.toLocaleString()}</b>
                    </div>
                  ))}
                </div>
              </div>
            </article>
          </div>
          <div className="grid2">
            <article>
              <h3>{words[6] || "District comparison"}</h3>
              <Plot type="Bar" data={s.districts} />
            </article>
            <article>
              <h3>{words[7] || "Annual comparison"}</h3>
              <p>Change from previous available year</p>
              {s.years.map((x) => (
                <div key={x.name} className="row">
                  {x.name}
                  <b>{x.value} records</b>
                  <span>{x.change == null ? "—" : x.change + "%"}</span>
                </div>
              ))}
            </article>
          </div>
        </>
      )}
    </>
  );
}
function App() {
  const [lang, L] = state(Number(localStorage.language || 0)),
    l = labels[lang];
  const [u, U] = state<any>(),
    [ds, D] = state<any>(),
    [f, F] = state<any>({ source: 1 }),
    [s, S] = state<any>(),
    [err, E] = state(""),
    [open, O] = state(false),
    [p, P] = state(
      Math.max(0, paths.indexOf(decodeURI(location.pathname.slice(1)))),
    );
  const q = new URLSearchParams(
    Object.entries(f).filter(([k, v]) => !!v) as string[][],
  ).toString();
  function go(i) {
    history.pushState({}, "", "/" + paths[i]);
    P(i);
    O(false);
    E("");
    scrollTo(0, 0);
  }
  function load(src?: number) {
    Promise.all([
      api("auth/me"),
      api("datasets" + (src ? "?source=" + src : "")),
    ])
      .then(([x, y]) => {
        if (location.pathname === "/" && x.role !== "Viewer") {
          history.replaceState({}, "", "/Assistant");
          P(1);
        }
        U(x);
        D(y);
        if (!src && y.default_source) {
          F((prev: any) => ({ ...prev, source: y.default_source }));
        }
      })
      .catch((x) => E(x.message));
  }
  effect(() => {
    load();
    window.onpopstate = () => location.reload();
  }, []);
  effect(() => {
    if (f.source && ds) {
      api("datasets?source=" + f.source)
        .then((y) => D(y))
        .catch(() => {});
    }
  }, [f.source]);
  effect(() => {
    let alive = true;
    S(null);
    E("");
    if (p === 1) return;
    api("dashboard/stats?" + q)
      .then((x) => alive && S(x))
      .catch((x) => alive && E(x.message));
    return () => {
      alive = false;
    };
  }, [q, p === 1]);
  const allow = (i) =>
    i === 0 ||
    i === 8 ||
    u?.role === "Administrator" ||
    (u?.role === "Analyst" && i < 6);
  if (u && ds && allow(1) && (p === 1 || location.pathname === "/"))
    return <Investigation {...{ api, u, ds, go, f, F, l, icons, allow }} />;
  const source = ds?.items.find((x) => x.id == f.source);
  return (
    <>
      <aside className={open ? "open" : ""}>
        <Brand />
        <small>WORKSPACE</small>
        {paths.map((x, i) => {
          let I = icons[i];
          return (
            allow(i) && (
              <button
                key={x}
                className={p === i ? "active" : ""}
                onClick={() => go(i)}
              >
                <I size={19} />
                {l[i]}
              </button>
            )
          );
        })}
        <div className="mt-auto">
          <p>
            {u?.name} · {u?.role}
          </p>
          <button
            onClick={async () => {
              try {
                await api("auth/logout", {});
              } finally {
                sessionStorage.clear();
                location.href = "/";
              }
            }}
          >
            <LogOut size={18} /> {l[14]}
          </button>
        </div>
      </aside>
      <main onClick={() => open && O(false)}>
        <header>
          <button className="mobile" onClick={() => O(!open)}>
            <Menu />
          </button>
          <Activity size={18} color="#15b6ae" />
          Crime intelligence <b>{source?.label}</b>
        </header>
        <motion.section
          key={p}
          initial={{ opacity: 0, y: 6 }}
          animate={{ opacity: 1, y: 0 }}
        >
          <h1>{l[p]}</h1>
          {ds && p < 6 && (
            <div className="filters">
              {["source", "district", "category", "start", "end"].map(
                (k, i) => (
                  <label key={k}>
                    {l[9 + i]}
                    {["start", "end"].includes(k) ? (
                      <input
                        type="date"
                        value={f[k] || ""}
                        onChange={(e) => F({ ...f, [k]: e.target.value })}
                      />
                    ) : (
                      <select
                        value={f[k] || ""}
                        onChange={(e) =>
                          k === "source"
                            ? F({ source: Number(e.target.value) })
                            : F({ ...f, [k]: e.target.value })
                        }
                      >
                        {k === "source"
                          ? ds.items.map((x) => (
                              <option key={x.id} value={x.id}>
                                {x.label}
                              </option>
                            ))
                          : [
                              "",
                              ...(k === "district"
                                ? ds.districts
                                : ds.categories),
                            ].map((x) => (
                              <option key={x} value={x}>
                                {x || "All " + k.replace("y", "ie") + "s"}
                              </option>
                            ))}
                      </select>
                    )}
                  </label>
                ),
              )}
              <button
                title="Reset filters"
                onClick={() => F({ source: ds?.default_source || 1 })}
              >
                <RefreshCcw size={18} />
              </button>
            </div>
          )}
          {err ? (
            <article>
              <strong>{err}</strong>
              <button onClick={() => location.reload()}>Retry</button>
            </article>
          ) : !s || !ds ? (
            <article className="animate-pulse h-64">Loading…</article>
          ) : !allow(p) ? (
            <article>Access restricted</article>
          ) : (
            <>
              {p === 2 && (
                <Geo
                  {...{
                    api,
                    q,
                    E,
                    s,
                    source,
                    onSelectDistrict: (dName: string) => {
                      if (ds?.districts?.includes(dName)) {
                        F({ ...f, district: dName });
                      }
                    },
                  }}
                />
              )}
              {(p === 0 || p === 3) && (
                <Overview lang={lang} s={s} full={p === 3} />
              )}
              <Panels
                key={p + q}
                {...{ p, s, q, f, api, E, u, ds, load, lang, L, source }}
              />
              {p === 0 && (
                <article>
                  Last import · {source.label} ·{" "}
                  {new Date(source.time).toLocaleString()}
                </article>
              )}
            </>
          )}
        </motion.section>
      </main>
    </>
  );
}
function Root() {
  const [ready, setReady] = state(!!sessionStorage.jwt);
  const [failed, setFailed] = state(false);
  effect(() => {
    if (sessionStorage.jwt) return;
    fetch("/api/auth/auto", { method: "POST" })
      .then((r) => {
        if (!r.ok) throw Error("auto login unavailable");
        return r.json();
      })
      .then((d) => {
        sessionStorage.jwt = d.token;
        setReady(true);
      })
      .catch(() => setFailed(true));
  }, []);
  if (ready) return <App />;
  if (failed) return <Login />;
  return (
    <div style={{ display: "grid", placeItems: "center", minHeight: "100vh", opacity: 0.8 }}>
      Opening Khoj workspace…
    </div>
  );
}
createRoot(document.getElementById("root")!).render(
  <MotionConfig reducedMotion="user">
    <Root />
  </MotionConfig>,
);
