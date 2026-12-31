from typing import Literal
from .data import *
from .semantic import semantic_engine
import re, httpx
from rapidfuzz import process, fuzz

aliases = {
    # English synonyms & variants
    "bangalore": "Bengaluru",
    "bengaluru": "Bengaluru",
    "mysore": "Mysuru",
    "ballari": "Ballari",
    "bellary": "Ballari",
    "belgaum": "Belagavi",
    "gulbarga": "Kalaburagi",
    "stolen": "Theft",
    "stealing": "Theft",
    "break-in": "Burglary",
    "scam": "Fraud",
    "cheating": "Fraud & Economic Offences",
    "cybercrime": "Cyber Crime",
    "women": "Crime Against Women",
    "children": "Crime Against Children",
    # Hindi
    "चोरी": "Theft",
    "सेंधमारी": "Burglary",
    "धोखाधड़ी": "Fraud & Economic Offences",
    "हमला": "Assault",
    "लूट": "Robbery",
    "हत्या": "Murder",
    "साइबर": "Cyber Crime",
    "बेंगलुरु": "Bengaluru",
    "मैसूर": "Mysuru",
    "बल्लारी": "Ballari",
    # Kannada
    "ಕಳ್ಳತನ": "Theft",
    "ಮನೆಕಳ್ಳತನ": "Burglary",
    "ವಂಚನೆ": "Fraud & Economic Offences",
    "ಹಲ್ಲೆ": "Assault",
    "ದರೋಡೆ": "Robbery",
    "ಕೊಲೆ": "Murder",
    "ಸೈಬರ್": "Cyber Crime",
    "ಬೆಂಗಳೂರು": "Bengaluru",
    "ಮೈಸೂರು": "Mysuru",
    "ಬಳ್ಳಾರಿ": "Ballari",
    # Telugu
    "దొంగతనం": "Theft",
    "బెంగళూరు": "Bengaluru",
}


class Question(BaseModel):
    fresh: bool = False
    session_id: int | None = None
    text: str = Field(min_length=1, max_length=400)
    filters: Filters = Field(default_factory=Filters)


class Plan(BaseModel, extra="forbid"):
    intent: Literal["months", "categories", "districts", "years", "total", "source", "clarify"]
    district: str = ""
    category: str = ""


def fallback(text, valid_dists, valid_cats, has_unknown: bool = False):
    # 1. Try local semantic matching when there are no unrecognized location/entity tokens
    if not has_unknown:
        sem_intent, score = semantic_engine.match_intent(text)
        if sem_intent:
            return Plan(intent=sem_intent)

    # 2. Optional Groq JSON classifier
    if os.getenv("AI_PROVIDER") == "groq" and os.getenv("GROQ_API_KEY"):
        try:
            data = httpx.post(
                "https://api.groq.com/openai/v1/chat/completions",
                headers={"Authorization": "Bearer " + os.environ["GROQ_API_KEY"]},
                json={
                    "model": os.getenv("GROQ_MODEL") or "llama-3.3-70b-versatile",
                    "response_format": {"type": "json_object"},
                    "messages": [
                        {
                            "role": "system",
                            "content": (
                                f"Classify historical crime count queries only. Never generate SQL. "
                                f"Unknown or ambiguous: clarify. Districts {valid_dists}, categories {valid_cats}. "
                                f"JSON schema {Plan.model_json_schema()}"
                            ),
                        },
                        {"role": "user", "content": text},
                    ],
                },
                timeout=6,
            ).json()
            return Plan.model_validate_json(data["choices"][0]["message"]["content"])
        except Exception:
            pass
    return Plan(intent="clarify")


def _build_actions(f: dict, is_agg: bool) -> list[dict]:
    actions = [
        {"type": "map", "label": "Show on map", "filters": f},
        {"type": "export", "label": "Export results", "filters": f},
    ]
    if not is_agg:
        actions.insert(1, {"type": "heatmap", "label": "View heatmap", "filters": f})
        actions.insert(2, {"type": "hotspots", "label": "Explore hotspots", "filters": f})
        actions.insert(3, {"type": "records", "label": "View related records", "filters": f})
    else:
        actions.insert(1, {"type": "records", "label": "View aggregate table", "filters": f})
    return actions


def _build_suggestions(f: dict, v: dict) -> list[str]:
    suggestions = []
    years = v.get("years") or []
    dists = v.get("districts") or []
    cats_list = v.get("categories") or []
    cur_yr = str(f.get("start") or "")[:4]
    other_yrs = [str(y) for y in years if str(y) != cur_yr]

    if cur_yr and other_yrs:
        suggestions.append(f"What about {other_yrs[-1]}?")
        suggestions.append("Compare both years")
    elif len(years) >= 2:
        suggestions.append(f"Compare {years[-2]} and {years[-1]}")

    if not f.get("district") and dists and dists != ["Statewide"]:
        suggestions.append(f"Show {dists[0]} summary")
    if not f.get("category") and cats_list:
        suggestions.append(f"Show {cats_list[0]} trends")
    suggestions.append("Show monthly trends")
    suggestions.append("What is the source of these crime statistics?")
    return suggestions[:4]


def answer(x, previous):
    t = x.text.lower().strip().strip("?.!")
    f = x.filters.model_dump(mode="json")

    if (
        previous
        and previous["base"] == f
        and (
            re.match(
                r"(and|what about|how about|now|same|break|summari|compare|monthly|yearly|by |show these|export this)",
                t,
            )
            or re.fullmatch(r"\d{4}", t)
        )
    ):
        f = previous["filters"].copy()
    if "selected" in t:
        f = x.filters.model_dump(mode="json")

    src_id = int(f.get("source") or 1)
    info = dataset_info(src_id)
    is_agg = info["data_mode"] == "aggregate"
    v = vocab(src_id)
    valid_dists = v["districts"]
    valid_cats = v["categories"]

    # Direct UI navigation follow-ups ("Show these on the map", "Export this comparison")
    if previous and re.search(r"(show.*on.*map|view.*map|plot.*map)", t):
        return dict(
            text="Applied the current investigation filters to the interactive crime map.",
            refs=[],
            filters=f,
            base=x.filters.model_dump(mode="json"),
            intent="map",
            actions=_build_actions(f, is_agg),
            suggestions=_build_suggestions(f, v),
        )
    if previous and re.search(r"^export\b", t):
        return dict(
            text="Ready to export the current filtered comparison (PDF, Excel, or CSV).",
            refs=[],
            filters=f,
            base=x.filters.model_dump(mode="json"),
            intent="export",
            actions=_build_actions(f, is_agg),
            suggestions=_build_suggestions(f, v),
        )

    # Direct provenance / source question (EN/KN/HI)
    if re.search(r"\b(source|provenance|attribution|license|granularity|where.*data.*from)\b|ಮೂಲ|स्रोत", t):
        src_name = info.get("source_name") or info["label"]
        yr_rng = info.get("year_range") or "Unspecified period"
        gran = info.get("granularity") or "case_level"
        lim = info.get("limitations") or "Observed historical records only."
        attr = info.get("attribution") or ""
        text = (
            f"{info['label']}\n"
            f"Source: {src_name} | Period: {yr_rng} | Granularity: {gran}.\n"
            f"{('License/Attribution: ' + attr + '. ') if attr else ''}"
            f"Limitations: {lim}"
        )
        return dict(
            text=text,
            refs=[],
            filters=f,
            base=x.filters.model_dump(mode="json"),
            intent="source",
            actions=_build_actions(f, is_agg),
            suggestions=_build_suggestions(f, v),
        )

    # Direct available categories question
    if re.search(r"available.*categor|list.*categor|what categor|show.*categor|ವರ್ಗ|श्रेण", t) and not re.search(r"\b\d{4}\b", t):
        text = (
            f"{info['label']}\n"
            f"Available crime categories ({len(valid_cats)}): " + ", ".join(valid_cats) + "."
        )
        return dict(
            text=text,
            refs=[],
            filters=f,
            base=x.filters.model_dump(mode="json"),
            intent="categories",
            actions=_build_actions(f, is_agg),
            suggestions=_build_suggestions(f, v),
        )

    # Handle "Compare both years" using prior turns in the same session
    if previous and re.search(r"compare\s+both\s+years|both\s+years", t):
        prev_yrs = sorted({
            str(y) for y in [
                str(previous.get("filters", {}).get("start") or "")[:4],
                str(previous.get("base", {}).get("start") or "")[:4],
                str(f.get("start") or "")[:4],
                str(f.get("end") or "")[:4],
            ] if re.fullmatch(r"\d{4}", y)
        })
        if len(prev_yrs) < 2 and previous.get("years_seen"):
            prev_yrs = sorted(set(previous["years_seen"]))[-2:]
        if len(prev_yrs) >= 2:
            f["start"] = f"{prev_yrs[0]}-01-01"
            f["end"] = f"{prev_yrs[-1]}-12-31"
            t = f"compare {prev_yrs[0]} and {prev_yrs[-1]}"

    # Build dynamic vocabulary for current dataset
    vocab_map = {k.lower(): k for k in valid_cats + valid_dists}
    for k, val in aliases.items():
        if val in valid_dists or val in valid_cats:
            vocab_map[k] = val
        elif val == "Bengaluru" and "Bengaluru Urban" in valid_dists:
            vocab_map[k] = "Bengaluru Urban"
        elif val == "Fraud" and "Fraud & Economic Offences" in valid_cats:
            vocab_map[k] = "Fraud & Economic Offences"
        elif val == "Assault" and "Assault / Hurt" in valid_cats:
            vocab_map[k] = "Assault / Hurt"

    allowed = set(
        "show crime crimes case cases records recorded historical in for from during between to of and the compare statistics what about how many are there most frequently occur dataset categories category district districts region regions by monthly trends trend yearly year years annual summary summarize summarise selected generate a which count total now same break down all please me with data reported across available karnataka both ತೋರಿಸಿ ಅಪರಾಧ ತಿಂಗಳ ವಾರ್ಷಿಕ ಜಿಲ್ಲೆ दिखाएं अपराध मासिक सालाना".split()
    )
    unknown = []
    hits = set()
    for w in re.sub(r"\d{4}-\d\d-\d\d", " ", t).replace(",", " ").split():
        if w in allowed or re.fullmatch(r"\d{4}", w):
            continue
        m = process.extractOne(w, vocab_map.keys(), scorer=fuzz.ratio, score_cutoff=80)
        if m:
            hits.add(vocab_map[m[0]])
        else:
            if is_agg and valid_dists == ["Statewide"] and w in aliases:
                return dict(
                    text=(
                        f"{info['label']} contains statewide monthly aggregates ({info.get('year_range')}), "
                        f"so district-level breakdowns (such as {aliases[w]}) are not available in this source. "
                        f"Switch the Source selector to an NCRB District-level dataset (2022 or 2014) for district comparisons."
                    ),
                    refs=[],
                    filters=f,
                    base=x.filters.model_dump(mode="json"),
                    intent="clarify",
                    actions=_build_actions(f, is_agg),
                    suggestions=_build_suggestions(f, v),
                )
            unknown.append(w)

    years = re.findall(r"\b\d{4}\b", t)
    dates = re.findall(r"\d{4}-\d\d-\d\d", t)
    intent = (
        "months"
        if ("month" in t or "ತಿಂಗಳ" in t or "मासिक" in t)
        else "districts"
        if (re.search("district|region", t) or "ಜಿಲ್ಲೆ" in t or "जिल" in t)
        else "years"
        if ("year" in t or "compare" in t or "ವಾರ್ಷಿಕ" in t or "साल" in t or (len(years) == 2 and not dates))
        else "categories"
    )
    if re.search("predict|suspect|guilty|who |address|phone|risk", t):
        raise ValueError()
    if unknown or not (
        hits
        or years
        or re.search(
            "record|case|crime|trend|summar|month|year|categor|district|region|count|statistic|ಅಪರಾಧ|अपराध", t
        )
    ):
        plan = fallback(t, valid_dists, valid_cats, has_unknown=bool(unknown))
        if plan.intent == "clarify":
            raise ValueError()
        intent = plan.intent
        hits.update(filter(bool, [plan.category, plan.district]))

    for options, key in [(valid_dists, "district"), (valid_cats, "category")]:
        found = hits.intersection(options)
        if len(found) > 1:
            raise ValueError()
        if found:
            f[key] = found.pop()

    if hits - set(valid_dists) - set(valid_cats):
        raise ValueError()
    if re.search(r"from|between", t) and len(years) != 2:
        raise ValueError()
    if (
        len(years) > 2
        or dates
        and len(dates) != len(years)
        or "compare" in t
        and len(years) < 2
        and intent != "districts"
    ):
        raise ValueError()
    if not years and re.search(r"during|in$", t):
        raise ValueError()
    if dates:
        f.update(start=dates[0], end=dates[-1])
    elif years:
        f.update(start=years[0] + "-01-01", end=years[-1] + "-12-31")

    z = Filters(**f)
    s = stats(z)
    refs = [] if is_agg else [r["id"] for r in rows(query(z).limit(5))]
    label = info["label"]
    scope = " · ".join([label] + [str(val) for k, val in f.items() if k != "source" and val])
    groups = s.get(intent, [])
    lines = ", ".join(str(g["name"]) + ": " + str(g["value"]) for g in groups[:15])
    unit_word = "total reported crimes" if is_agg else "matching records"
    text = f"{scope}\n{s['total']} {unit_word}. " + (
        intent.title() + " — " + lines if lines else ""
    )
    if len(s["years"]) == 2 and intent == "years" and s["years"][1].get("change") is not None:
        text += f" ({s['years'][1]['change']:+}%)"
    if is_agg:
        src_name = info.get("source_name") or label
        yr_rng = info.get("year_range") or ""
        text += f"\nSource: {src_name} ({yr_rng})."
        if "2024" in str(years) or "2025" in str(years) or "IPC/BNS" in s.get("legal_codes", []):
            text += " Note: IPC transitioned to BNS in July 2024; classification changes do not imply frequency changes."

    years_seen = list(previous.get("years_seen", [])) if previous else []
    for y in years:
        if y not in years_seen:
            years_seen.append(y)

    return dict(
        text=text,
        refs=refs,
        filters=f,
        base=x.filters.model_dump(mode="json"),
        intent=intent,
        years_seen=years_seen[-4:],
        actions=_build_actions(f, is_agg),
        suggestions=_build_suggestions(f, v),
    )
