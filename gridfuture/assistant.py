"""AI research assistant.

How it stays honest
  1. A rule-based router works out what is being asked and pulls the answer from the
     platform's own database / engines ("retrieval"). Every fact carries a label
     (OBSERVED / MODEL / ASSUMPTION / SCENARIO) and a source.
  2. If Claude credentials are available, Claude rewrites those facts into a friendlier
     answer. It is given ONLY the retrieved facts. Afterwards every number in Claude's
     text is checked against the facts; if it introduced a number we cannot trace, its
     text is discarded and the plain template answer is shown instead.
  3. With no credentials the template answer is used. Nothing is invented either way.
"""
import json
import os
import re

from . import service as S
from .config import SCENARIOS, TECH_LABEL, TECHS

MODEL = os.environ.get("GRIDFUTURE_LLM_MODEL", "claude-opus-5-5")
EXAMPLES = [
    "Which countries will experience the fastest electricity demand growth by 2035?",
    "Why is natural gas generation expected to increase in certain markets?",
    "Which countries could face renewable electricity supply constraints?",
    "What happens if global AI electricity consumption doubles?",
    "Where might an international wind energy developer identify promising markets?",
    "Why did the electricity forecast for Germany change?",
    "What will India's electricity mix look like in 2040?",
]


def _find_country(text):
    e = S.engine()
    t = " " + text.lower() + " "
    best = None
    for iso, s in e["states"].items():
        n = re.sub(r"\s*\(.*\)", "", s["name"]).lower()
        if re.search(r"(?<![a-z])" + re.escape(n) + r"(?![a-z])", t) and (best is None or len(n) > len(best[1])):
            best = (iso, n)
    alias = {"us": "USA", "u.s.": "USA", "usa": "USA", "america": "USA", "uk": "GBR", "britain": "GBR", "korea": "KOR"}
    if not best:
        for k, iso in alias.items():
            if re.search(r"(?<![a-z])" + re.escape(k) + r"(?![a-z])", t):
                return iso
    return best[0] if best else None


def _year(text, default=2035):
    m = re.search(r"\b(20[2-5]\d)\b", text)
    return min(2050, max(2026, int(m.group(1)))) if m else default


def _fact(label, value, kind, source):
    return dict(label=label, value=value, kind=kind, source=source)


def answer(question, allow_llm=True):
    ql = question.lower()
    year = _year(ql)
    iso = _find_country(ql)
    E, facts, text, links = S.SRC["ember"], [], "", []
    model_src = dict(name="GridFuture demand & mix engines", url="#/methodology")

    if ("chang" in ql or "revis" in ql or "differ" in ql) and ("forecast" in ql or "why" in ql):
        revs = S.revisions()
        if len(revs) >= 2:
            a, b = revs[-1]["run_id"] if revs[-1]["kind"] == "reconstructed" else revs[0]["run_id"], [r for r in revs if r["kind"] == "live"][-1]["run_id"]
            cmp_ = S.revision_compare(a, b, iso)
            if iso and cmp_.get("country"):
                c = cmp_["country"]
                y35 = next((r for r in c["years"] if r["year"] == 2035), None)
                if y35:
                    facts.append(_fact(f"{c['name']} 2035 demand, earlier vintage", f"{y35['demand_twh_a']:,.0f} TWh", "MODEL", model_src))
                    facts.append(_fact(f"{c['name']} 2035 demand, current forecast", f"{y35['demand_twh_b']:,.0f} TWh", "MODEL", model_src))
                for w in c["why"]:
                    facts.append(_fact("Reason", w, "OBSERVED", E))
                text = (f"The archive holds {len(revs)} forecast vintage(s). Comparing the reconstructed 'data through 2023' vintage with the "
                        f"current run for {c['name']}: " + " ".join(f"{f['label']}: {f['value']}." for f in facts))
                text += " Note: the live archive only began with the first run of this platform, so week- or month-ago comparisons build up over time."
            else:
                w = cmp_["world"]
                for r in w:
                    facts.append(_fact(f"World demand {r['year']}: earlier vs current", f"{r['demand_twh_a']:,.0f} vs {r['demand_twh_b']:,.0f} TWh", "MODEL", model_src))
                text = "Comparing the reconstructed 2023-data vintage with the current forecast: " + "; ".join(f"{f['label']}: {f['value']}" for f in facts) + "."
            links.append("#/feed")
    elif "fastest" in ql or ("demand" in ql and ("grow" in ql or "rank" in ql)) and not iso:
        ov = S.overview("current_policies", "WORLD")
        rows = ov["movers"]["fastest"]
        for r in rows[:8]:
            facts.append(_fact(r["name"], f"{r['growth_pct_yr']:.1f}% a year to 2035 (+{r['added_twh']:,.0f} TWh)", "MODEL", model_src))
        big = ov["movers"]["largest"][:5]
        for r in big:
            facts.append(_fact(f"{r['name']} (largest absolute increase)", f"+{r['added_twh']:,.0f} TWh by 2035", "MODEL", model_src))
        text = ("Fastest forecast demand growth to 2035 (countries above 5 TWh, central case): "
                + "; ".join(f"{f['label']} {f['value']}" for f in facts[:8])
                + ". In absolute terms the biggest additions are: " + "; ".join(f"{f['label'].split(' (')[0]} {f['value']}" for f in facts[8:])
                + ". These are model forecasts with wide uncertainty for small, fast-growing systems.")
        links.append("#/overview")
    elif "gas" in ql and ("why" in ql or "increas" in ql or "rise" in ql):
        if iso:
            ex = S.explain(iso, "gas", year)
            a = ex["answers"]
            facts.append(_fact(a["q1_what"]["text"], "", "MODEL", model_src))
            for f in a["q6_factors"]["items"]:
                facts.append(_fact(f["factor"], f"{f['contribution']:+,.1f} TWh", f["kind"], model_src))
            text = a["q1_what"]["text"] + " " + a["q2_why"]["text"] + " " + a["q3_how"]["text"]
            links.append(f"#/explain?iso={iso}&target=gas&year={year}")
        else:
            d = S.q("""select f.iso3, f.gen_twh g35, h.gen_twh g0 from fc_tech f join fc_meta m using (iso3)
                       join elec_hist h on h.iso3=f.iso3 and h.tech='gas' and h.year=m.last_obs_year
                       where f.scenario='current_policies' and f.tech='gas' and f.year=2035""")
            names = S.engine()["countries"].set_index("iso3").name
            d["add"] = d.g35 - d.g0
            up = d[d["add"] > 0.5].nlargest(8, "add")
            for r in up.itertuples():
                facts.append(_fact(names[r.iso3], f"gas generation {r.g0:,.0f} -> {r.g35:,.0f} TWh by 2035", "MODEL", model_src))
            facts.append(_fact("Countries where gas generation rises by 2035", f"{int((d['add'] > 0.5).sum())} of {len(d)}", "MODEL", model_src))
            text = ("In this model fossil fuels fill whatever demand clean sources do not cover. Gas rises where demand grows faster than "
                    "solar, wind, hydro and nuclear are being added, and where gas is already the main fossil fuel or coal's share is declining. "
                    "Largest increases: " + "; ".join(f"{f['label']}: {f['value']}" for f in facts[:-1]) + f". {facts[-1]['label']}: {facts[-1]['value']}."
                    " This describes the model's logic, not proven cause and effect.")
            links.append("#/technology?tech=gas")
    elif "constraint" in ql or "curtail" in ql or "bottleneck" in ql or ("supply" in ql and "renewable" in ql):
        d = S.q("""select iso3, vre_share*100 v, curtailed_twh c, demand_twh from fc_year
                   where scenario='current_policies' and year=? and vre_cap_binding""", [year])
        names = S.engine()["countries"].set_index("iso3").name
        d = d.sort_values("demand_twh", ascending=False)
        facts.append(_fact(f"Countries where solar + wind hit the assumed 70% grid limit by {year}", f"{len(d)}", "MODEL", model_src))
        for r in d.head(10).itertuples():
            facts.append(_fact(names[r.iso3], f"solar + wind at {r.v:.0f}% of generation; surplus {r.c:.1f} TWh", "MODEL", model_src))
        text = (f"By {year}, {len(d)} countries reach the assumed ceiling on variable renewables (70% of generation - an ASSUMPTION, not a measured limit). "
                "The largest are: " + "; ".join(f"{f['label']} ({f['value']})" for f in facts[1:]) +
                ". In these markets storage, transmission and flexible demand - not generation - become the constraint.")
        links.append("#/opportunities")
    elif ("ai" in re.findall(r"[a-z]+", ql) or "data cent" in ql or "datacent" in ql) and ("what" in ql or "if" in ql or "double" in ql):
        a = S.overview("current_policies", "WORLD")["series"]
        b = S.overview("high_ai", "WORLD")["series"]
        for y in (2035, 2050):
            i = a["years"].index(y)
            facts.append(_fact(f"World demand {y}: central vs high-AI", f"{a['demand'][i]:,.0f} vs {b['demand'][i]:,.0f} TWh", "SCENARIO", model_src))
            facts.append(_fact(f"World power emissions {y}: central vs high-AI", f"{a['emissions'][i]:,.0f} vs {b['emissions'][i]:,.0f} MtCO2e", "SCENARIO", model_src))
            facts.append(_fact(f"Clean share {y}: central vs high-AI", f"{a['clean_share'][i]:.1f}% vs {b['clean_share'][i]:.1f}%", "SCENARIO", model_src))
        facts.append(_fact("High-AI scenario assumption", "+1,000 TWh of world data-centre demand by 2035, shared by country size, still growing after", "ASSUMPTION", model_src))
        text = ("The 'High AI & data-centre growth' scenario adds 1,000 TWh of data-centre demand by 2035 (an assumption you can change in the Simulator). "
                + " ".join(f"{f['label']}: {f['value']}." for f in facts[:-1]) +
                " Because clean additions follow their own pace in this model, most of the extra demand is met by fossil generation, so emissions rise.")
        links.append("#/simulator")
    elif "wind" in ql and ("develop" in ql or "where" in ql or "market" in ql or "promising" in ql):
        op = S.opportunities("developer", weights=dict(resource=35, growth=25, size=20, headroom=20, displace=0))
        d = S.opportunity_table()
        d = d.set_index("iso3")
        rows = sorted(op["rows"], key=lambda r: -(r["score"] + d.wind_cf.rank(pct=True)[r["iso3"]] * 20))[:8]
        for r in rows:
            facts.append(_fact(r["name"], f"score {r['score']:.0f}/100; wind output {r['metrics']['wind_cf']:.0f}% of maximum; demand +{r['metrics']['growth']:.1f}%/yr", "MODEL", model_src))
        text = ("Screening for a wind developer (weights: resource 35, growth 25, size 20, grid headroom 20): "
                + "; ".join(f"{f['label']} ({f['value']})" for f in facts) +
                ". A high score is a reason to investigate, not a guarantee; political and currency risk are not scored.")
        links.append("#/opportunities")
    elif iso:
        c = S.country(iso)
        s = c["series"]
        if year in s["years"]:
            i, i0 = s["years"].index(year), s["years"].index(c["last_obs_year"])
            facts.append(_fact(f"{c['name']} demand {c['last_obs_year']}", f"{s['demand'][i0]:,.0f} TWh", "OBSERVED", E))
            facts.append(_fact(f"{c['name']} demand {year}", f"{s['demand'][i]:,.0f} TWh (80% range {s['demand_lo'][i]:,.0f}-{s['demand_hi'][i]:,.0f})", "MODEL", model_src))
            tot = sum(s["gen"][t][i] for t in TECHS)
            mix = sorted(((t, s["gen"][t][i] / tot * 100) for t in TECHS), key=lambda x: -x[1])[:5]
            for t, v in mix:
                facts.append(_fact(f"{TECH_LABEL[t]} share {year}", f"{v:.0f}%", "MODEL", model_src))
            facts.append(_fact(f"Grid carbon intensity {c['last_obs_year']} -> {year}", f"{s['intensity'][i0]:.0f} -> {s['intensity'][i]:.0f} gCO2/kWh", "MODEL", model_src))
            text = f"{c['name']} in {year} (central case): " + "; ".join(f"{f['label']}: {f['value']}" for f in facts) + "."
            links.append(f"#/country?iso={iso}")
    if not facts:
        return dict(question=question, text=("I can only answer from this platform's data and models. Try asking about a country and year, "
                                             "the fastest-growing markets, gas, renewable constraints, the AI scenario, wind markets, or why a forecast changed."),
                    facts=[], links=[], mode="none", examples=EXAMPLES)
    out = dict(question=question, text=text, facts=facts, links=links, mode="template", examples=EXAMPLES)
    llm = _llm(question, facts, text) if allow_llm else None
    if llm:
        out.update(text=llm, mode="claude")
    return out


def _numbers(s):
    return {n.replace(",", "").rstrip(".") for n in re.findall(r"\d[\d,]*\.?\d*", s)}


def _llm(question, facts, template_text):
    """Optional: let Claude rephrase verified facts. Returns None if unavailable or if it fails the number check."""
    if os.environ.get("GRIDFUTURE_DISABLE_LLM") == "1":
        return None
    try:
        import anthropic
        client = anthropic.Anthropic(max_retries=1, timeout=40.0)
        resp = client.beta.messages.create(
            model=MODEL, max_tokens=4000,
            betas=["server-side-fallback-2026-07-01"], fallbacks="default",
            output_config={"effort": "low"},
            system=("You explain electricity-market model results to non-experts (students, professors, business people). "
                    "Use ONLY the facts provided. Do not add any number, country, date or source that is not in the facts. "
                    "Say which statements are observed data and which are model forecasts, scenarios or assumptions. "
                    "Plain language, under 170 words, no markdown."),
            messages=[{"role": "user", "content": f"Question: {question}\n\nVerified facts (JSON):\n{json.dumps(facts)}\n\n"
                                                    f"Context from the platform:\n{template_text}"}],
        )
        if resp.stop_reason != "end_turn":
            return None
        txt = "".join(b.text for b in resp.content if b.type == "text").strip()
        allowed = _numbers(json.dumps(facts) + " " + template_text + " " + question)
        if not txt or any(n not in allowed for n in _numbers(txt)):
            return None      # it introduced a number we cannot trace -> reject
        return txt
    except Exception:
        return None
