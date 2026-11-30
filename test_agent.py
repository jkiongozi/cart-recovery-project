"""Offline checks of the seven core business policies: no OpenAI key or API call.
Run: python test_agent.py   (never writes into data/)"""
import csv
import os
import re
import tempfile

import agent as a

REAL_DATA_DIR = a.DATA_DIR
a.DATA_DIR = tempfile.mkdtemp()   # test runs never write into data/recommendations.csv or the export


def carts(pred):
    return [c for c in a.CHECKOUTS if pred(c)]


def msg(day, incentive="none", detail=""):
    return {"day": day, "purpose": "Test message", "incentive": incentive, "incentive_detail": detail}


def decision(cid, messages=(), **extra):
    return {"cart_id": cid, "priority": "Medium", "priority_reason": "Medium intent and moderate profit.",
            "risk": "Medium", "risk_reason": "Test.", "opportunity": "Test opportunity.", "objective": "Recover profit.",
            "strategy": "Test strategy.", "justification": "Test.", "messages": list(messages),
            "alternatives": [{"strategy": "No contact", "why_rejected": "Test."},
                             {"strategy": "Free shipping later", "why_rejected": "Test."}],
            "uncertainties": "Test.", "follow_up": "Check again on Day 4.", "confidence": "High", **extra}


def rec(cid, messages=(), **extra):
    return a.evaluate_decision(decision(cid, messages, **extra))


def with_policy(old, new):
    """Run checks with one line of policies.md changed. Returns the original reader to restore."""
    original = a.get_store_policies
    text = original()["policies"]
    assert old in text, old
    a.get_store_policies = lambda: {"policies": text.replace(old, new)}
    return original


first = max(carts(lambda c: c["previous_orders"] == 0), key=lambda c: c["cart_value"])
back = max(carts(lambda c: c["previous_orders"] > 0), key=lambda c: c["cart_value"])
small_back = min(carts(lambda c: c["previous_orders"] > 0 and 30 <= c["cart_value"] <= 40), key=lambda c: c["cart_value"])
small_first = min(carts(lambda c: c["previous_orders"] == 0 and 30 <= c["cart_value"] <= 40), key=lambda c: c["cart_value"])

# The policy file is read as the seven policies
pol = a._policy_numbers()
assert pol["margin_pct"] == 40 and pol["product_cost_pct"] == 60 and pol["incentive_cap_pct"] == 20
assert pol["max_discount_pct"] == 5 and pol["free_shipping_cost"] == 7 and pol["email_cost"] == 0
assert pol["eligibility_hours"] == 24 and pol["max_messages"] == 2 and pol["close_day"] == 7

# Privacy: the AI never sees IDs or locations
view = a.safe_view(first)
assert not {"visitor_id", "state", "city", "email"} & set(view)
with open(os.path.join(REAL_DATA_DIR, "open_carts.csv"), encoding="utf-8") as f:
    header = f.readline()
assert "visitor" not in header and "city" not in header

# Policy 1: top 10% is high value; value alone is not a priority reason or a review reason
values = sorted(c["cart_value"] for c in a.CHECKOUTS)
share = sum(v >= a.HIGH_VALUE for v in values) / len(values)
assert 0.09 <= share <= 0.11 and 100 <= a.HIGH_VALUE <= 120 and a.safe_view(first)["high_value"]
r = rec(first["cart_id"], priority_reason="High value.")["record"]
assert "Policy 1: ADJUST" in r["policy_compliance"]
r = rec(first["cart_id"], human_review_reason_type="significant uncertainty", human_review_reason="Very large cart.")
assert r["review"] is False and "high cart value alone" in r["record"]["policy_changes"]

# Policy 2: window, 24 hours, at most 2 messages, consent, no contact is allowed
assert a.contact_stage(0) == "not yet eligible" and a.contact_stage(1) == "contact window open"
assert a.contact_stage(6) == "contact window open" and a.contact_stage(7) == "window closed"
r = rec(back["cart_id"], [msg(0.5), msg(2), msg(4), msg(6), msg(8)])
assert [m["day"] for m in r["kept"]] == [2, 4] and len(r["dropped"]) == 3
assert any("24 hours" in d for d in r["dropped"]) and any("window has ended" in d for d in r["dropped"])
assert any("at most 2" in d for d in r["dropped"])
r = rec(back["cart_id"], [])
assert r["record"]["action_category"] == "No contact" and not r["record"]["changed_by_policy"]
assert r["record"]["approval_requirements"].startswith("None")

# Policy 5: never an incentive in the first message; the message is kept without it
r = rec(back["cart_id"], [msg(1, "free shipping")])
assert r["kept"][0]["incentive"] == "none" and "first recovery message" in r["record"]["proposals_for_management"]

# Policy 3: the 5% discount only for returning customers; first-time buyers may get free shipping later
r = rec(first["cart_id"], [msg(1), msg(4, "5% discount")])
assert r["kept"][1]["incentive"] == "none" and "only for returning customers" in r["record"]["proposals_for_management"]
r = rec(first["cart_id"], [msg(1), msg(4, "free shipping")])
assert r["kept"][1]["incentive"] == "Free shipping" and r["fin"]["incentive_cost_if_recovered"] == 7
r = rec(back["cart_id"], [msg(1), msg(4, "5% discount")])
assert r["kept"][1]["incentive"] == "5% discount"
assert r["fin"]["incentive_cost_if_recovered"] == round(back["cart_value"] * 0.05, 2)
assert r["fin"]["profit_if_recovered"] == round(back["cart_value"] * 0.4 - back["cart_value"] * 0.05, 2)

# Policy 5: the cap (20% of gross profit) and unauthorized incentives become proposals
gross, cap = a.incentive_cap(back)
assert gross == round(back["cart_value"] * 0.4, 2) and cap == round(gross * 0.2, 2)
assert a.incentive_cap({"cart_value": 100})[1] == 8.0 and a.incentive_cap({"cart_value": 25})[1] == 2.0
r = rec(small_first["cart_id"], [msg(1), msg(3, "free shipping")])
assert r["kept"][1]["incentive"] == "none" and "above the incentive cap" in r["record"]["proposals_for_management"]
r = rec(back["cart_id"], [msg(1), msg(3, "other", "10% coupon")])
assert r["kept"][1]["incentive"] == "none" and "not an authorized incentive" in r["record"]["proposals_for_management"]
r = rec(back["cart_id"], [msg(2)], strategy="Send a reminder and a 15% off code.")
assert "15% offer" in r["record"]["proposals_for_management"]
assert r["record"]["confidence"] == "Medium"            # High is lowered while purchase rates are unknown

# Policy 4: intent score points, separate from risk
score, band, hits = a.intent(back)
assert score == sum(a.INTENT_POINTS[h] for h in hits) and "bought before" in hits
assert 0 <= score <= 100 and band in ("Low", "Medium", "High")
assert a.safe_view(carts(lambda c: c["reached_checkout"])[0])["reminder_focus"] == "checkout-completion message"
assert a.safe_view(carts(lambda c: not c["reached_checkout"])[0])["reminder_focus"] == "cart message"

# Policy 2 natural return: rates from the data, returning customers flagged
nr = a.safe_view(back)["natural_return_within_7_days"]
assert nr["customer_type"].startswith("bought before:") and nr["often_returns_on_its_own"]

# Policy 7: human review only for the four reasons, stated, and checked
r = rec(back["cart_id"], human_review_reason_type="missing information", human_review_reason="Purchase rates are unknown.")
assert r["review"] is False and "no critical input is missing" in r["record"]["policy_changes"]
r = rec(back["cart_id"], human_review_reason_type="exceeds authority", human_review_reason="Wants a phone call.")
assert r["review"] is False and "nothing in this strategy exceeds" in r["record"]["policy_changes"]
r = rec(back["cart_id"], [msg(1), msg(3, "other", "SMS with a 10% code")],
        human_review_reason_type="exceeds authority", human_review_reason="The SMS offer needs approval.")
assert r["review"] is True and r["record"]["action_category"] == "Human review"
r = rec(back["cart_id"], human_review_reason_type="policy conflict", human_review_reason="")
assert r["review"] is False and "must say exactly" in r["record"]["policy_changes"]
zero = carts(lambda c: c["cart_value"] <= 0)[0]
r = rec(zero["cart_id"], human_review_reason_type="missing information", human_review_reason="Cart value is $0.")
assert r["review"] is True

# Policy 6: every record has the required parts; the review report shows them
out = a.submit_review([decision(back["cart_id"], [msg(1), msg(4, "5% discount")])])["report"]
for part in ["Evidence:", "Opportunity:", "Strategy:", "Plan after policy checks:", "Financial impact:",
             "Alternatives considered:", "Policy compliance:", "Uncertainty:", "Approval needed:", "Follow-up:"]:
    assert part in out, part

# Consent: with no simulated subscription every message is dropped
for c in a.CHECKOUTS:
    c["marketing_state"] = "UNKNOWN"
r = rec(back["cart_id"], [msg(1), msg(4)])
assert not r["kept"] and all("consent" in d for d in r["dropped"])
for c in a.CHECKOUTS:
    c["marketing_state"] = "SUBSCRIBED"

# Replay day: a cart judged on Day 5 cannot get a Day 2 message
orig = with_policy("Evaluate each cart this many days after it was left: 1",
                   "Evaluate each cart this many days after it was left: 5")
r = rec(back["cart_id"], [msg(2), msg(5), msg(6, "free shipping")])
assert [m["day"] for m in r["kept"]] == [5, 6] and "has passed" in r["dropped"][0]
a.get_store_policies = orig
orig = with_policy("Incentive cap as % of estimated gross profit: 20%", "Incentive cap as % of estimated gross profit: 50%")
assert a.incentive_cap({"cart_value": 100})[1] == 20.0
a.get_store_policies = orig
orig = with_policy("- Free shipping: ?%", "- Free shipping: 12%")
r = rec(first["cart_id"], [msg(1), msg(4, "free shipping")])
assert r["fin"]["expected_profit"] == round(0.12 * (first["cart_value"] * 0.4 - 7), 2)
a.get_store_policies = orig

# check_strategy (the Validate step) matches the final record
chk = a.check_strategy(back["cart_id"], [msg(1, "5% discount"), msg(3, "5% discount")])
assert chk["plan_after_checks"] == "Day 1 message; Day 3 message with 5% discount" and chk["turned_into_proposals"]

# Budget demonstration: never overspends; every incentive is authorized for that cart
plan = a.plan_incentive_budget(50)
assert plan["spent_if_all_recovered"] <= 50 and plan["carts_chosen"] > 0
assert [p["intent_score"] for p in plan["plan"]] == sorted((p["intent_score"] for p in plan["plan"]), reverse=True)
for p in plan["plan"]:
    assert a.incentive_problem(a.BY_ID[p["cart_id"]], p["incentive"]) is None

# Totals are computed in code
big = sorted(a.CHECKOUTS, key=lambda c: -c["cart_value"])[:5]
out = a.submit_review([decision(c["cart_id"], [msg(1)]) for c in big])["report"]
total = float(re.search(r"Total value of these carts:\*\* \$([\d,.]+)", out).group(1).replace(",", ""))
assert abs(total - sum(c["cart_value"] for c in big)) < 0.01

# Export: one row per reviewed cart with the section 7 fields
a.submit_review([decision(back["cart_id"], [msg(1), msg(4, "5% discount")]),
                 decision(first["cart_id"], [msg(1), msg(4, "5% discount")])])
with open(os.path.join(a.DATA_DIR, a.EXPORT_PATH_NAME), encoding="utf-8-sig") as f:
    rows = list(csv.DictReader(f))[-2:]
assert list(rows[0]) == a.EXPORT_COLUMNS
b_row = next(x for x in rows if x["cart_id"] == back["cart_id"])
f_row = next(x for x in rows if x["cart_id"] == first["cart_id"])
assert b_row["incentive_type"] == "5% discount" and float(b_row["estimated_incentive_cost"]) > 0
assert f_row["changed_by_policy"] == "True" and f_row["incentive_type"] == "none"
for col in ["recovery_priority", "evidence", "business_opportunity", "recommended_strategy", "policy_compliance",
            "approval_requirements", "follow_up_and_monitoring", "operational_feasibility"]:
    assert b_row[col], col

# Store-wide ideas: evidence from code; offers beyond policy become proposals, not silent changes
idea = {"title": "Shorter mobile checkout", "dataset": "2016-17", "group": "device", "segment": "mobile",
        "recommendation": "Try one-page checkout on phones.", "why_it_may_help": "Associated with leaving.",
        "how_to_test": "Compare checkout completion.", "effort": "Medium"}
out = a.submit_recommendations([idea])["report"]
row = a.STATS["2016-17"]["patterns"]["device"]["mobile"]
assert f"{row['abandonment_rate_pct']}% abandoned" in out and a.LAST_STRATEGY == out
assert "error" in a.submit_recommendations([{**idea, "segment": "smart fridge"}])
out = a.submit_recommendations([{**idea, "recommendation": "Offer a 10% coupon to first-time mobile buyers."}])["report"]
assert "Proposal for management" in out
assert "Proposal for management" not in a.submit_recommendations(
    [{**idea, "recommendation": "Offer returning customers the 5% discount."}])["report"]


# Fixes from testing: day as text, incentive wording, text-plan mismatch, missing fields, duplicates, $0 carts
r = rec(back["cart_id"], [{"day": "2", "incentive": "none"}, {"day": "Day 4", "incentive": "Free Shipping offer"}])
assert [m["day"] for m in r["kept"]] == [2, 4] and r["kept"][1]["incentive"] == "Free shipping"
assert rec(back["cart_id"], [msg(1), msg(4, "5% off")])["kept"][1]["incentive"] == "5% discount"
assert rec(back["cart_id"], [msg(1), msg(4, "10% off")])["kept"][1]["incentive"] == "none"
r = rec(first["cart_id"], [msg(1)], strategy="One reminder with free shipping.")
assert "mentions free shipping" in r["record"]["policy_changes"] and r["record"]["changed_by_policy"]
r = rec(first["cart_id"], [msg(1)], strategy="One reminder, without any discount or free shipping.")
assert r["record"]["policy_changes"] == ""
r = a.evaluate_decision({"cart_id": back["cart_id"], "messages": [msg(1)]})
assert "the AI left out" in r["record"]["policy_compliance"]
r = rec(zero["cart_id"], [msg(1)])
assert "critical information is missing" in r["record"]["policy_compliance"]
a.STRICT_RECORDS, a.LAST_DECISIONS = True, []
a._SENT_BACK.clear()
assert "incomplete" in a.submit_review([{"cart_id": first["cart_id"], "messages": []}])["error"]
assert len(a.LAST_DECISIONS) == 0
assert "report" in a.submit_review([{"cart_id": first["cart_id"], "messages": []}]) and len(a.LAST_DECISIONS) == 1
assert "report" in a.submit_review([decision(back["cart_id"], [msg(1)])])        # complete records go straight in
assert "Already decided" in a.submit_review([decision(back["cart_id"], [])])["report"] and len(a.LAST_DECISIONS) == 2
a.STRICT_RECORDS, a.LAST_DECISIONS, a.LAST_EXPORT_ROWS, a.LAST_REVIEW = False, [], [], None

# Limits and unknown IDs
assert len(a.list_abandoned_checkouts(limit=-1)["carts"]) == 20
assert a.list_abandoned_checkouts(high_value_only=True, limit=5)["carts"][0]["high_value"]
assert "error" in a.get_checkout("nope") and "error" in a.check_strategy("nope")
assert "error" in a.submit_review([decision("nope")])

print("All checks passed.")
