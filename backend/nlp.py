from typing import Literal
from .data import *
import re, httpx
from rapidfuzz import process, fuzz

aliases = {
    "bangalore": "Bengaluru",
    "bengaluru": "Bengaluru",
    "mysore": "Mysuru",
    "stolen": "Theft",
    "stealing": "Theft",
    "break-in": "Burglary",
    "scam": "Fraud",
    "cheating": "Fraud & Economic Offences",
    "cybercrime": "Cyber Crime",
    "women": "Crime Against Women",
    "children": "Crime Against Children",
    "चोरी": "Theft",
    "ಕಳ್ಳತನ": "Theft",
    "దొంగతనం": "Theft",
    "ಬೆಂಗಳೂರು": "Bengaluru",
    "बेंगलुरु": "Bengaluru",
    "బెంగళూరు": "Bengaluru",
}


class Question(BaseModel):
    fresh: bool = False
    text: str = Field(min_length=1, max_length=400)
    filters: Filters = Field(default_factory=Filters)


class Plan(BaseModel, extra="forbid"):
    intent: Literal["months", "categories", "districts", "years", "total", "source", "clarify"]
    district: str = ""
    category: str = ""


def fallback(text, valid_dists, valid_cats):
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


def answer(x, previous):
    t = x.text.lower().strip().strip("?.!")
    f = x.filters.model_dump(mode="json")
    if (
        previous
        and previous["base"] == f
        and (
            re.match(
                r"(and|what about|how about|now|same|break|summari|compare|monthly|yearly|by )",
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
    valid_dists = available_districts(src_id)
    valid_cats = available_categories(src_id)

    # Direct provenance / source question
    if re.search(r"\b(source|provenance|attribution|license|granularity|where.*data.*from)\b", t):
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
        )

    # Direct available categories question
    if re.search(r"available.*categor|list.*categor|what categor|show.*categor", t) and not re.search(r"\b\d{4}\b", t):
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
        )

    # Build dynamic vocabulary for current dataset
    vocab = {k.lower(): k for k in valid_cats + valid_dists}
    for k, v in aliases.items():
        if v in valid_dists or v in valid_cats:
            vocab[k] = v
        elif v == "Bengaluru" and "Bengaluru Urban" in valid_dists:
            vocab[k] = "Bengaluru Urban"
        elif v == "Fraud" and "Fraud & Economic Offences" in valid_cats:
            vocab[k] = "Fraud & Economic Offences"

    allowed = set(
        "show crime crimes case cases records recorded historical in for from during between to of and the compare statistics what about how many are there most frequently occur dataset categories category district districts region regions by monthly trends trend yearly year years annual summary summarize summarise selected generate a which count total now same break down all please me with data reported across available karnataka".split()
    )
    unknown = []
    hits = set()
    for w in re.sub(r"\d{4}-\d\d-\d\d", " ", t).replace(",", " ").split():
        if w in allowed or re.fullmatch(r"\d{4}", w):
            continue
        m = process.extractOne(w, vocab.keys(), scorer=fuzz.ratio, score_cutoff=80)
        if m:
            hits.add(vocab[m[0]])
        else:
            # Check if user asked for Bengaluru/Mysuru etc. in a statewide-only dataset
            if info["data_mode"] == "aggregate" and valid_dists == ["Statewide"] and w in aliases:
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
                )
            unknown.append(w)

    years = re.findall(r"\b\d{4}\b", t)
    dates = re.findall(r"\d{4}-\d\d-\d\d", t)
    intent = (
        "months"
        if "month" in t
        else "districts"
        if re.search("district|region", t)
        else "years"
        if "year" in t or "compare" in t or len(years) == 2 and not dates
        else "categories"
    )
    if re.search("predict|suspect|guilty|who |address|phone|risk", t):
        raise ValueError()
    if unknown or not (
        hits
        or years
        or re.search(
            "record|case|crime|trend|summar|month|year|categor|district|region|count|statistic", t
        )
    ):
        plan = fallback(t, valid_dists, valid_cats)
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
    is_agg = info["data_mode"] == "aggregate"
    refs = [] if is_agg else [r["id"] for r in rows(query(z).limit(5))]
    label = info["label"]
    scope = " · ".join([label] + [str(v) for k, v in f.items() if k != "source" and v])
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
    return dict(
        text=text,
        refs=refs,
        filters=f,
        base=x.filters.model_dump(mode="json"),
        intent=intent,
    )
