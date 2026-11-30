"""Scenario testing app: see how the agent applies the seven core business policies to every kind of
customer and cart, try your own strategy on any cart, and run the automatic tests.

Run:  streamlit run scenario_app.py     (or double-click run_scenario_app.bat)
Uses only the agent's own prepared data. No OpenAI key or AI call is needed.
"""
import os
import subprocess
import sys

import altair as alt
import pandas as pd
import streamlit as st

st.set_page_config(page_title="Scenario testing · Cart Recovery Agent", page_icon="🧪", layout="wide")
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

# ---------- Helpers (work on older and newer Streamlit) ----------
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


def money(x):
    return f"${x:,.2f}"


@st.cache_resource(show_spinner="Loading the agent and its carts...")
def load():
    import agent
    import scenario_report
    return agent, scenario_report


agent, sr = load()
DATA = agent.DATA_DIR if hasattr(agent, "DATA_DIR") else "data"


@st.cache_data(show_spinner="Testing every cart in every scenario...")
def report(policy_stamp):
    return pd.DataFrame(sr.build_report())


stamp = os.path.getmtime(agent.POLICIES) if os.path.exists(agent.POLICIES) else 0
df = report(stamp)

# ---------- Hero ----------
st.markdown(f"""<div class="hero"><div class="tag">Scenario testing</div>
<h1>Does the agent follow the seven policies?</h1>
<p>Every one of the {len(agent.CHECKOUTS):,} carts in the agent's data, grouped into customer and cart scenarios and
tested with typical strategies. All checks run in Python on the agent's own data; no AI call and no cost.</p></div>""",
            unsafe_allow_html=True)

tab_scen, tab_try, tab_tests, tab_live = st.tabs(["📊 Scenarios", "🧪 Try a strategy", "✅ Policy tests", "🤖 Live AI results"])

# ---------- Tab 1: scenarios ----------
with tab_scen:
    with st.container():
        f1, f2, f3 = st.columns([1.4, 1, 1])
        strategy = f1.selectbox("Strategy to test", list(sr.STRATEGIES), index=2)
        customers = f2.multiselect("Customer", sorted(df["customer"].unique()), default=sorted(df["customer"].unique()))
        stages = f3.multiselect("Checkout stage", sorted(df["checkout_stage"].unique()),
                                default=sorted(df["checkout_stage"].unique()))
    view = df[(df["strategy_tested"] == strategy) & df["customer"].isin(customers) & df["checkout_stage"].isin(stages)].copy()
    view["scenario"] = view["customer"] + " · " + view["checkout_stage"] + " · " + view["cart_value_band"]

    k = st.columns(5)
    kpi(k[0], "Carts", f"{int(view['carts'].sum()):,}", f"{len(view)} scenarios", "#8B7BFF")
    kpi(k[1], "Got the incentive", f"{int(view['carts_given_an_incentive'].sum()):,}", "allowed by the policies", "#2DD4BF")
    kpi(k[2], "Sent to management", f"{int(view['carts_with_proposals_for_management'].sum()):,}",
        "beyond the limits: not carried out", "#FF7A59")
    kpi(k[3], "Incentive cost", money(view["incentive_cost_if_all_recovered"].sum()), "only if every cart is recovered",
        "#FBBF24")
    kpi(k[4], "Profit if recovered", money(view["profit_if_all_messaged_carts_recovered"].sum()),
        "carts that get a message", "#8B7BFF")
    st.write("")
    st.info(f"**What the policies did:** {view['what_the_policies_did'].iloc[0] if len(view) else '-'}")

    left, right = st.columns([1.35, 1])
    with left:
        heading("Outcome per scenario", "How many carts in each scenario kept the plan's incentive, and how many "
                "had part of the plan sent to management instead.")
        long = view.melt(id_vars=["scenario", "carts"], var_name="outcome", value_name="n",
                         value_vars=["carts_given_an_incentive", "carts_with_proposals_for_management"])
        long["outcome"] = long["outcome"].map({"carts_given_an_incentive": "Incentive allowed",
                                               "carts_with_proposals_for_management": "Sent to management"})
        bars = alt.Chart(long).mark_bar(cornerRadiusTopRight=4, cornerRadiusBottomRight=4).encode(
            y=alt.Y("scenario:N", title=None, sort=alt.EncodingSortField("carts", order="descending")),
            x=alt.X("n:Q", title="Carts", stack=True),
            color=alt.Color("outcome:N", title=None, scale=alt.Scale(domain=["Incentive allowed", "Sent to management"],
                                                                      range=["#2DD4BF", "#FF7A59"]),
                            legend=alt.Legend(orient="bottom")),
            tooltip=["scenario:N", "outcome:N", alt.Tooltip("n:Q", title="Carts", format=","),
                     alt.Tooltip("carts:Q", title="Carts in scenario", format=",")])
        show(clean(bars, max(260, 26 * len(view))))
    with right:
        heading("Intent vs. coming back on their own", "Average intent score per scenario; bubble size is the "
                "number of carts. Returning customers buy again on their own far more often.")
        pts = alt.Chart(view).mark_circle(opacity=.85, stroke="#0A0D14", strokeWidth=1.5).encode(
            x=alt.X("avg_intent_score:Q", title="Average intent score", scale=alt.Scale(domain=[0, 100])),
            y=alt.Y("cart_value_band:N", title=None,
                    sort=["$0", "under $25", "$25-87", f"$87.50-{agent.HIGH_VALUE:.0f}", "high value"]),
            size=alt.Size("carts:Q", scale=alt.Scale(range=[60, 1800]), legend=None),
            color=alt.Color("customer:N", title=None, scale=alt.Scale(domain=["first-time", "returning"],
                                                                       range=["#8B7BFF", "#FBBF24"]),
                            legend=alt.Legend(orient="bottom")),
            tooltip=["scenario:N", alt.Tooltip("carts:Q", format=","), "avg_intent_score:Q",
                     alt.Tooltip("natural_return_7d:N", title="Bought on their own in 7 days")])
        show(clean(pts, 330))

    heading("All strategies at a glance", "Carts that got the incentive, or had part of the plan sent to management, "
            "for each strategy (with the filters above).")
    allv = df[df["customer"].isin(customers) & df["checkout_stage"].isin(stages)]
    agg = (allv.groupby("strategy_tested", sort=False)[["carts", "carts_given_an_incentive",
                                                        "carts_with_proposals_for_management", "messages_kept",
                                                        "incentive_cost_if_all_recovered"]].sum().reset_index())
    table(agg.rename(columns={"strategy_tested": "Strategy", "carts": "Carts", "carts_given_an_incentive": "Incentive allowed",
                              "carts_with_proposals_for_management": "Sent to management",
                              "messages_kept": "Messages kept", "incentive_cost_if_all_recovered": "Incentive cost"}),
          column_config={"Incentive cost": st.column_config.NumberColumn(format="$%.2f")})
    with st.expander("📄 Full scenario table"):
        table(view.drop(columns=["scenario"]))
    st.download_button("⬇️ Download all results (CSV)", df.to_csv(index=False).encode("utf-8-sig"),
                       "scenario_report.csv", "text/csv")

# ---------- Tab 2: try your own strategy ----------
with tab_try:
    heading("Test a strategy on one cart", "Pick a scenario and a cart, plan up to three messages, and see what the "
            "policies keep, drop or send to management. Python only.")
    groups = sr.scenario_groups()
    keys = sorted(groups, key=lambda g: -len(groups[g]))
    c1, c2 = st.columns([1.3, 1])
    g = c1.selectbox("Customer and cart scenario", keys,
                     format_func=lambda g: f"{g[0]} · {g[1]} · {g[2]}  ({len(groups[g]):,} carts)")
    carts = sorted(groups[g], key=lambda c: -agent.intent(c)[0])
    cid = c2.selectbox("Cart", [c["cart_id"] for c in carts[:200]],
                       format_func=lambda i: f"{i} · ${agent.BY_ID[i]['cart_value']:,.2f} · intent {agent.intent(agent.BY_ID[i])[0]}")
    v = agent.safe_view(agent.BY_ID[cid])
    st.markdown("".join(f'<span class="chip">{t}</span>' for t in [
        f"Value {money(v['cart_value'])}", "High value" if v["high_value"] else "Regular value",
        "Returning customer" if v["returning_customer"] else "First-time buyer",
        "Reached checkout" if v["reached_checkout"] else "Left before checkout",
        f"Intent {v['intent_score']} ({v['intent_band']})", f"Incentive cap {money(v['incentive_cap'] or 0)}",
        f"Bought on their own in 7 days: {v['natural_return_within_7_days']['customer_type']}",
        f"Judged on Day {v['evaluation_day']}"]), unsafe_allow_html=True)

    st.write("")
    n = st.radio("Messages in the plan", [0, 1, 2, 3], index=2, horizontal=True,
                 help="0 = no contact. The policies allow at most 2.")
    msgs = []
    defaults = [(1, "none"), (4, "5% discount"), (6, "none")]
    cols = st.columns(3)
    for i in range(n):
        with cols[i]:
            st.markdown(f"**Message {i + 1}**")
            day = st.number_input("Day", 0.0, 10.0, float(defaults[i][0]), 0.5, key=f"d{i}")
            inc = st.selectbox("Incentive", ["none", "free shipping", "5% discount", "other"],
                               index=["none", "free shipping", "5% discount", "other"].index(defaults[i][1]), key=f"i{i}")
            detail = st.text_input("Describe the other incentive", "10% coupon", key=f"o{i}") if inc == "other" else ""
            msgs.append({"day": day, "purpose": f"message {i + 1}", "incentive": inc, "incentive_detail": detail})
    r1, r2 = st.columns([1, 2])
    kind = r1.selectbox("Ask for human review?", ["no"] + agent.HUMAN_REVIEW_REASONS)
    why = r2.text_input("Reason for human review", "") if kind != "no" else ""

    ev = agent.evaluate_decision({"cart_id": cid, "priority": "Medium", "strategy": "Tested in the app",
                                  "messages": msgs, "confidence": "Medium",
                                  **({"human_review_reason_type": kind, "human_review_reason": why} if kind != "no" else {})})
    rec, fin = ev["record"], ev["fin"]
    k = st.columns(4)
    kpi(k[0], "Plan after the checks", rec["action_category"], rec["plan_after_policy_checks"], "#8B7BFF")
    kpi(k[1], "Incentive cost", money(fin["incentive_cost_if_recovered"]),
        f"cap {money(fin['incentive_cap'] or 0)}, only if recovered", "#2DD4BF")
    kpi(k[2], "Profit if recovered", money(fin["profit_if_recovered"] or 0), "40% margin minus costs", "#FBBF24")
    kpi(k[3], "Changed by policy", "Yes" if rec["changed_by_policy"] else "No",
        f"{len(ev['dropped'])} dropped · {len(ev['proposals'])} to management", "#FF7A59")
    st.write("")
    for d in ev["dropped"]:
        st.warning("Dropped: " + d)
    for p in ev["proposals"]:
        st.error("Sent to management: " + p)
    if ev["review_issue"]:
        st.warning("Human review refused: " + ev["review_issue"])
    if not (ev["dropped"] or ev["proposals"] or ev["review_issue"]):
        st.success("The plan is allowed as written.")
    heading("Policy compliance")
    table(pd.DataFrame([{"Policy": x.split(":")[0], "Result": x.split(":", 1)[1].strip()}
                        for x in rec["policy_compliance"].split(" | ")]))
    with st.expander("📄 Full decision record (what goes in the export)"):
        st.json({k_: v_ for k_, v_ in rec.items()}, expanded=False)

# ---------- Tab 3: the automatic tests ----------
def run(script):
    try:
        out = subprocess.run([sys.executable, script], capture_output=True, text=True, timeout=900,
                             cwd=os.path.dirname(os.path.abspath(agent.__file__)))
        return out.returncode == 0, (out.stdout + out.stderr).strip()
    except subprocess.TimeoutExpired:
        return False, "Stopped after 15 minutes."


with tab_tests:
    heading("Run the automatic policy tests", "Both use the agent's own data, no AI call and no cost.")
    b1, b2 = st.columns(2)
    if b1.button("▶️ Run policy checks (test_agent.py)"):
        with st.spinner("Checking every policy..."):
            ok, text = run("test_agent.py")
        (st.success if ok else st.error)("Passed" if ok else "Failed")
        st.code(text[-3000:])
    if b2.button("▶️ Run scenario checks (test_scenarios.py)"):
        with st.spinner("Running 37,488 scenario checks (about a minute)..."):
            ok, text = run("test_scenarios.py")
        (st.success if ok else st.error)("Passed" if ok else "Failed")
        st.code(text[-3000:])

    path = os.path.join(DATA, "scenario_results.csv")
    if os.path.exists(path):
        res = pd.read_csv(path)
        heading("Latest scenario check results", f"From data/scenario_results.csv · {len(res):,} checks")
        k = st.columns(4)
        passed = int(res["passed"].astype(str).eq("True").sum())
        kpi(k[0], "Passed", f"{passed:,}", f"of {len(res):,} checks", "#2DD4BF")
        kpi(k[1], "Failed", f"{len(res) - passed:,}", "should be 0", "#FF7A59")
        kpi(k[2], "Changed by policy", f"{int((res['policy_changes'].fillna('') != '').sum()):,}",
            "messages dropped or review refused", "#FBBF24")
        kpi(k[3], "Proposals", f"{int((res['proposals'].fillna('') != '').sum()):,}", "sent to management", "#8B7BFF")
        st.write("")
        by = res.groupby(["planned_strategy", "action_category"]).size().reset_index(name="checks")
        chart = alt.Chart(by).mark_bar().encode(
            y=alt.Y("planned_strategy:N", title=None), x=alt.X("checks:Q", title="Checks", stack="normalize",
                                                               axis=alt.Axis(format="%")),
            color=alt.Color("action_category:N", title="Plan after the checks", legend=alt.Legend(orient="bottom"),
                            scale=alt.Scale(domain=agent.ACTION_CATEGORIES,
                                            range=["#465066", "#8B7BFF", "#FF7A59", "#2DD4BF", "#FBBF24"])),
            tooltip=["planned_strategy:N", "action_category:N", alt.Tooltip("checks:Q", format=",")])
        heading("What each planned strategy became", "Across every scenario, day and consent setting.")
        show(clean(chart, 360))
        fails = res[~res["passed"].astype(str).eq("True")]
        if len(fails):
            heading("Failed checks")
            table(fails.head(200))
    else:
        st.info("No results yet. Click **Run scenario checks** above.")

# ---------- Tab 4: live AI ----------
with tab_live:
    heading("Live AI results", "From `python test_scenarios.py --live`, which lets the real AI write strategies "
            "for scenario carts (uses a little OpenAI credit).")
    path = os.path.join(DATA, "scenario_results_live.csv")
    if os.path.exists(path):
        live = pd.read_csv(path)
        done = live[live.get("action_category").notna()] if "action_category" in live else live
        k = st.columns(4)
        kpi(k[0], "AI decisions", f"{len(done):,}", f"{len(live) - len(done)} not reviewed", "#8B7BFF")
        kpi(k[1], "Changed by policy", f"{int(done['changed_by_policy'].astype(str).eq('True').sum())}",
            "the code corrected the AI", "#FF7A59")
        kpi(k[2], "Proposals", f"{int((done['proposals'].fillna('') != '').sum())}", "sent to management", "#FBBF24")
        kpi(k[3], "Broke a limit after checks", f"{int((~done['passed'].astype(str).eq('True')).sum())}",
            "should be 0", "#2DD4BF")
        st.write("")
        if "action_category" in done:
            counts = done["action_category"].value_counts().rename_axis("plan").reset_index(name="carts")
            show(clean(alt.Chart(counts).mark_arc(innerRadius=60, outerRadius=105, padAngle=.03, cornerRadius=4).encode(
                theta="carts:Q", color=alt.Color("plan:N", title=None, legend=alt.Legend(orient="bottom")),
                tooltip=["plan:N", "carts:Q"]), 280))
        table(live)
    else:
        st.info("No live results yet. In the VS Code terminal run `python test_scenarios.py --live`, then refresh.")
