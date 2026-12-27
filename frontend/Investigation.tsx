import React, { useEffect, useRef, useState } from "react";
import {
  ShieldCheck,
  ShieldAlert,
  Search,
  Map,
  TrendingUp,
  FileText,
  Sheet,
  Plus,
  Database,
  Settings,
  Send,
  SlidersHorizontal,
  ChevronLeft,
  ChevronRight,
  LogOut,
  MessageSquare,
  Lock,
  PanelRight,
  LayoutGrid,
  X,
  Bot,
  LoaderCircle,
  Mic,
  MapPin,
} from "lucide-react";
import "@fontsource-variable/outfit";
import "./investigation.css";
export default function Investigation({
  api,
  u,
  ds,
  go,
  f,
  F,
  l,
  icons,
  allow,
}) {
  const narrow = () => matchMedia("(max-width: 800px)").matches;
  const [left, A] = useState(!narrow()),
    [right, B] = useState(innerWidth >= 1100),
    [recent, R] = useState<any[]>([]),
    [turns, T] = useState<any[]>([]),
    [file, D] = useState<any>(),
    [finder, H] = useState(""),
    [draft, W] = useState(""),
    [busy, Q] = useState(false),
    [error, E] = useState(""),
    [filters, K] = useState(false),
    [recordId, I] = useState(""),
    [lookup, J] = useState(false),
    [mic, M] = useState(false);
  const box = useRef<HTMLInputElement>(null),
    bottom = useRef<HTMLDivElement>(null),
    speech = useRef<any>(null);
  const Speech =
    (window as any).SpeechRecognition ||
    (window as any).webkitSpeechRecognition;
  const load = async () => {
    const a = await api("chat/history");
    R(a.reverse());
    return a[0];
  };
  useEffect(() => {
    load().catch((e) => E(e.message));
    return () => speech.current?.abort();
  }, []);
  useEffect(() => {
    if (turns.length) bottom.current?.scrollIntoView({ block: "nearest" });
  }, [turns]);
  function start(x?) {
    T(x ? [x] : []);
    F(x?.filters || { source: f.source });
    W("");
    D(null);
    E("");
    K(false);
    J(false);
    H("");
    if (narrow()) A(false);
    box.current?.focus();
  }
  async function show(id) {
    try {
      E("");
      D(await api("cases/" + id));
      B(true);
      I("");
      J(false);
    } catch {
      E("Record unavailable. Check the case ID.");
    }
  }
  async function ask(value) {
    const question = value.trim();
    if (!question || busy) return;
    if (/^#?\d+$/.test(question)) {
      W("");
      return show(question.replace("#", ""));
    }
    const row = { question, text: "", refs: [], filters: f };
    Q(true);
    W("");
    E("");
    D(null);
    K(false);
    J(false);
    T([...turns, row]);
    try {
      const reader = (
        await api("chat/stream", {
          text: question,
          filters: Object.fromEntries(Object.entries(f).filter(([, v]) => v)),
          fresh: true,
        })
      )
        .pipeThrough(new TextDecoderStream())
        .getReader();
      let text = "";
      while (true) {
        const { value, done } = await reader.read();
        if (done) break;
        text += value;
        T([...turns, { ...row, text }]);
      }
      const result = await load();
      T([...turns, result]);
      if (result.filters) F(result.filters);
    } catch (e) {
      E(e.message);
      T(turns);
      W(question);
    } finally {
      Q(false);
    }
  }
  function dictate() {
    if (mic) {
      speech.current?.stop();
      return;
    }
    const r = (speech.current = new Speech());
    r.lang = "en-IN";
    r.onresult = (e) => W(e.results[0][0].transcript);
    r.onend = () => M(false);
    r.onerror = () => E("Voice input unavailable. Type your question below.");
    r.start();
    M(true);
  }
  const actions: any[] = [
    [
      ShieldAlert,
      "Show Theft Cases",
      "Review recorded thefts across the selected area.",
      "#ffb119",
      () => ask("Show theft cases"),
    ],
    [
      Search,
      "Find Case by ID",
      "Open a case record using its reference number.",
      "#2195ff",
      () => {
        J(true);
        K(false);
      },
    ],
    [
      Map,
      "Crime Hotspots Analysis",
      "Explore historical clusters on the crime map.",
      "#ff3267",
      () => go(2),
    ],
    [
      TrendingUp,
      "Crime Trends over Time",
      "Compare monthly and annual crime counts.",
      "#00d5a0",
      () => go(3),
    ],
    [
      FileText,
      "Summarize Records",
      "Get a summary of the current selection.",
      "#b05aff",
      () => ask("Summarize selected records"),
    ],
    [
      MapPin,
      "Search by District",
      "Compare record counts across districts.",
      "#24cbea",
      () => ask("Show records by district"),
    ],
    [
      Sheet,
      "Generate Crime Report",
      "Export findings as PDF, Excel or CSV.",
      "#00d6be",
      () => go(5),
    ],
  ];
  const matches = recent.filter((x) =>
    x.question.toLowerCase().includes(finder.toLowerCase()),
  );
  return (
    <div
      className={
        "desk " + (left ? "withLeft " : "") + (right ? "withRight" : "")
      }
    >
      {left && (
        <>
          <button
            className="veil leftVeil"
            aria-label="Close history"
            onClick={() => A(false)}
          />
          <div className="rail">
            <div className="identity">
              <span>K</span>
              <div>
                KHOJ INTELLIGENCE<small>KARNATAKA</small>
              </div>
            </div>
            <div className="railbody">
              <button disabled={busy} className="new" onClick={() => start()}>
                <Plus size={17} />
                New Investigation
              </button>
              <label className="find">
                <Search size={15} />
                <input
                  value={finder}
                  placeholder="Search inquiries…"
                  onChange={(e) => H(e.target.value)}
                />
              </label>
              <h4>Recent inquiries</h4>
              <div className="recent">
                {matches.length ? (
                  matches.map((x, i) => (
                    <button
                      key={i}
                      disabled={busy}
                      onClick={() => start(x)}
                      title={x.question}
                    >
                      <MessageSquare size={14} />
                      <span>{x.question}</span>
                    </button>
                  ))
                ) : (
                  <em>
                    {finder ? "No matching inquiries." : "No inquiries yet."}
                  </em>
                )}
              </div>
              <div className="tools">
                {icons.map(
                  (Icon, i) =>
                    allow(i) &&
                    i !== 1 &&
                    i !== 8 && (
                      <button key={i} onClick={() => go(i)}>
                        <Icon size={16} />
                        {l[i]}
                      </button>
                    ),
                )}
              </div>
            </div>
            <button
              className="exit"
              onClick={async () => {
                try {
                  await api("auth/logout", {});
                } finally {
                  sessionStorage.clear();
                  location.href = "/";
                }
              }}
            >
              <LogOut size={15} />
              {l[14]}
            </button>
          </div>
        </>
      )}
      <div className="deskhead">
        <button title="Toggle inquiry history" onClick={() => A(!left)}>
          {left ? <ChevronLeft /> : <ChevronRight />}
        </button>
        <div className="headline">
          Khoj Crime Intelligence Assistant<small>ACADEMIC PROTOTYPE</small>
        </div>
        <button
          title="Open dashboard"
          className="dashlink"
          onClick={() => go(0)}
        >
          <LayoutGrid />
        </button>
        <button title={l[8]} onClick={() => go(8)}>
          <Settings />
        </button>
        <button
          title="Toggle case panel"
          className="caseSwitch"
          onClick={() => B(!right)}
        >
          <PanelRight />
        </button>
        <div className="who">
          <span>{u.name.slice(0, 2).toUpperCase()}</span>
          <div>
            {u.name}
            <small>{u.role} ●</small>
          </div>
        </div>
      </div>
      <div className="centerpane">
        <div className="scrollpane">
          {!turns.length ? (
            <div className="welcome">
              <div className="crest">
                <ShieldCheck size={44} strokeWidth={1.5} />
              </div>
              <h1>Ask the crime database anything</h1>
              <p>
                Search historical records in plain language. Explore cases by
                district, crime type or year, and uncover trends and hotspots
                across Karnataka.
              </p>
              <div className="actions">
                {actions.map(([Icon, name, desc, color, click]) => (
                  <button key={name} onClick={click} aria-label={name}>
                    <span style={{ color }}>
                      <Icon size={20} />
                    </span>
                    <strong>{name}</strong>
                    {desc}
                  </button>
                ))}
              </div>
            </div>
          ) : (
            <div className="dialog">
              {turns.map((x, i) => (
                <div key={i} className="turn">
                  <div className="question">{x.question}</div>
                  <div className="reply">
                    <Bot size={21} />
                    <div>
                      {x.text || "Searching records…"}
                      <div className="refs">
                        {x.refs?.map((id) => (
                          <button key={id} onClick={() => show(id)}>
                            #{id}
                          </button>
                        ))}
                      </div>
                    </div>
                  </div>
                </div>
              ))}
              <div ref={bottom} />
            </div>
          )}
        </div>
        <div className="dock">
          {error && (
            <div role="alert">
              {error}
              <button onClick={() => E("")}>
                <X />
              </button>
            </div>
          )}
          {lookup && (
            <form
              className="lookup"
              onSubmit={(e) => {
                e.preventDefault();
                show(recordId);
              }}
            >
              <input
                autoFocus
                type="number"
                min="1"
                required
                placeholder="Case ID"
                value={recordId}
                onChange={(e) => I(e.target.value)}
              />
              <button>Open case</button>
              <button type="button" onClick={() => J(false)}>
                <X />
              </button>
            </form>
          )}
          {filters && (
            <div className="scope">
              {["source", "district", "category", "start", "end"].map(
                (k, i) => (
                  <label key={k}>
                    {l[9 + i]}
                    {i >= 3 ? (
                      <input
                        type="date"
                        value={f[k] || ""}
                        onChange={(e) => F({ ...f, [k]: e.target.value })}
                      />
                    ) : (
                      <select
                        value={f[k] || ""}
                        onChange={(e) =>
                          i === 0
                            ? F({ source: Number(e.target.value) })
                            : F({ ...f, [k]: e.target.value })
                        }
                      >
                        {i === 0
                          ? ds.items.map((d) => (
                              <option key={d.id} value={d.id}>
                                {d.label}
                              </option>
                            ))
                          : [
                              "",
                              ...(i === 1 ? ds.districts : ds.categories),
                            ].map((v) => (
                              <option key={v} value={v}>
                                {v || "All"}
                              </option>
                            ))}
                      </select>
                    )}
                  </label>
                ),
              )}
              <button onClick={() => F({ source: ds?.default_source || 1 })}>Reset</button>
              <button onClick={() => K(false)}>Done</button>
            </div>
          )}
          {!!turns.length && (
            <div className="suggest">
              {[
                "Show reported theft statistics in Karnataka in 2025",
                "Show the available crime categories",
                "What is the source of these crime statistics?",
              ].map((v) => (
                <button key={v} disabled={busy} onClick={() => ask(v)}>
                  {v}
                </button>
              ))}
            </div>
          )}
          <form
            className="compose"
            onSubmit={(e) => {
              e.preventDefault();
              ask(draft);
            }}
          >
            {Speech && (
              <button
                title="Voice input"
                type="button"
                onClick={dictate}
                className={mic ? "listening" : ""}
              >
                <Mic />
              </button>
            )}
            <input
              aria-label="Ask Khoj"
              ref={box}
              value={draft}
              maxLength={400}
              onChange={(e) => W(e.target.value)}
              placeholder="Ask Khoj… e.g. ‘Show theft cases in Bengaluru during 2018’"
            />
            <button
              type="button"
              title="Search filters"
              disabled={busy}
              onClick={() => {
                K(!filters);
                J(false);
              }}
            >
              <SlidersHorizontal />
            </button>
            <button
              className="submit"
              disabled={busy || !draft.trim()}
              aria-label="Send"
            >
              {busy ? <LoaderCircle className="animate-spin" /> : <Send />}
            </button>
          </form>
          <div className="notice">
            <Lock size={11} />
            {ds.items.find((d) => d.id == f.source)?.label} · Inquiries are
            logged
          </div>
        </div>
      </div>
      {right && (
        <>
          <button
            className="veil rightVeil"
            aria-label="Close case panel"
            onClick={() => B(false)}
          />
          <div className="context">
            <div className="activeScope">
              <h3>
                <Database size={15} />
                Active search context
              </h3>
              {Object.entries(f).filter(([k, v]) => k !== "source" && v)
                .length ? (
                <div>
                  {Object.entries(f)
                    .filter(([k, v]) => k !== "source" && v)
                    .map(([k, v]) => (
                      <span key={k}>{String(v)}</span>
                    ))}
                </div>
              ) : (
                <em>No active filters.</em>
              )}
            </div>
            <div className="record">
              {file ? (
                <>
                  <button className="float-right" onClick={() => D(null)}>
                    <X />
                  </button>
                  <h2>Case #{file.id}</h2>
                  {Object.entries(file)
                    .filter(([k]) => k !== "id")
                    .map(([k, v]) => (
                      <div className="row" key={k}>
                        {k}
                        <b>
                          {k === "source"
                            ? ds.items.find((d) => d.id == v)?.label
                            : String(v ?? "Unavailable")}
                        </b>
                      </div>
                    ))}
                </>
              ) : (
                <div className="empty">
                  <FileText />
                  <h3>No case selected</h3>
                  <p>
                    Choose a blue case ID in chat or search for a record to view
                    its details here.
                  </p>
                </div>
              )}
            </div>
          </div>
        </>
      )}
      <button
        title="Toggle search context"
        className="edge"
        onClick={() => B(!right)}
      >
        {right ? <ChevronRight /> : <ChevronLeft />}
      </button>
    </div>
  );
}
