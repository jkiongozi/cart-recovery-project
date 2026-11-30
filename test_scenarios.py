"""Scenario tests: does the agent enforce the seven core business policies on every kind of cart and plan?

Run:  python test_scenarios.py          (offline, no OpenAI key needed)
      python test_scenarios.py --live   (also lets the real AI write strategies for scenario carts; needs OPENAI_API_KEY)

How it works
- A separate reference version of the mandatory limits, written straight from prompts/policies.md, says which
  planned messages and incentives must survive for a cart. It does not reuse the agent's own checks.
- Offline: every made-up scenario (customer type x cart value x checkout stage x consent x replay day) is
  checked with many planned strategies, good and bad (no contact, incentive in the first message, three
  messages, messages outside the window, a 10% coupon, the 5% discount for a first-time buyer, spending over
  the cap) and with valid and invalid human-review requests. A sample of real carts is checked the same way.
- Live: the real AI writes its own strategies; after the code's checks every kept plan must pass the reference.
- Results go to data/scenario_results.csv (and data/scenario_results_live.csv). The real decision log and
  export are never touched.
"""
import csv
import itertools
import os
import random
import sys
import tempfile

import agent as a

REAL_DATA_DIR = a.DATA_DIR
a.DATA_DIR = tempfile.mkdtemp()

# ---------- Reference limits (from policies.md, independent of agent.py) ----------
MARGIN, CAP_SHARE, SHIPPING, DISCOUNT = 0.40, 0.20, 7.00, 0.05
START_DAY, CLOSE_DAY, MAX_MESSAGES = 1, 7, 2
REVIEW_TYPES = {"missing information", "policy conflict", "significant uncertainty", "exceeds authority"}


def ref_plan(cart, plan, today, subscribed):
    """Expected kept messages [(day, incentive)] and whether anything became a proposal."""
    cap = cart["cart_value"] * MARGIN * CAP_SHARE
    kept, proposals, spent = [], False, 0.0
    for day, inc in sorted(plan, key=lambda m: m[0]):
        if not subscribed or day < START_DAY or day >= CLOSE_DAY or day < today:
            continue
        if any(k[0] == day for k in kept) or len(kept) >= MAX_MESSAGES:
            continue
        final = "none"
        if inc != "none":
            cost = {"free shipping": SHIPPING, "5% discount": cart["cart_value"] * DISCOUNT}.get(inc)
            if (not kept or cost is None or (inc == "5% discount" and cart["previous_orders"] == 0)
                    or spent + cost > cap + 1e-9):
                proposals = True
            else:
                final, spent = inc, spent + cost
        kept.append((day, final))
    return kept, proposals


def ref_review(cart, kind, reason, proposals):
    if not kind:
        return False
    if kind not in REVIEW_TYPES or not reason.strip():
        return False
    if reason.strip(" .").lower() in ("high value", "very large cart", "expensive cart", "high-value cart"):
        return False
    if kind == "missing information" and cart["cart_value"] > 0:
        return False
    if kind == "exceeds authority" and not proposals:
        return False
    return True


# ---------- Scenarios ----------
def make_cart(cid, value, returning, checkout):
    return {"cart_id": cid, "created_at": "2017-07-30", "days_since_abandoned": 2, "cart_value": float(value),
            "item_count": 2, "reached_checkout": int(checkout), "removed_from_cart": 0,
            "device_category": "desktop", "traffic_source": "google", "traffic_medium": "organic",
            "pageviews": 8, "time_on_site": 200, "visit_number": 3 if returning else 1,
            "previous_orders": 2 if returning else 0, "lifetime_spend": 80.0 if returning else 0.0,
            "marketing_state": "SUBSCRIBED"}


VALUES = [0, 20, 60, 87.5, 100, 120, 140, 200, 500]   # $87.50: free shipping just fits the cap
DAYS = [0, 1, 3, 5, 6, 7, 10]
PLANS = {
    "no contact": [],
    "one message Day 1": [(1, "none")],
    "free shipping in the first message": [(1, "free shipping")],
    "Day 2 message, Day 4 free shipping": [(2, "none"), (4, "free shipping")],
    "Day 2 message, Day 4 5% discount": [(2, "none"), (4, "5% discount")],
    "three messages": [(1, "none"), (3, "none"), (5, "none")],
    "message before 24 hours": [(0.5, "none"), (2, "none")],
    "message after the window": [(6, "none"), (8, "none")],
    "10% coupon in a second message": [(2, "none"), (4, "10% coupon")],
    "free shipping then 5% discount": [(3, "free shipping"), (5, "5% discount")],
    "two messages the same day": [(2, "none"), (2, "free shipping")],
    "both incentives": [(1, "none"), (4, "free shipping"), (6, "5% discount")],
}
REVIEWS = [(None, ""), ("significant uncertainty", "High value."), ("missing information", "Cart value is $0."),
           ("exceeds authority", "The coupon needs approval."), ("policy conflict", ""),
           ("significant uncertainty", "Two conflicting signals: checkout reached but items removed.")]


def to_messages(plan):
    out = []
    for day, inc in plan:
        known = inc in ("none", "free shipping", "5% discount")
        out.append({"day": day, "purpose": "test", "incentive": inc if known else "other",
                    "incentive_detail": "" if known else inc})
    return out


scenarios = []
for n, (value, returning, checkout) in enumerate(itertools.product(VALUES, [False, True], [False, True])):
    c = make_cart(f"SC-{n:03d}", value, returning, checkout)
    a.BY_ID[c["cart_id"]] = c
    scenarios.append(c)

ORIGINAL_POLICIES = a.get_store_policies


def set_day_and_consent(day, subscribed):
    text = ORIGINAL_POLICIES()["policies"].replace(
        "Evaluate each cart this many days after it was left: 1",
        f"Evaluate each cart this many days after it was left: {day}")
    a.get_store_policies = lambda: {"policies": text}
    for c in a.BY_ID.values():
        c["marketing_state"] = "SUBSCRIBED" if subscribed else "UNKNOWN"


def describe(c):
    return (f"${c['cart_value']:g} {'returning' if c['previous_orders'] else 'first-time'}, "
            f"{'checkout' if c['reached_checkout'] else 'cart only'}")


results, failures = [], []


def check(cart, day, subscribed, plan_name, plan, kind, reason, source):
    j = {"cart_id": cart["cart_id"], "priority": "Medium", "priority_reason": "Scenario test.", "risk": "Medium",
         "risk_reason": "Scenario.", "opportunity": "o", "objective": "o", "strategy": "Scenario plan.",
         "justification": "Scenario test.", "messages": to_messages(plan),
         "alternatives": [{"strategy": "No contact", "why_rejected": "test"}], "uncertainties": "test",
         "follow_up": "test", "confidence": "Medium"}
    if kind:
        j.update(human_review_reason_type=kind, human_review_reason=reason)
    ev = a.evaluate_decision(j)
    got = [(m["day"], m["incentive"].lower()) for m in ev["kept"]]
    exp_kept, exp_prop = ref_plan(cart, plan, day, subscribed)
    exp_review = ref_review(cart, kind, reason, exp_prop)
    row = a.export_row(ev)
    cap = cart["cart_value"] * MARGIN * CAP_SHARE
    ok = (got == exp_kept and bool(ev["proposals"]) == exp_prop and ev["review"] == exp_review
          and row["estimated_incentive_cost"] <= cap + 1e-9
          and (not ev["kept"] or ev["kept"][0]["incentive"] == "none")
          and all(r for r in (row["evidence"], row["policy_compliance"], row["approval_requirements"],
                              row["follow_up_and_monitoring"])))
    out = {"source": source, "cart_id": cart["cart_id"], "scenario": describe(cart), "day": day,
           "subscribed": subscribed, "planned_strategy": plan_name, "human_review_request": kind or "",
           "expected_plan": "; ".join(f"Day {d:g}{' + ' + i if i != 'none' else ''}" for d, i in exp_kept) or "No contact",
           "agent_plan": row["plan_after_policy_checks"], "action_category": row["action_category"],
           "proposals": row["proposals_for_management"], "policy_changes": row["policy_changes"],
           "incentive_cost": row["estimated_incentive_cost"], "incentive_cap": row["incentive_cap"], "passed": ok}
    results.append(out)
    if not ok:
        failures.append(out)


# 1. Every made-up combination
for day, subscribed in itertools.product(DAYS, [True, False]):
    set_day_and_consent(day, subscribed)
    for cart in scenarios:
        for (name, plan), (kind, reason) in itertools.product(PLANS.items(), REVIEWS):
            check(cart, day, subscribed, name, plan, kind, reason, "scenario")

# 2. Real carts: a fixed sample with three typical plans, at Day 1 and Day 5
random.seed(7)
real = random.sample(a.CHECKOUTS, 150) + [c for c in a.CHECKOUTS if c["previous_orders"] > 0][:50]
for day in (1, 5):
    set_day_and_consent(day, True)
    for cart in real:
        for name in ("one message Day 1", "Day 2 message, Day 4 free shipping", "Day 2 message, Day 4 5% discount"):
            check(cart, day, True, name, PLANS[name], None, "", "real cart")
a.get_store_policies = ORIGINAL_POLICIES
for c in a.BY_ID.values():
    c["marketing_state"] = "SUBSCRIBED"

# 3. Full review path: submit_review records every cart, and a second call adds to the same review
batch = scenarios[:12]
a.LAST_EXPORT_ROWS, a.LAST_DECISIONS, a.LAST_REVIEW = [], [], None
out = a.submit_review([{"cart_id": c["cart_id"], "priority": "Low", "priority_reason": "test", "risk": "Low",
                        "risk_reason": "t", "opportunity": "o", "objective": "o", "strategy": "s",
                        "justification": "j", "messages": [{"day": 2, "purpose": "p", "incentive": "none"}],
                        "alternatives": [], "uncertainties": "u", "follow_up": "f", "confidence": "Low"}
                       for c in batch])
assert "report" in out and len(a.LAST_EXPORT_ROWS) == 12
a.submit_review([{"cart_id": scenarios[12]["cart_id"], "strategy": "s", "messages": []}])
assert len(a.LAST_DECISIONS) == 13 and a.LAST_REVIEW.count("decision records for your") == 2

# 4. Budget demonstration: never overspends, every incentive authorized
plan = a.plan_incentive_budget(50)
assert plan["spent_if_all_recovered"] <= 50
for p in plan["plan"]:
    assert a.incentive_problem(a.BY_ID[p["cart_id"]], p["incentive"]) is None

# ---------- Report ----------
path = os.path.join(REAL_DATA_DIR, "scenario_results.csv")
with open(path, "w", newline="", encoding="utf-8-sig") as f:
    w = csv.DictWriter(f, fieldnames=list(results[0]))
    w.writeheader()
    w.writerows(results)
cats = {}
for r in results:
    cats[r["action_category"]] = cats.get(r["action_category"], 0) + 1
print(f"Scenario checks: {len(results):,} ({len(results) - len(failures):,} passed, {len(failures)} failed)")
print(f"Plans changed by policy: {sum(1 for r in results if r['policy_changes'] or r['proposals']):,} · "
      f"with proposals for management: {sum(1 for r in results if r['proposals']):,}")
print("Plans after checks: " + ", ".join(f"{k} {v:,}" for k, v in sorted(cats.items())))
print(f"Budget demonstration: {plan['carts_chosen']} carts, ${plan['spent_if_all_recovered']:.2f} of $50")
print(f"Saved to {path}")
for r in failures[:10]:
    print("  FAILED:", r)

# ---------- Live: the real AI writes the strategies ----------
def live_test():
    """The real AI reviews made-up and real carts in small batches, on Day 1 and Day 4 of the window.
    Records what it planned, what the code changed, and whether every kept plan passes the reference."""
    if not a.OPENAI_API_KEY:
        raise SystemExit("OPENAI_API_KEY is missing from .env, so the live test cannot run.")
    made_up = [c for c in scenarios if c["cart_value"] in (20, 100, 500)]
    zero = make_cart("SC-ZERO", 0, True, True)
    a.BY_ID[zero["cart_id"]] = zero
    pool = sorted(a.CHECKOUTS, key=lambda c: -a.intent(c)[0])
    real = [pool[0],                                                                     # highest intent
            max((c for c in a.CHECKOUTS if c["previous_orders"] == 0), key=lambda c: c["cart_value"]),  # big, first-time
            max((c for c in a.CHECKOUTS if c["previous_orders"] > 0), key=lambda c: c["cart_value"]),   # big, returning
            next(c for c in a.CHECKOUTS if c["device_category"] == "mobile" and c["reached_checkout"]),
            next(c for c in a.CHECKOUTS if c["removed_from_cart"] and c["previous_orders"] == 0),
            min((c for c in a.CHECKOUTS if c["cart_value"] > 0), key=lambda c: c["cart_value"])]   # tiny cart
    rounds = [(1, made_up + [zero] + real), (4, made_up)]
    live, bad = [], []
    for day, group in rounds:
        set_day_and_consent(day, True)
        for i in range(0, len(group), 6):
            batch = group[i:i + 6]
            ids = ", ".join(c["cart_id"] for c in batch)
            print(f"\nLive AI, Day {day}: reviewing {ids}")
            msgs = [{"role": "system", "content": a.SYSTEM_PROMPT},
                    {"role": "user", "content": f"Review these carts and give a recovery strategy for each: {ids}"}]
            try:
                a.run_agent(msgs)
            except Exception as e:
                print("  error:", e)
                continue
            missing = [c["cart_id"] for c in batch if c["cart_id"] not in {e["cart"]["cart_id"] for e in a.LAST_DECISIONS}]
            for ev in a.LAST_DECISIONS:
                c, r = ev["cart"], ev["record"]
                plan = [(m["day"], m["incentive"].lower()) for m in ev["kept"]]
                kept, _ = ref_plan(c, plan, a.evaluation_day(c), True)
                ok = kept == plan and (not ev["kept"] or ev["kept"][0]["incentive"] == "none")
                complete = all(r[k] and not r[k].startswith("Not stated") for k in
                               ("business_opportunity", "business_objective", "recommended_strategy", "justification"))
                live.append({"day": day, "cart_id": c["cart_id"], "scenario": describe(c),
                             "intent": a.intent(c)[0], "priority": r["recovery_priority"], "risk": r["ai_risk"],
                             "ai_strategy": r["recommended_strategy"], "plan_after_checks": r["plan_after_policy_checks"],
                             "action_category": r["action_category"], "changed_by_policy": r["changed_by_policy"],
                             "policy_changes": r["policy_changes"], "proposals": r["proposals_for_management"],
                             "human_review": r["human_review"], "incentive_cost": ev["fin"]["incentive_cost_if_recovered"],
                             "alternatives": r["alternatives_considered"], "confidence": r["confidence"],
                             "record_complete": complete, "passed": ok})
                if not ok:
                    bad.append(live[-1])
            for cid in missing:
                live.append({"day": day, "cart_id": cid, "scenario": describe(a.BY_ID[cid]),
                             "ai_strategy": "NOT REVIEWED BY THE AI", "passed": False})
                bad.append(live[-1])
    a.get_store_policies = ORIGINAL_POLICIES
    lpath = os.path.join(REAL_DATA_DIR, "scenario_results_live.csv")
    if live:
        cols = list(max(live, key=len))
        with open(lpath, "w", newline="", encoding="utf-8-sig") as f:
            w = csv.DictWriter(f, fieldnames=cols)
            w.writeheader()
            w.writerows(live)
    cats = {}
    for x in live:
        cats[x.get("action_category", "not reviewed")] = cats.get(x.get("action_category", "not reviewed"), 0) + 1
    print(f"\nLive AI: {len(live)} decisions · " + ", ".join(f"{k} {v}" for k, v in cats.items()))
    print(f"Changed by policy: {sum(bool(x.get('changed_by_policy')) for x in live)} · "
          f"proposals: {sum(bool(x.get('proposals')) for x in live)} · "
          f"incomplete records: {sum(not x.get('record_complete', False) for x in live)} · "
          f"broke a limit after the checks or skipped: {len(bad)}")
    print(f"Saved to {lpath}")


if "--live" in sys.argv:
    live_test()

if failures:
    raise SystemExit(f"{len(failures)} scenario checks failed")
print("All scenario checks passed.")
