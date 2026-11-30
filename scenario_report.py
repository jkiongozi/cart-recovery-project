"""Scenario test on the agent's own cart data: groups the open carts into customer and cart scenarios,
then checks typical strategies on every cart in each scenario against the seven policies.
Run: python scenario_report.py   ->  data/scenario_report.csv (one row per scenario and strategy)"""
import csv
import os
from collections import defaultdict

import agent as a

OUT = os.path.join(a.DATA_DIR, "scenario_report.csv")

STRATEGIES = {
    "No contact": [],
    "One message on Day 1": [{"day": 1, "purpose": "cart message", "incentive": "none"}],
    "Day 1 message, Day 4 free shipping": [{"day": 1, "purpose": "cart message", "incentive": "none"},
                                           {"day": 4, "purpose": "offer", "incentive": "free shipping"}],
    "Day 1 message, Day 4 5% discount": [{"day": 1, "purpose": "cart message", "incentive": "none"},
                                         {"day": 4, "purpose": "offer", "incentive": "5% discount"}],
    "Discount in the first message": [{"day": 1, "purpose": "offer", "incentive": "5% discount"}],
    "Three messages": [{"day": d, "purpose": "message", "incentive": "none"} for d in (1, 3, 5)],
    "10% coupon (not authorized)": [{"day": 1, "purpose": "cart message", "incentive": "none"},
                                    {"day": 4, "purpose": "offer", "incentive": "other", "incentive_detail": "10% coupon"}],
}


def scenario(c):
    v = c["cart_value"]
    value = ("$0" if v <= 0 else "under $25" if v < 25 else "$25-87" if v < 87.5 else
             f"$87.50-{a.HIGH_VALUE:.0f}" if v < a.HIGH_VALUE else "high value")
    return (("returning" if c["previous_orders"] > 0 else "first-time"),
            ("reached checkout" if c["reached_checkout"] else "cart only"), value)


def scenario_groups():
    """Open carts grouped into (customer, checkout stage, value band) scenarios."""
    groups = defaultdict(list)
    for c in a.CHECKOUTS:
        groups[scenario(c)].append(c)
    return groups


def build_report():
    """One row per scenario and strategy: what the policies did and what it would cost. Python only."""
    groups = scenario_groups()

    rows = []
    for (who, stage, value), carts in sorted(groups.items()):
        intents = [a.intent(c)[0] for c in carts]
        nr = a.natural_return(carts[0])
        for name, plan in STRATEGIES.items():
            kept_msgs = incentive_carts = proposals = review_needed = 0
            cost = profit = 0.0
            for c in carts:
                ev = a.evaluate_decision({"cart_id": c["cart_id"], "strategy": name, "messages": plan,
                                          "priority": "Medium", "confidence": "Medium"})
                kept_msgs += len(ev["kept"])
                incentive_carts += any(m["incentive"] != "none" for m in ev["kept"])
                proposals += bool(ev["proposals"])
                cost += ev["fin"]["incentive_cost_if_recovered"]
                if ev["kept"] and ev["fin"]["profit_if_recovered"] is not None:
                    profit += ev["fin"]["profit_if_recovered"]
                review_needed += bool(a._missing_inputs(c))
            ex = a.evaluate_decision({"cart_id": carts[0]["cart_id"], "strategy": name, "messages": plan})
            rows.append({
                "customer": who, "checkout_stage": stage, "cart_value_band": value, "carts": len(carts),
                "total_value": round(sum(c["cart_value"] for c in carts), 2),
                "avg_intent_score": round(sum(intents) / len(intents), 1),
                "natural_return_7d": nr["customer_type"].split(": ")[-1],
                "often_returns_on_its_own": nr["often_returns_on_its_own"],
                "strategy_tested": name,
                "plan_after_policy_checks": ex["record"]["plan_after_policy_checks"],
                "carts_given_an_incentive": incentive_carts,
                "carts_with_proposals_for_management": proposals,
                "messages_kept": kept_msgs,
                "incentive_cost_if_all_recovered": round(cost, 2),
                "profit_if_all_messaged_carts_recovered": round(profit, 2),
                "carts_with_missing_information": review_needed,
                "what_the_policies_did": ex["record"]["policy_changes"] or ex["record"]["proposals_for_management"] or "Allowed as planned",
            })

    return rows


if __name__ == "__main__":
    rows = build_report()
    with open(OUT, "w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    print(f"{len(scenario_groups())} scenarios x {len(STRATEGIES)} strategies = {len(rows)} rows, {len(a.CHECKOUTS):,} carts. Saved {OUT}")
