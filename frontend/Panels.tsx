import React, { useState, useEffect, useRef } from "react";
import { Download, ChevronRight, UploadCloud, Clock, Sparkles, AlertTriangle, Activity } from "lucide-react";

export const labels = [
  "Overview|Assistant|Crime map|Analytics|Case explorer|Reports|Datasets|Audit logs|Settings|Source|District|Category|Start|End|Sign out",
  "ಅವಲೋಕನ|ಸಹಾಯಕ|ಅಪರಾಧ ನಕ್ಷೆ|ವಿಶ್ಲೇಷಣೆ|ಪ್ರಕರಣಗಳು|ವರದಿಗಳು|ದತ್ತಾಂಶ|ಚಟುವಟಿಕೆ ದಾಖಲೆ|ಸೆಟ್ಟಿಂಗ್‌ಗಳು|ಮೂಲ|ಜಿಲ್ಲೆ|ವರ್ಗ|ಆರಂಭ|ಅಂತ್ಯ|ನಿರ್ಗಮಿಸಿ",
  "अवलोकन|सहायक|अपराध मानचित्र|विश्लेषण|मामले|रिपोर्ट|डेटासेट|ऑडिट लॉग|सेटिंग्स|स्रोत|ज़िला|श्रेणी|आरंभ|अंत|साइन आउट",
  "అవలోకనం|సహాయకుడు|నేర పటం|విಶ್ಲೇషణ|కేసులు|నివేదికలు|డేటా|ఆడిట్ లాగ్‌లు|సెట్టింగ్‌లు|మూలం|జిల్లా|వర్గం|ప్రారంభం|ముగింపు|నిష్క్రమించు",
].map((x) => x.split("|"));

function highlightMatch(text: string, term: string) {
  const s = String(text || "");
  if (!term.trim()) return s;
  const idx = s.toLowerCase().indexOf(term.trim().toLowerCase());
  if (idx === -1) return s;
  return (
    <>
      {s.slice(0, idx)}
      <mark style={{ background: "rgba(77, 218, 206, 0.28)", color: "inherit", padding: "0 2px", borderRadius: 2 }}>
        {s.slice(idx, idx + term.trim().length)}
      </mark>
      {s.slice(idx + term.trim().length)}
    </>
  );
}

export function Panels({ p, s, q, f, api, E, u, ds, load, lang, L, source }) {
  const isAgg = source?.data_mode === "aggregate";
  const [data, D] = useState<any>([]),
    [page, N] = useState(1),
    [search, H] = useState(""),
    [debouncedSearch, setDebouncedSearch] = useState(""),
    [suggestions, setSuggestions] = useState<string[]>([]),
    [sugIdx, setSugIdx] = useState(-1),
    [searching, setSearching] = useState(false),
    [detail, B] = useState<any>(),
    [timeline, setTimeline] = useState<any>(),
    [similar, setSimilar] = useState<any>(),
    [anomalies, setAnomalies] = useState<any>(),
    [temporal, setTemporal] = useState<any>(),
    [mlEval, setMlEval] = useState<any>(),
    [busy, A] = useState(false),
    [msg, M] = useState("");
  const seq = useRef(0);
  const abortRef = useRef<AbortController | null>(null);

  useEffect(() => {
    const t = setTimeout(() => setDebouncedSearch(search), 300);
    return () => clearTimeout(t);
  }, [search]);

  function refresh() {
    if (p === 3) {
      Promise.all([
        api("ml/anomalies?" + q).catch(() => null),
        api("ml/temporal?" + q).catch(() => null),
        api("ml/evaluation").catch(() => null),
      ]).then(([a, t, ev]) => {
        setAnomalies(a);
        setTemporal(t);
        setMlEval(ev);
      });
      return;
    }
    if (p === 4 && !isAgg) {
      abortRef.current?.abort();
      const ctrl = new AbortController();
      abortRef.current = ctrl;
      setSearching(true);
      const n = ++seq.current;
      const endpoint = debouncedSearch.trim()
        ? `cases/search?${q}&q=${encodeURIComponent(debouncedSearch)}&page=${page}`
        : `cases?${q}&page=${page}`;
      fetch("/api/" + endpoint, {
        headers: { Authorization: "Bearer " + sessionStorage.jwt },
        signal: ctrl.signal,
      })
        .then((r) => r.json())
        .then((res) => {
          if (n !== seq.current) return;
          if (Array.isArray(res)) {
            D(res);
            setSuggestions([]);
          } else {
            D(res.items || []);
            setSuggestions(res.suggestions || []);
          }
          setSearching(false);
        })
        .catch((err) => {
          if (err?.name !== "AbortError" && n === seq.current) {
            setSearching(false);
          }
        });
      return;
    }
    const route = [
      isAgg ? "" : "concentration?" + q,
      "chat/history",
      "",
      "",
      "aggregate?" + q + "&page=" + page + "&search=" + encodeURIComponent(debouncedSearch),
      "",
      "users",
      "audit/logs",
      "health",
    ][p];
    if (route) {
      const n = ++seq.current;
      return api(route)
        .then((x) => n === seq.current && D(x))
        .catch((e) => n === seq.current && E(e.message));
    }
  }

  useEffect(() => {
    refresh();
    return () => abortRef.current?.abort();
  }, [page, debouncedSearch, p, q]);

  async function run(fn) {
    A(true);
    try {
      await fn();
    } catch (e) {
      E(e.message);
    } finally {
      A(false);
    }
  }

  async function show(id) {
    await run(async () => {
      const [rec, tl, sim] = await Promise.all([
        api("cases/" + id),
        api("cases/" + id + "/timeline").catch(() => null),
        api("cases/" + id + "/similar?limit=5").catch(() => null),
      ]);
      B(rec);
      setTimeline(tl);
      setSimilar(sim);
    });
  }

  async function downloadCase(id: number, fmt: "pdf" | "excel") {
    await run(async () => {
      const r = await fetch(`/api/cases/${id}/export/${fmt}`, {
        headers: { Authorization: "Bearer " + sessionStorage.jwt },
      });
      if (!r.ok) throw Error("Export failed");
      const blob = await r.blob();
      const a = document.createElement("a");
      a.href = URL.createObjectURL(blob);
      a.download = `Khoj_Case_${id}.${fmt === "excel" ? "xlsx" : "pdf"}`;
      a.click();
      setTimeout(() => URL.revokeObjectURL(a.href), 10000);
    });
  }

  const download = (
    <div className="flex flex-wrap gap-2">
      {["pdf", "xlsx", "csv"].map((format) => (
        <button
          key={format}
          disabled={busy}
          onClick={() =>
            run(async () => {
              const { id } = await api("reports/generate", {
                filters: f,
                format,
              });
              const a = document.createElement("a");
              a.href = URL.createObjectURL(
                await api("reports/" + id + "/download"),
              );
              a.download = "Khoj." + format;
              a.click();
              setTimeout(() => URL.revokeObjectURL(a.href), 10000);
            })
          }
        >
          <Download size={16} />
          {format.toUpperCase()}
        </button>
      ))}
    </div>
  );

  return (
    <>
      {detail && (
        <div className="shade" onClick={() => B(null)}>
          <article onClick={(e) => e.stopPropagation()} style={{ maxHeight: "88vh", overflowY: "auto" }}>
            <div className="flex justify-between items-center gap-2 mb-2">
              <h3 style={{ margin: 0 }}>Record #{detail.id}</h3>
              <div className="flex gap-2">
                {!isAgg && detail.date && (
                  <>
                    <button onClick={() => downloadCase(detail.id, "pdf")}>
                      <Download size={14} /> PDF
                    </button>
                    <button onClick={() => downloadCase(detail.id, "excel")}>
                      <Download size={14} /> Excel
                    </button>
                  </>
                )}
                <button onClick={() => B(null)}>Close</button>
              </div>
            </div>
            {Object.entries(detail).map(([k, v]) => (
              <div key={k} className="row">
                {k}
                <b>{String(v ?? "Unavailable")}</b>
              </div>
            ))}

            {timeline && (
              <div className="mt-4 pt-3 border-t border-[var(--border)]">
                <h4><Clock size={15} style={{ display: "inline", marginRight: 6 }} />Chronological Timeline</h4>
                {timeline.events?.map((ev: any, idx: number) => (
                  <div key={idx} className="row">
                    <span><b>{ev.date}</b> · {ev.event}</span>
                    <span>{ev.detail}</span>
                  </div>
                ))}
                {timeline.unavailable_note && (
                  <p className="text-xs opacity-75 mt-2">{timeline.unavailable_note}</p>
                )}
              </div>
            )}

            {similar && similar.similar?.length > 0 && (
              <div className="mt-4 pt-3 border-t border-[var(--border)]">
                <h4><Sparkles size={15} style={{ display: "inline", marginRight: 6 }} />Similar Historical Records</h4>
                <p className="text-xs opacity-75">{similar.disclaimer}</p>
                {similar.similar.map((sc: any) => (
                  <div key={sc.id} className="row" style={{ cursor: "pointer" }} onClick={() => show(sc.id)}>
                    <span>
                      <b>#{sc.id}</b> ({sc.date}) · {sc.district} · {sc.category}
                      <div className="text-xs opacity-75">{sc.explanation}</div>
                    </span>
                    <b>{(sc.similarity_score * 100).toFixed(0)}%</b>
                  </div>
                ))}
              </div>
            )}
          </article>
        </div>
      )}

      {p === 0 && !isAgg && data.clusters != null && (
        <article>
          <h3>
            {data.clusters} historical clusters · {data.noise} outlying records
          </h3>
          DBSCAN · 16 km radius · minimum 12 records · historical concentrations only
        </article>
      )}
      {p === 0 && isAgg && (
        <article>
          <h3>
            {source?.source_name || source?.label} · {source?.year_range}
          </h3>
          Granularity: {source?.granularity} · Legal codes: {(s.legal_codes || []).join(", ") || "IPC/BNS"}
          {source?.limitations && <p className="mt-1 opacity-80">{source.limitations}</p>}
        </article>
      )}

      {p === 3 && (
        <>
          {anomalies && (
            <article>
              <h3>
                <AlertTriangle size={18} style={{ display: "inline", marginRight: 6, color: "#f7ae45" }} />
                Isolation Forest Anomaly Detection ({anomalies.flagged_count} flagged of {anomalies.total_periods} periods)
              </h3>
              <p className="text-xs opacity-75" title={anomalies.disclaimer}>
                {anomalies.disclaimer}
              </p>
              {anomalies.anomalies?.length ? (
                <div className="overflow-auto mt-2">
                  <table>
                    <thead>
                      <tr>
                        <th>Period</th>
                        <th>District</th>
                        <th>Category</th>
                        <th>Observed</th>
                        <th>Prior Avg</th>
                        <th>Score</th>
                        <th>Explanation</th>
                      </tr>
                    </thead>
                    <tbody>
                      {anomalies.anomalies.slice(0, 12).map((a: any, i: number) => (
                        <tr key={i}>
                          <td><b>{a.period}</b></td>
                          <td>{a.district}</td>
                          <td>{a.category}</td>
                          <td>{a.observed_count}</td>
                          <td>{a.historical_baseline}</td>
                          <td>{a.anomaly_score}</td>
                          <td className="text-xs">{a.explanation}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              ) : (
                <p>No statistical anomalies flagged in this selection.</p>
              )}
            </article>
          )}

          {temporal && (
            <article>
              <h3>
                <Activity size={18} style={{ display: "inline", marginRight: 6, color: "#10b9ac" }} />
                Temporal Pattern Analysis &amp; Calendar Heatmap
              </h3>
              <p className="text-xs opacity-75">{temporal.disclaimer}</p>
              {temporal.seasonal?.length > 0 && (
                <div className="flex flex-wrap gap-3 my-2">
                  {temporal.seasonal.map((se: any) => (
                    <span key={se.season}>
                      <b>{se.season}:</b> {se.count.toLocaleString()}
                    </span>
                  ))}
                </div>
              )}
              {temporal.monthly?.length > 0 && (
                <div className="overflow-auto mt-2">
                  <table>
                    <thead>
                      <tr>
                        <th>Month</th>
                        <th>Observed</th>
                        <th>3M Moving Avg</th>
                        <th>6M Moving Avg</th>
                      </tr>
                    </thead>
                    <tbody>
                      {temporal.monthly.slice(-12).map((m: any) => (
                        <tr key={m.ym}>
                          <td>{m.ym}</td>
                          <td><b>{m.count.toLocaleString()}</b></td>
                          <td>{m.ma3}</td>
                          <td>{m.ma6}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}
            </article>
          )}

          {mlEval?.available && (
            <article>
              <h3>ML Model Evaluation Summary (Seed {mlEval.random_seed})</h3>
              <div className="overflow-auto">
                <table>
                  <thead>
                    <tr>
                      <th>Algorithm</th>
                      <th>Clusters</th>
                      <th>Silhouette</th>
                      <th>Davies-Bouldin</th>
                      <th>Stability (ARI)</th>
                      <th>Latency (ms)</th>
                    </tr>
                  </thead>
                  <tbody>
                    {Object.entries(mlEval.clustering || {}).map(([name, v]: any) => (
                      <tr key={name}>
                        <td><b>{name.toUpperCase()}</b></td>
                        <td>{v.clusters}</td>
                        <td>{v.silhouette ?? "—"}</td>
                        <td>{v.davies_bouldin ?? "—"}</td>
                        <td>{v.stability_ari ?? "—"}</td>
                        <td>{v.latency_ms ?? "—"}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
              {mlEval.semantic_nlp && (
                <p className="text-xs mt-2 opacity-85">
                  Semantic NLP ({mlEval.semantic_nlp.backend}): Intent Accuracy {mlEval.semantic_nlp.intent_accuracy} · Macro F1 {mlEval.semantic_nlp.macro_f1} · MRR {mlEval.semantic_nlp.mrr}
                </p>
              )}
            </article>
          )}
        </>
      )}

      {p === 4 && (
        <article>
          <div className="flex flex-wrap justify-between gap-3 relative">
            <div style={{ position: "relative", minWidth: 260, flex: "1 1 280px" }}>
              <input
                aria-label="Search cases"
                placeholder={isAgg ? "Search category, district, unit" : "Search ID, category, district, station, year"}
                value={search}
                onChange={(e) => {
                  H(e.target.value);
                  setSugIdx(-1);
                  N(1);
                }}
                onKeyDown={(e) => {
                  if (!suggestions.length) return;
                  if (e.key === "ArrowDown") {
                    e.preventDefault();
                    setSugIdx((i) => Math.min(suggestions.length - 1, i + 1));
                  } else if (e.key === "ArrowUp") {
                    e.preventDefault();
                    setSugIdx((i) => Math.max(-1, i - 1));
                  } else if (e.key === "Enter" && sugIdx >= 0) {
                    e.preventDefault();
                    H(suggestions[sugIdx]);
                    setSuggestions([]);
                  } else if (e.key === "Escape") {
                    setSuggestions([]);
                  }
                }}
              />
              {searching && <small className="ml-2 opacity-70">Searching…</small>}
              {suggestions.length > 0 && (
                <div
                  style={{
                    position: "absolute",
                    top: "100%",
                    left: 0,
                    right: 0,
                    background: "var(--panel)",
                    border: "1px solid var(--border)",
                    borderRadius: 8,
                    zIndex: 20,
                    marginTop: 4,
                  }}
                >
                  {suggestions.map((sg, idx) => (
                    <div
                      key={sg}
                      style={{
                        padding: "6px 10px",
                        cursor: "pointer",
                        background: idx === sugIdx ? "rgba(77, 218, 206, 0.18)" : "transparent",
                      }}
                      onMouseDown={() => {
                        H(sg);
                        setSuggestions([]);
                      }}
                    >
                      {highlightMatch(sg, search)}
                    </div>
                  ))}
                </div>
              )}
            </div>
            {!search && download}
          </div>
          <div className="overflow-auto">
            <table>
              <thead>
                <tr>
                  {(isAgg
                    ? ["Year", "Month", "District", "Unit", "Category", "Code", "Count"]
                    : ["Record", "Date", "Category", "District", "Station", ""]
                  ).map((x) => (
                    <th key={x}>{x}</th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {data.slice(0, 20).map((x) =>
                  isAgg ? (
                    <tr key={x.id} onClick={() => { B(x); setTimeline(null); setSimilar(null); }}>
                      <td>{x.year}</td>
                      <td>{x.month || "Annual"}</td>
                      <td>{highlightMatch(x.district, search)}</td>
                      <td>{highlightMatch(x.reporting_unit || "—", search)}</td>
                      <td>{highlightMatch(x.crime_category, search)}</td>
                      <td>{x.legal_code || "—"}</td>
                      <td><b>{Number(x.crime_count || 0).toLocaleString()}</b></td>
                    </tr>
                  ) : (
                    <tr key={x.id} onClick={() => show(x.id)}>
                      <td>#{highlightMatch(String(x.id), search)}</td>
                      <td>{highlightMatch(x.date, search)}</td>
                      <td>{highlightMatch(x.category, search)}</td>
                      <td>{highlightMatch(x.district, search)}</td>
                      <td>{highlightMatch(x.station || "—", search)}</td>
                      <td>
                        <button aria-label="Details">
                          <ChevronRight size={16} />
                        </button>
                      </td>
                    </tr>
                  ),
                )}
              </tbody>
            </table>
          </div>
          {!data.length && <p>No matching records</p>}
          <div className="row">
            <button disabled={page === 1} onClick={() => N(page - 1)}>
              Previous
            </button>{" "}
            Page {page}
            <button disabled={data.length <= 20} onClick={() => N(page + 1)}>
              Next
            </button>
          </div>
        </article>
      )}

      {p === 5 && (
        <article>
          <h3>Historical records report</h3>
          <p>
            {s.total.toLocaleString()} records · {s.districts.length} districts · {s.mapped} generalized locations
          </p>
          {download}
          <p>
            Includes selected filters, source, category counts and matching rows. CSV uses text bars.
          </p>
        </article>
      )}

      {p === 6 && (
        <>
          <article>
            <h3>Import authorized records</h3>
            <p>
              CSV or XLSX · 4 MB · date, category, district, optional station (PS-123), lat and lon.
              Use only listed districts and categories. Remove all personal information first.
            </p>
            <form
              className="filters"
              onSubmit={(e) => {
                e.preventDefault();
                let body = new FormData(e.currentTarget);
                run(async () => {
                  let n = await api("datasets/upload", body);
                  M(n + " records imported");
                  load();
                });
              }}
            >
              <input type="file" name="file" accept=".csv,.xlsx" required />
              <button className="primary" disabled={busy}>
                <UploadCloud />
                Import
              </button>
              {msg}
            </form>
            {ds.items.map((x) => (
              <div className="row" key={x.id}>
                <div>
                  <b>{x.label}</b>{" "}
                  <small className="opacity-75">
                    [{x.data_mode === "aggregate" ? "Official Aggregate" : x.data_mode === "synthetic" ? "Synthetic Demo" : "Authorized Case-Level"}
                    {x.year_range ? ` · ${x.year_range}` : ""}
                    {x.granularity ? ` · ${x.granularity}` : ""}]
                  </small>
                  {x.limitations && <div className="text-xs opacity-70">{x.limitations}</div>}
                </div>
                <b>{Number(x.records).toLocaleString()} rows</b>
              </div>
            ))}
          </article>
          <article>
            <h3>Account permissions</h3>
            {data.map((x) => (
              <div key={x.id} className="row">
                {x.name}
                <select
                  disabled={u.id === x.id}
                  value={x.role}
                  onChange={(e) =>
                    run(async () => {
                      await api("users/" + x.id + "?role=" + e.target.value, null, "PUT");
                      refresh();
                    })
                  }
                >
                  {["Administrator", "Analyst", "Viewer"].map((r) => (
                    <option key={r}>{r}</option>
                  ))}
                </select>
              </div>
            ))}
          </article>
        </>
      )}

      {p === 7 && (
        <article>
          {data.map((x) => (
            <div key={x.id} className="row">
              {new Date(x.time).toLocaleString()} · {x.actor}
              <b>{x.action}</b>
            </div>
          ))}
        </article>
      )}

      {p === 8 && (
        <article>
          <h3>
            {u.name} · {u.role}
          </h3>
          <div className="row">
            Language
            <select
              value={lang}
              onChange={(e) => {
                localStorage.language = e.target.value;
                L(+e.target.value);
              }}
            >
              {["English", "ಕನ್ನಡ", "हिन्दी", "తెలుగు"].map((r, i) => (
                <option key={r} value={i}>
                  {r}
                </option>
              ))}
            </select>
          </div>
          <div className="row">
            Theme
            <select
              defaultValue={localStorage.theme || "Dark"}
              onChange={(e) => {
                document.body.className = localStorage.theme = e.target.value;
              }}
            >
              <option>Light</option>
              <option>Dark</option>
            </select>
          </div>
          <p>Khoj · Academic edition · {ds.items.length} datasets</p>API{" "}
          {data.api} · Database {data.database ? "online" : "checking"} ·{" "}
          {data.provider}
          <p>
            Local rules &amp; semantic matching support English, Kannada, and Hindi. With Groq enabled, uncertain queries may be sent to Groq.
          </p>
        </article>
      )}
    </>
  );
}
