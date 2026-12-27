import React, { useState, useEffect } from "react";
import { Send, Download, ChevronRight, UploadCloud } from "lucide-react";
export const labels = [
  "Overview|Assistant|Crime map|Analytics|Case explorer|Reports|Datasets|Audit logs|Settings|Source|District|Category|Start|End|Sign out",
  "ಅವಲೋಕನ|ಸಹಾಯಕ|ಅಪರಾಧ ನಕ್ಷೆ|ವಿಶ್ಲೇಷಣೆ|ಪ್ರಕರಣಗಳು|ವರದಿಗಳು|ದತ್ತಾಂಶ|ಚಟುವಟಿಕೆ ದಾಖಲೆ|ಸೆಟ್ಟಿಂಗ್‌ಗಳು|ಮೂಲ|ಜಿಲ್ಲೆ|ವರ್ಗ|ಆರಂಭ|ಅಂತ್ಯ|ನಿರ್ಗಮಿಸಿ",
  "अवलोकन|सहायक|अपराध मानचित्र|विश्लेषण|मामले|रिपोर्ट|डेटासेट|ऑडिट लॉग|सेटिंग्स|स्रोत|ज़िला|श्रेणी|आरंभ|अंत|साइन आउट",
  "అవలోకనం|సహాయకుడు|నేర పటం|విశ్లేషణ|కేసులు|నివేదికలు|డేటా|ఆడిట్ లాగ్‌లు|సెట్టింగ్‌లు|మూలం|జిల్లా|వర్గం|ప్రారంభం|ముగింపు|నిష్క్రమించు",
].map((x) => x.split("|"));
export function Panels({ p, s, q, f, api, E, u, ds, load, lang, L, source }) {
  const isAgg = source?.data_mode === "aggregate";
  const [data, D] = useState<any>([]),
    [page, N] = useState(1),
    [search, H] = useState(""),
    [detail, B] = useState<any>(),
    [busy, A] = useState(false),
    [msg, M] = useState("");
  const seq = React.useRef(0);
  function refresh() {
    const route = [
      isAgg ? "" : "concentration?" + q,
      "chat/history",
      "",
      "",
      (isAgg ? "aggregate?" : "cases?") + q + "&page=" + page + "&search=" + encodeURIComponent(search),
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
  }, [page, search]);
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
    await run(async () => B(await api("cases/" + id)));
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
          <article onClick={(e) => e.stopPropagation()}>
            <button className="float-right" onClick={() => B(null)}>
              Close
            </button>
            <h3>Record #{detail.id}</h3>
            {Object.entries(detail).map(([k, v]) => (
              <div key={k} className="row">
                {k}
                <b>{String(v ?? "Unavailable")}</b>
              </div>
            ))}
          </article>
        </div>
      )}
      {p === 0 && !isAgg && data.clusters != null && (
        <article>
          <h3>
            {data.clusters} historical clusters · {data.noise} outlying records
          </h3>
          DBSCAN · 16 km radius · minimum 12 records · historical concentrations
          only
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
      {p === 4 && (
        <article>
          <div className="flex flex-wrap justify-between gap-3">
            <input
              placeholder={isAgg ? "Search category, district, unit" : "Search ID, category, district, station"}
              value={search}
              onChange={(e) => {
                H(e.target.value);
                N(1);
              }}
            />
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
                    <tr key={x.id} onClick={() => B(x)}>
                      <td>{x.year}</td>
                      <td>{x.month || "Annual"}</td>
                      <td>{x.district}</td>
                      <td>{x.reporting_unit || "—"}</td>
                      <td>{x.crime_category}</td>
                      <td>{x.legal_code || "—"}</td>
                      <td><b>{Number(x.crime_count || 0).toLocaleString()}</b></td>
                    </tr>
                  ) : (
                    <tr key={x.id} onClick={() => show(x.id)}>
                      <td>#{x.id}</td>
                      <td>{x.date}</td>
                      <td>{x.category}</td>
                      <td>{x.district}</td>
                      <td>{x.station || "—"}</td>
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
            {s.total.toLocaleString()} records · {s.districts.length} districts
            · {s.mapped} generalized locations
          </p>
          {download}
          <p>
            Includes selected filters, source, category counts and matching
            rows. CSV uses text bars.
          </p>
        </article>
      )}
      {p === 6 && (
        <>
          <article>
            <h3>Import authorized records</h3>
            <p>
              CSV or XLSX · 4 MB · date, category, district, optional station
              (PS-123), lat and lon. Use only listed districts and categories.
              Remove all personal information first.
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
                      await api(
                        "users/" + x.id + "?role=" + e.target.value,
                        null,
                        "PUT",
                      );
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
            Local rules support English. Other languages have limited keyword
            support. With Groq enabled, uncertain queries may be sent to Groq.
          </p>
        </article>
      )}
    </>
  );
}
