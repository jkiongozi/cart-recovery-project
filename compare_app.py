"""Compare the two agents: agent.py (seven core business policies, enforced in code) and agent2.py (no
policies). Run both on the same carts with one click, or compare everything they have saved.

Run:  streamlit run compare_app.py     (or double-click run_compare_app.bat)
Running the agents needs OPENAI_API_KEY in .env (a little credit). The saved-results tab works without it.
"""
import os

import altair as alt
import pandas as pd
import streamlit as st

st.set_page_config(page_title="With vs. without policies · Cart Recovery", page_icon="⚖️", layout="wide")
alt.data_transformers.disable_max_rows()

st.markdown("""
<style>
.block-container {padding-top: 1.6rem; padding-bottom: 3rem; max-width: 1440px;}
[data-testid="stAppViewContainer"] {
    background: radial-gradient(900px 500px at 10% -10%, rgba(139,123,255,.14), transparent 60%),
                radial-gradient(700px 400px at 100% 0%, rgba(45,212,191,.08), transparent 60%), #0A0D14;}
[data-testid="stHeader"] {background: transparent;}
h1, h2, h3 {letter-spacing: -.02em;}

/* Hero */
.hero {position: relative; overflow: hidden; padding: 1.8rem 2rem; border-radius: 22px; margin-bottom: 1.3rem;
       background: linear-gradient(135deg, rgba(139,123,255,.16), rgba(20,25,39,.6) 45%, rgba(255,122,89,.10));
       border: 1px solid rgba(139,123,255,.28); box-shadow: 0 20px 60px -30px rgba(139,123,255,.55);}
.hero:after {content: ""; position: absolute; right: -60px; top: -60px; width: 260px; height: 260px; border-radius: 50%;
             background: radial-gradient(circle, rgba(45,212,191,.22), transparent 70%);}
.hero h1 {font-size: 2.2rem; font-weight: 800; margin: 0 0 .35rem 0; line-height: 1.1;
          background: linear-gradient(90deg, #FFFFFF 0%, #C9C1FF 55%, #FFB49F 100%);
          -webkit-background-clip: text; background-clip: text; color: transparent;}
.hero p {margin: 0; color: #A3A9BC; font-size: .95rem;}
.hero .tag {display: inline-flex; align-items: center; gap: .45rem; font-size: .7rem; font-weight: 700;
            letter-spacing: .1em; text-transform: uppercase; padding: .28rem .75rem; border-radius: 999px;
            color: #C9C1FF; background: rgba(139,123,255,.14); border: 1px solid rgba(139,123,255,.35); margin-bottom: .7rem;}
.hero .tag:before {content: ""; width: 7px; height: 7px; border-radius: 50%; background: #2DD4BF;
                   box-shadow: 0 0 0 0 rgba(45,212,191,.7); animation: pulse 2s infinite;}
@keyframes pulse {0% {box-shadow: 0 0 0 0 rgba(45,212,191,.6);} 70% {box-shadow: 0 0 0 8px rgba(45,212,191,0);}
                  100% {box-shadow: 0 0 0 0 rgba(45,212,191,0);}}

/* KPI cards */
.kpi {position: relative; border-radius: 16px; padding: 1rem 1.1rem .95rem; height: 100%; overflow: hidden;
      background: linear-gradient(180deg, rgba(23,29,45,.95), rgba(15,19,32,.95));
      border: 1px solid #232A3B; transition: transform .18s ease, border-color .18s ease, box-shadow .18s ease;}
.kpi:hover {transform: translateY(-3px); border-color: var(--accent);
            box-shadow: 0 14px 34px -18px var(--accent);}
.kpi:before {content: ""; position: absolute; left: 0; right: 0; top: 0; height: 3px;
             background: linear-gradient(90deg, var(--accent), transparent);}
.kpi:after {content: ""; position: absolute; right: -30px; bottom: -40px; width: 110px; height: 110px; border-radius: 50%;
            background: var(--accent); opacity: .08; filter: blur(4px);}
.kpi .label {font-size: .68rem; text-transform: uppercase; letter-spacing: .1em; color: #8A91A6; font-weight: 700;}
.kpi .value {font-size: 1.75rem; font-weight: 800; letter-spacing: -.03em; margin-top: .2rem; color: #F4F5FA;
             font-variant-numeric: tabular-nums;}
.kpi .note {font-size: .76rem; color: #7C8499; margin-top: .1rem;}

/* Section titles */
.section {font-size: 1.05rem; font-weight: 700; margin: .9rem 0 .1rem 0; display: flex; align-items: center; gap: .55rem;}
.section:before {content: ""; width: 4px; height: 1.05rem; border-radius: 4px;
                 background: linear-gradient(180deg, #8B7BFF, #2DD4BF);}
.sub {font-size: .84rem; color: #8A91A6; margin: 0 0 .55rem .95rem;}

/* Chips */
.chip {display: inline-block; padding: .22rem .7rem; border-radius: 999px; font-size: .74rem; font-weight: 500;
       border: 1px solid #2A3247; margin: 0 .3rem .4rem 0; background: #171D2D; color: #C3C8D6;}

/* Tabs as a segmented control */
.stTabs [data-baseweb="tab-list"] {gap: .3rem; padding: .3rem; border-radius: 14px; background: #10141F;
                                   border: 1px solid #232A3B; width: fit-content;}
.stTabs [data-baseweb="tab"] {border-radius: 10px; padding: .45rem 1.1rem; background: transparent; color: #9AA1B5;
                              font-weight: 600; height: auto;}
.stTabs [data-baseweb="tab"]:hover {color: #E7E9F0; background: rgba(139,123,255,.08);}
.stTabs [aria-selected="true"] {background: linear-gradient(135deg, #6F5FD6, #8B7BFF) !important; color: #fff !important;
                                box-shadow: 0 6px 18px -8px rgba(139,123,255,.8);}
.stTabs [data-baseweb="tab-highlight"], .stTabs [data-baseweb="tab-border"] {display: none;}

/* Buttons */
.stButton > button {border-radius: 12px; border: 1px solid #2A3247; background: #141927; color: #D5D9E4;
                    font-weight: 500; text-align: left; justify-content: flex-start; transition: all .15s ease;}
.stButton > button:hover {border-color: #8B7BFF; color: #fff; background: rgba(139,123,255,.12);
                          transform: translateX(2px);}

/* Sidebar */
[data-testid="stSidebar"] h3 {font-size: .78rem; text-transform: uppercase; letter-spacing: .12em; color: #8A91A6;}

/* Chat */
[data-testid="stChatMessage"] {border-radius: 16px; border: 1px solid #1E2434; background: rgba(20,25,39,.6);
                               padding: .9rem 1rem;}
[data-testid="stChatInput"] textarea {font-size: .95rem;}
[data-testid="stChatInput"] > div {border-radius: 16px; border: 1px solid #2A3247;
                                   box-shadow: 0 10px 30px -18px rgba(139,123,255,.6);}

/* Tables, expanders, charts */
div[data-testid="stExpander"] details {border-radius: 14px; border: 1px solid #232A3B; background: #10141F;}
[data-testid="stDataFrame"] {border-radius: 14px; overflow: hidden; border: 1px solid #232A3B;}
[data-testid="stVegaLiteChart"] {background: #10141F; border: 1px solid #1E2434; border-radius: 16px; padding: .8rem;}
</style>""", unsafe_allow_html=True)

# ---------- Helpers ----------
def show(chart):
    try:
        st.altair_chart(chart, width="stretch")
    except TypeError:
        st.altair_chart(chart, use_container_width=True)


def table(df, **kw):
    try:
        st.dataframe(df, hide_index=True, width="stretch", **kw)
    except TypeError:
        st.dataframe(df, hide_index=True, use_container_width=True, **kw)


def kpi(col, label, value, note, accent):
    col.markdown(f'<div class="kpi" style="--accent:{accent}"><div class="label">{label}</div>'
                 f'<div class="value">{value}</div><div class="note">{note}</div></div>', unsafe_allow_html=True)


def heading(title, sub=""):
    st.markdown(f'<div class="section">{title}</div>' + (f'<div class="sub">{sub}</div>' if sub else ""),
                unsafe_allow_html=True)


def clean(chart, height):
    return (chart.properties(height=height, background="transparent")
            .configure_view(strokeWidth=0)
            .configure_axis(labelColor="#9AA1B5", titleColor="#9AA1B5", gridColor="#1E2434", domainColor="#2A3247")
            .configure_legend(labelColor="#C3C8D6", titleColor="#9AA1B5")
            .configure_title(color="#E7E9F0", fontSize=13, anchor="start"))


def box():
    try:
        return st.container(border=True)
    except TypeError:          # older Streamlit has no border option
        return st.container()


def money(x):
    try:
        return f"${float(x):,.2f}"
    except (TypeError, ValueError):
        return "-"


POLICY, NOPOLICY = "With policies (agent.py)", "No policies (agent2.py)"
COLOURS = alt.Scale(domain=[POLICY, NOPOLICY], range=["#8B7BFF", "#FF7A59"])


@st.cache_resource(show_spinner="Loading both agents and the carts...")
def load():
    import agent
    import agent2
    return agent, agent2


agent, agent2 = load()
DATA = agent.DATA_DIR


def offer_label(offer, pct):
    offer = str(offer or "other")
    if offer == "percent discount":
        return f"{float(pct):g}% discount" if pct not in (None, "") and not pd.isna(pct) else "% discount"
    return {"no contact": "No contact", "reminder": "Message, no incentive", "free shipping": "Message + free shipping",
            "dollar discount": "Dollar discount", "gift or other incentive": "Gift or other incentive"}.get(offer, offer.capitalize())


def cart_facts(cid):
    c = agent.BY_ID.get(str(cid))
    if not c:
        return {}
    return {"cart_value": c["cart_value"], "customer": "returning" if c["previous_orders"] else "first-time",
            "checkout": "reached checkout" if c["reached_checkout"] else "cart only", "intent": agent.intent(c)[0]}


def from_policy_decisions(evs):
    rows = []
    for e in evs:
        r, fin = e["record"], e["fin"]
        rows.append({"cart_id": r["cart_id"], "p_strategy": r["recommended_strategy"], "p_plan": r["plan_after_policy_checks"],
                     "p_category": r["action_category"], "p_cost": fin["incentive_cost_if_recovered"],
                     "p_changed": bool(r["changed_by_policy"]),
                     "p_changes": " | ".join(x for x in [r["policy_changes"], r["proposals_for_management"]] if x),
                     "p_priority": r["recovery_priority"], "p_reason": r["justification"]})
    return pd.DataFrame(rows)


def from_agent2_rows(rows):
    out = []
    for r in rows:
        out.append({"cart_id": r["cart_id"], "a2_action": r.get("action", ""),
                    "a2_offer": offer_label(r.get("offer_type"), r.get("discount_percent")),
                    "a2_pct": r.get("discount_percent"), "a2_day": r.get("send_on_day"), "a2_cost": r.get("cost", 0.0),
                    "a2_check": r.get("check", ""), "a2_breaks": str(r.get("check", "")).startswith("Breaks"),
                    "a2_reason": r.get("reason", "")})
    return pd.DataFrame(out)


def combine(p, n):
    if p.empty or n.empty:
        return pd.DataFrame()
    df = p.merge(n, on="cart_id", how="inner")
    facts = pd.DataFrame([{"cart_id": c, **cart_facts(c)} for c in df["cart_id"]])
    return facts.merge(df, on="cart_id")


def show_comparison(df, key):
    if df.empty:
        st.info("No cart has a decision from both agents yet. If you just ran them, open "
                "'What each agent did in the last run' above to see why.")
        return
    k = st.columns(5)
    kpi(k[0], "Carts compared", f"{len(df)}", f"worth {money(df['cart_value'].sum())}", "#8B7BFF")
    kpi(k[1], "Incentive cost, with policies", money(df["p_cost"].sum()), "if every cart is recovered", "#8B7BFF")
    kpi(k[2], "Incentive cost, no policies", money(pd.to_numeric(df["a2_cost"], errors="coerce").sum()),
        "if every cart is recovered", "#FF7A59")
    kpi(k[3], "No-policy choices that break a policy", f"{int(df['a2_breaks'].sum())} of {len(df)}",
        "would have been stopped", "#FBBF24")
    pcts = pd.to_numeric(df["a2_pct"], errors="coerce").dropna()
    kpi(k[4], "Discounts without policies", f"{len(pcts)}",
        f"average {pcts.mean():.1f}% · largest {pcts.max():g}%" if len(pcts) else "none offered", "#2DD4BF")
    st.write("")

    left, right = st.columns([1.3, 1])
    with left:
        heading("Incentive cost per cart", "What each agent's plan would cost if the cart is recovered.")
        cost = pd.concat([
            pd.DataFrame({"cart_id": df["cart_id"], "agent": POLICY, "cost": df["p_cost"]}),
            pd.DataFrame({"cart_id": df["cart_id"], "agent": NOPOLICY, "cost": pd.to_numeric(df["a2_cost"], errors="coerce")})])
        show(clean(alt.Chart(cost).mark_bar(cornerRadiusTopRight=3, cornerRadiusBottomRight=3).encode(
            y=alt.Y("cart_id:N", title=None), yOffset="agent:N", x=alt.X("cost:Q", title="Incentive cost ($)"),
            color=alt.Color("agent:N", title=None, scale=COLOURS, legend=alt.Legend(orient="bottom")),
            tooltip=["cart_id:N", "agent:N", alt.Tooltip("cost:Q", format="$,.2f")]), max(220, 34 * len(df))))
    with right:
        heading("What each agent chose", "Plans after the checks (with policies) against the AI's free choice.")
        mix = pd.concat([
            df[["p_category"]].rename(columns={"p_category": "choice"}).assign(agent=POLICY),
            df[["a2_offer"]].rename(columns={"a2_offer": "choice"}).assign(agent=NOPOLICY)])
        mix = mix.groupby(["agent", "choice"]).size().reset_index(name="carts")
        show(clean(alt.Chart(mix).mark_bar(cornerRadiusTopRight=3, cornerRadiusBottomRight=3).encode(
            y=alt.Y("choice:N", title=None, sort="-x"), yOffset="agent:N", x=alt.X("carts:Q", title="Carts"),
            color=alt.Color("agent:N", title=None, scale=COLOURS, legend=alt.Legend(orient="bottom")),
            tooltip=["agent:N", "choice:N", "carts:Q"]), max(220, 30 * mix["choice"].nunique())))

    broken = (df.loc[df["a2_breaks"], "a2_check"].str.removeprefix("Breaks ").str.split("; ").explode()
              .str.extract(r"^(Policy \d)")[0].dropna())
    if len(broken):
        heading("Which policies the no-policy AI would break", "Counted from the after-the-fact check; the AI "
                "never saw it.")
        names = {"Policy 2": "Policy 2 · timing and communication", "Policy 3": "Policy 3 · discount eligibility",
                 "Policy 5": "Policy 5 · cost limits and no offer in the first message"}
        cnt = broken.map(lambda x: names.get(x, x)).value_counts().rename_axis("policy").reset_index(name="times")
        show(clean(alt.Chart(cnt).mark_bar(color="#FBBF24", cornerRadiusTopRight=4, cornerRadiusBottomRight=4).encode(
            y=alt.Y("policy:N", title=None, sort="-x"), x=alt.X("times:Q", title="Times"),
            tooltip=["policy:N", "times:Q"]), 40 * len(cnt) + 60))

    heading("Side by side", "One row per cart.")
    view = df.assign(a2_cost=pd.to_numeric(df["a2_cost"], errors="coerce"))[[
        "cart_id", "cart_value", "customer", "checkout", "intent", "p_priority", "p_plan", "p_cost", "p_changes",
        "a2_offer", "a2_day", "a2_cost", "a2_check", "p_strategy", "a2_action"]]
    table(view, column_config={
        "cart_value": st.column_config.NumberColumn("Value", format="$%.2f"), "intent": "Intent",
        "p_priority": "Priority (policies)", "p_plan": "Plan after checks (policies)",
        "p_cost": st.column_config.NumberColumn("Cost (policies)", format="$%.2f"),
        "p_changes": "Changed by the policies", "a2_offer": "Choice (no policies)", "a2_day": "Day (no policies)",
        "a2_cost": st.column_config.NumberColumn("Cost (no policies)", format="$%.2f"),
        "a2_check": "Would it break a policy?", "p_strategy": "Strategy (policies)", "a2_action": "Action (no policies)"})
    with st.expander("💬 Each agent's reasons"):
        for _, r in df.iterrows():
            st.markdown(f"**{r['cart_id']}** · {money(r['cart_value'])} · {r['customer']}, {r['checkout']}  \n"
                        f"- *With policies:* {r['p_reason']}  \n- *No policies:* {r['a2_reason']}")
    st.download_button("⬇️ Download this comparison (CSV)", df.to_csv(index=False).encode("utf-8-sig"),
                       f"agent_comparison_{key}.csv", "text/csv", key=f"dl_{key}")


def _tools_used(messages):
    names = []
    for m in messages:
        for c in m.get("tool_calls") or []:
            names.append(c["function"]["name"])
    return names


def _review(module, prompt, ids, collect):
    """Run one agent until every cart has a decision: if it stops early (for example it answers in text, or a
    record was sent back as incomplete), ask once more and require submit_review. Returns (rows, trace)."""
    messages = [{"role": "system", "content": module.SYSTEM_PROMPT},
                {"role": "user", "content": f"{prompt}: {', '.join(ids)}"}]
    got, answer, error = [], "", ""
    for attempt in range(3):
        try:
            answer = module.run_agent(messages, force_first="submit_review" if attempt else None) or ""
        except Exception as e:
            error = str(e)
            break
        got += collect(module)
        done = {r["cart_id"] for r in got}
        missing = [i for i in ids if i not in done]
        if not missing:
            break
        messages.append({"role": "user", "content": (
            f"You have not submitted a decision for these carts: {', '.join(missing)}. Call submit_review now for "
            "exactly these carts, with every field filled in. Do not reply in text.")})
    seen, rows = set(), []
    for r in got:
        if r["cart_id"] not in seen:
            seen.add(r["cart_id"])
            rows.append(r)
    return rows, {"decided": sorted(seen), "tools": sorted(set(_tools_used(messages))),
                  "answer": ("ERROR: " + error) if error else answer}


def run_both(chosen):
    warnings, agents = [], {}
    with st.spinner("Agent with policies is reviewing the carts..."):
        evs, agents[POLICY] = _review(agent, "Review these carts and give a recovery strategy for each", chosen,
                                      lambda m: [{"cart_id": e["cart"]["cart_id"], "ev": e} for e in m.LAST_DECISIONS])
    with st.spinner("Agent without policies is reviewing the same carts..."):
        rows, agents[NOPOLICY] = _review(agent2, "Review these carts and recommend what to do for each", chosen,
                                         lambda m: list(m.LAST_ROWS))
    for name, part in agents.items():
        if part["answer"].startswith("ERROR"):
            warnings.append(f"{name} stopped with an error: {part['answer'][7:300]}")
        left = [c for c in chosen if c not in part["decided"]]
        if left:
            warnings.append(f"{name} did not decide {len(left)} of {len(chosen)} carts ({', '.join(left)}), "
                            "even after being asked again. Open 'What each agent did' below.")
    df = combine(from_policy_decisions([r["ev"] for r in evs]), from_agent2_rows(rows))
    return df, {"carts": chosen, "agents": agents, "warnings": warnings}


# ---------- Hero ----------
st.markdown("""<div class="hero"><div class="tag">With vs. without policies</div>
<h1>Same carts, two agents</h1>
<p>agent.py decides within the seven core business policies, enforced in code. agent2.py decides with no
policies at all; a policy check is added afterwards, which it never sees. Compare what each one recommends and
what it would cost.</p></div>""", unsafe_allow_html=True)

tab_ask, tab_run, tab_saved = st.tabs(["💬 Ask both agents", "▶️ Run both agents", "🗂️ All saved results"])

EXAMPLES = ["Review my 3 carts with the highest purchase intent",
            "Review my 3 highest-value carts from first-time buyers",
            "Review 3 returning customers' carts that reached checkout",
            "How can I reduce cart abandonment?",
            "Which carts should I contact first, and why?"]


def ask_both(question):
    """Send the same question to both agents. Returns their answers and, for cart reviews, the comparison."""
    out = {"question": question, "answers": {}, "errors": {}}
    with st.spinner("Agent with policies is answering..."):
        try:
            out["answers"][POLICY] = agent.run_agent([{"role": "system", "content": agent.SYSTEM_PROMPT},
                                                      {"role": "user", "content": question}]) or ""
        except Exception as e:
            out["errors"][POLICY] = str(e)
        evs = list(agent.LAST_DECISIONS)
    with st.spinner("Agent without policies is answering..."):
        try:
            out["answers"][NOPOLICY] = agent2.run_agent([{"role": "system", "content": agent2.SYSTEM_PROMPT},
                                                         {"role": "user", "content": question}]) or ""
        except Exception as e:
            out["errors"][NOPOLICY] = str(e)
        rows = list(agent2.LAST_ROWS)
    out["policy_carts"] = sorted({e["cart"]["cart_id"] for e in evs})
    out["nopolicy_carts"] = sorted({r["cart_id"] for r in rows})
    out["comparison"] = combine(from_policy_decisions(evs), from_agent2_rows(rows)) if evs and rows else pd.DataFrame()
    return out


with tab_ask:
    heading("Ask both agents the same question", "Type any question about your carts or about reducing abandonment, "
            "or click an example. Each agent answers on its own; uses a little OpenAI credit.")
    picked = None
    cols = st.columns(len(EXAMPLES))
    for col, q in zip(cols, EXAMPLES):
        if col.button(q, key=f"ex_{q}"):
            picked = q
    with st.form("ask", clear_on_submit=True):
        typed = st.text_input("Your question", placeholder="e.g. Review my 4 carts that reached checkout")
        sent = st.form_submit_button("Ask both agents")
    question = picked or (typed.strip() if sent and typed.strip() else None)
    if question:
        if not agent.OPENAI_API_KEY:
            st.warning("OPENAI_API_KEY is missing from .env, so the agents cannot answer.")
        else:
            st.session_state.setdefault("asked", []).insert(0, ask_both(question))
    for n, turn in enumerate(st.session_state.get("asked", [])):
        st.markdown(f"#### 🙋 {turn['question']}")
        left, right = st.columns(2)
        for col, name in ((left, POLICY), (right, NOPOLICY)):
            with col:
                st.markdown(f'<div class="section">{name}</div>', unsafe_allow_html=True)
                if name in turn["errors"]:
                    st.error(turn["errors"][name])
                else:
                    with box():
                        st.markdown(turn["answers"].get(name) or "_No answer._")
        if not turn["comparison"].empty:
            heading("Carts both agents reviewed")
            show_comparison(turn["comparison"], f"ask{n}")
        elif turn["policy_carts"] or turn["nopolicy_carts"]:
            st.caption(f"Carts reviewed · with policies: {', '.join(turn['policy_carts']) or 'none'} · "
                       f"no policies: {', '.join(turn['nopolicy_carts']) or 'none'}. They chose different carts, so "
                       "there is no side-by-side table; use the Run both agents tab to give both the same carts.")
        st.divider()

with tab_run:
    groups = {
        "Highest purchase intent": lambda: sorted(agent.CHECKOUTS, key=lambda c: (-agent.intent(c)[0], -c["cart_value"])),
        "Highest value": lambda: sorted(agent.CHECKOUTS, key=lambda c: -c["cart_value"]),
        "Returning customers": lambda: sorted((c for c in agent.CHECKOUTS if c["previous_orders"]), key=lambda c: -c["cart_value"]),
        "Reached checkout, first-time": lambda: sorted((c for c in agent.CHECKOUTS if c["reached_checkout"] and not c["previous_orders"]),
                                                       key=lambda c: -c["cart_value"]),
        "Small carts (under $25)": lambda: sorted((c for c in agent.CHECKOUTS if 0 < c["cart_value"] < 25), key=lambda c: -agent.intent(c)[0]),
        "A mix of every scenario": lambda: mix_of_scenarios(),
    }

    def mix_of_scenarios():
        seen, out = set(), []
        for c in sorted(agent.CHECKOUTS, key=lambda c: -agent.intent(c)[0]):
            key = (bool(c["previous_orders"]), bool(c["reached_checkout"]), c["cart_value"] >= agent.HIGH_VALUE)
            if key not in seen:
                seen.add(key)
                out.append(c)
        return out

    c1, c2 = st.columns([1.5, 1])
    pick = c1.selectbox("Which carts", list(groups))
    n = c2.slider("How many carts", 1, 8, 4)
    chosen = [c["cart_id"] for c in groups[pick]()[:n]]
    st.markdown("".join(f'<span class="chip">{cid} · {money(agent.BY_ID[cid]["cart_value"])} · intent '
                        f'{agent.intent(agent.BY_ID[cid])[0]}</span>' for cid in chosen), unsafe_allow_html=True)
    if not agent.OPENAI_API_KEY:
        st.warning("OPENAI_API_KEY is missing from .env, so the agents cannot run. The saved results tab still works.")
    elif st.button("▶️ Run both agents on these carts (uses a little OpenAI credit)"):
        st.session_state["latest"], st.session_state["run_info"] = run_both(chosen)
    info = st.session_state.get("run_info")
    if info:
        for msg in info["warnings"]:
            st.warning(msg)
        with st.expander("🔎 What each agent did in the last run", expanded=bool(info["warnings"])):
            for name, part in info["agents"].items():
                st.markdown(f"**{name}** · decided {len(part['decided'])} of {len(info['carts'])} carts"
                            f" · tools used: {', '.join(part['tools']) or 'none'}")
                if part["answer"]:
                    st.caption("Its last answer: " + part["answer"][:600])
    if "latest" in st.session_state:
        show_comparison(st.session_state["latest"], "latest")
    else:
        st.info("Pick some carts and click the button. Both agents review the same carts, and the results are "
                "also saved to their files, so they appear under **All saved results**.")

with tab_saved:
    heading("Every cart reviewed by both agents", "The latest decision per cart from data/recommendations_export.csv "
            "(with policies) and data/agent2_recommendations.csv (no policies).")
    p_path, q_path = os.path.join(DATA, "recommendations_export.csv"), os.path.join(DATA, "agent2_recommendations.csv")
    p = pd.read_csv(p_path) if os.path.exists(p_path) else pd.DataFrame()
    q = pd.read_csv(q_path) if os.path.exists(q_path) else pd.DataFrame()
    if not p.empty and "action_category" not in p:
        st.warning("recommendations_export.csv is in the older format. Run `python export_recommendations.py` or "
                   "review some carts with the agent first.")
        p = pd.DataFrame()
    k = st.columns(3)
    kpi(k[0], "Carts reviewed with policies", f"{p['cart_id'].nunique() if not p.empty else 0}", "agent.py", "#8B7BFF")
    kpi(k[1], "Carts reviewed without policies", f"{q['cart_id'].nunique() if not q.empty else 0}", "agent2.py", "#FF7A59")
    both = set(p.get("cart_id", [])) & set(q.get("cart_id", []))
    kpi(k[2], "Reviewed by both", f"{len(both)}", "compared below", "#2DD4BF")
    st.write("")
    if both:
        pl = p.drop_duplicates("cart_id", keep="last")
        pl = pd.DataFrame({"cart_id": pl["cart_id"], "p_strategy": pl["recommended_strategy"],
                           "p_plan": pl["plan_after_policy_checks"], "p_category": pl["action_category"],
                           "p_cost": pd.to_numeric(pl["estimated_incentive_cost"], errors="coerce").fillna(0),
                           "p_changed": pl["changed_by_policy"].astype(str).eq("True"),
                           "p_changes": (pl["policy_changes"].fillna("") + " " + pl["proposals_for_management"].fillna("")).str.strip(),
                           "p_priority": pl["recovery_priority"], "p_reason": pl["justification"]})
        ql = q.drop_duplicates("cart_id", keep="last")
        ql = from_agent2_rows([{"cart_id": r["cart_id"], "action": r.get("action"), "offer_type": r.get("offer_type"),
                                "discount_percent": r.get("discount_percent"), "send_on_day": r.get("send_on_day"),
                                "cost": r.get("offer_cost"), "check": r.get("policy_check", ""), "reason": r.get("reason")}
                               for _, r in ql.iterrows()])
        show_comparison(combine(pl, ql), "saved")
    else:
        st.info("No cart has been reviewed by both agents yet. Use **Run both agents**, or review the same carts in "
                "`python agent.py` and `python agent2.py`.")
