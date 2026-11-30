"""Export the agent's decisions to one CSV: cart details, strategy, explanation and estimated incentive costs.

Run:  python export_recommendations.py          (latest decision per cart)
      python export_recommendations.py --all    (every decision)

The agent already adds a full decision record to data/recommendations_export.csv after every review.
Run this script to re-check those records against the current policies.md (for example after you change
a number), or to rebuild the file from the decision log data/recommendations.csv.
Every number comes from agent.py, never from the AI. Opens directly in Excel (UTF-8 with BOM).
"""
import csv
import os
import sys

import agent as a

EXPORT = os.path.join(a.DATA_DIR, a.EXPORT_PATH_NAME)
LOG = os.path.join(a.DATA_DIR, "recommendations.csv")
# Decisions made before the seven-policy update used five fixed actions. Each becomes the matching plan.
LEGACY = {"No action": [], "Reminder email": [("first", "none")],
          "Free shipping": [("first", "none"), ("later", "free shipping")],
          "5% discount": [("first", "none"), ("later", "5% discount")]}


def _messages_from_export(row):
    days = [float(d.replace("Day", "").strip()) for d in row["message_days"].split(",") if "Day" in d]
    incs = [i.strip().lower() for i in row["incentive_type"].split(",") if i.strip() and i.strip() != "none"]
    msgs = [{"day": d, "purpose": "as recorded", "incentive": "none"} for d in days]
    if incs and msgs:
        msgs[-1]["incentive"] = incs[-1]      # an incentive can only sit in a later message
    return msgs


def _decision_from_export(row):
    kind, _, reason = row["human_review"].partition(": ")
    j = {"cart_id": row["cart_id"], "priority": row["recovery_priority"], "priority_reason": row["priority_reason"],
         "risk": row["ai_risk"], "risk_reason": row["risk_reason"], "opportunity": row["business_opportunity"],
         "objective": row["business_objective"], "strategy": row["recommended_strategy"],
         "justification": row["justification"], "messages": _messages_from_export(row),
         "alternatives": [row["alternatives_considered"]], "confidence": row["confidence"],
         "follow_up": row["follow_up_and_monitoring"],
         "uncertainties": row["uncertainties_and_assumptions"],
         "additional_info_needed": row["additional_info_needed"]}
    if kind in a.HUMAN_REVIEW_REASONS:
        j.update(human_review_reason_type=kind, human_review_reason=reason)
    return j, row["exported_at"]


def _decision_from_log(row):
    c = a.BY_ID[row["cart_id"]]
    day = a.evaluation_day(c)
    plan = LEGACY.get(row["recommended_action"])
    j = {"cart_id": row["cart_id"], "priority": "Not given", "priority_reason": "",
         "risk": "", "risk_reason": "", "opportunity": "", "objective": "",
         "strategy": f"{row['recommended_action']} (recorded before the seven-policy update)",
         "justification": row.get("reason", ""), "alternatives": [], "confidence": row.get("confidence") or "Low",
         "uncertainties": "Recorded under the earlier five-action format; re-checked under the current policies",
         "follow_up": ""}
    if plan is None:   # escalations and anything else: no message, human review must be re-justified
        j["messages"] = []
        if "escalate" in row["recommended_action"].lower():
            j.update(human_review_reason_type="policy conflict", human_review_reason=row.get("reason", ""))
    else:
        later = min(day + 3, (a._policy_numbers()["close_day"] or 7) - 1)
        j["messages"] = [{"day": day if when == "first" else later, "purpose": "as recorded", "incentive": inc}
                         for when, inc in plan]
    return j, row["timestamp"]


def main(keep_all=False):
    sources = []
    if os.path.exists(EXPORT):
        with open(EXPORT, encoding="utf-8-sig") as f:
            rows = list(csv.DictReader(f))
        if rows and list(rows[0]) == a.EXPORT_COLUMNS:
            sources = [_decision_from_export(r) for r in rows if r["cart_id"] in a.BY_ID]
    if not sources:
        if not os.path.exists(LOG):
            raise SystemExit("No decisions yet. Run a review in the agent first.")
        with open(LOG, encoding="utf-8") as f:
            sources = [_decision_from_log(r) for r in csv.DictReader(f) if r.get("cart_id") in a.BY_ID]
    if not keep_all:
        latest = {}
        for j, stamp in sources:   # files are in time order, so the last decision per cart wins
            latest[j["cart_id"]] = (j, stamp)
        sources = list(latest.values())

    out = [a.export_row(a.evaluate_decision(j), stamp=stamp) for j, stamp in sources]
    out.sort(key=lambda x: (-x["cart_value"], x["cart_id"]))
    path = a.write_export(out, append=False)
    cost = sum(x["estimated_incentive_cost"] for x in out)
    print(f"Exported {len(out)} decision record{'s' if len(out) != 1 else ''} to {path}")
    print(f"Changed by the current policies: {sum(x['changed_by_policy'] for x in out)} · "
          f"with proposals for management: {sum(bool(x['proposals_for_management']) for x in out)} · "
          f"estimated incentive cost if all recovered: ${cost:,.2f}")
    return path


if __name__ == "__main__":
    main(keep_all="--all" in sys.argv)
