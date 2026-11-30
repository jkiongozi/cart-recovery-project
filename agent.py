"""Cart Recovery Agent.

Run:  python agent.py
Then chat with it, e.g. "Review my 5 most recent carts".

The AI decides which tools to call; Python does the data access and math.
Only the prepared Excel data is used. Visitor IDs and locations never reach the AI.
"""
import csv
import functools
import json
import os
import re
from datetime import datetime, timezone

import requests
from dotenv import load_dotenv

from agent_data import load_for_app
from prepare_data import BASE, DATA_DIR
from risk import ACTIONS, average_cart

RECOVERY_ACTIONS = {"Reminder email", "Free shipping", "5% discount"}   # older names, kept for imports

load_dotenv(os.path.join(BASE, ".env"), override=True)   # .env wins over an old key saved in Windows

OPENAI_API_KEY = os.getenv("OPENAI_API_KEY")
MODEL = os.getenv("OPENAI_MODEL", "gpt-4o-mini")
OPENAI_URL = "https://api.openai.com/v1/chat/completions"
POLICIES = os.path.join(BASE, "prompts", "policies.md")

# ---------- Load the prepared data once at startup ----------
print("Loading carts from the prepared Excel data...")
CHECKOUTS, STATS = load_for_app()
AS_OF = STATS["2016-17"]["as_of_date"]
SIMULATED = all(c["marketing_state"] == "SUBSCRIBED" for c in CHECKOUTS)
BY_ID = {c["cart_id"]: c for c in CHECKOUTS}
AVG_CART = average_cart(CHECKOUTS)  # average of carts above $0
ZERO_CARTS = sum(1 for c in CHECKOUTS if c["cart_value"] <= 0)
HIGH_VALUE = STATS["2016-17"]["high_value_threshold"]    # policy 2.1: top 10% of open cart values
NATURAL = STATS["2016-17"]["natural_return"]              # policy 3.1: bought later with no action

# ---------- The agent's instructions ----------
with open(os.path.join(BASE, "prompts", "cart_recovery_system_prompt.md"), encoding="utf-8") as f:
    SYSTEM_PROMPT = f.read()

SYSTEM_PROMPT += f"""

## Runtime context (added by the code)
- The data ends on {AS_OF}. Contact timing is a historical replay: each cart is judged a set number of days after it was left (see contact_stage).
- High-value carts are those worth ${HIGH_VALUE:,.2f} or more (top 10% of open carts).
- Email consent is {"simulated: every cart is treated as subscribed" if SIMULATED else "unknown, so no email action is allowed"}.
- Your only data source is the prepared Excel data. No ML model is connected yet. Do not pretend to check other sources.
- Tools return facts only. Judging risk, setting priority and writing the strategy is YOUR job.
- For timing use evaluation_day (the replay day each cart is judged on), not days_since_abandoned (its age at the end of the data). Message days count from the day the cart was left.
- The data has no message history, so no earlier recovery message is assumed: every cart in the window may still get the full number of messages policy 2 allows (see messages_still_allowed).
- For questions about all carts, call summarize_all_carts first, then look at the carts that matter.
"""


# ---------- Policy facts, all computed in code ----------
INTENT_POINTS = {"reached checkout": 35, "bought before": 25, "repeat visit": 15,
                 "20+ pageviews": 15, "10+ minutes on site": 10, "removed an item": -10}   # policy 4


def intent(c):
    """Policy 4: transparent purchase-intent score, separate from abandonment risk."""
    signals = {"reached checkout": bool(c["reached_checkout"]),
               "bought before": c.get("previous_orders", 0) > 0,
               "repeat visit": (c.get("visit_number") or 1) > 1,
               "20+ pageviews": (c.get("pageviews") or 0) >= 20,
               "10+ minutes on site": (c.get("time_on_site") or 0) >= 600,
               "removed an item": bool(c["removed_from_cart"])}
    hits = [k for k, on in signals.items() if on]
    score = max(0, min(100, sum(INTENT_POINTS[k] for k in hits)))
    band = "High" if score >= 60 else "Medium" if score >= 30 else "Low"
    return score, band, hits


def evaluation_day(c):
    """Historical replay: the day after abandonment at which this cart is judged.
    'data end' in policies.md uses the real age at the end of the data instead."""
    setting = _policy_numbers()["evaluation_day"]
    day = c["days_since_abandoned"] if setting is None else setting
    return int(day) if float(day).is_integer() else day


def _window(pol=None):
    pol = pol or _policy_numbers()
    return (pol["eligibility_hours"] or 24) / 24, pol["close_day"] or 7, int(pol["max_messages"] or 2)


def contact_stage(day):
    """Policy 2: the communication window. Inside it the agent decides whether and when to write."""
    start, close, _ = _window()
    if day < start:
        return "not yet eligible"
    if day >= close:
        return "window closed"
    return "contact window open"


def reminder_focus(c, stage):
    """Policy 4: checkout progress suggests the message focus. It does not show why the shopper left."""
    if stage != "contact window open":
        return "none"
    return "checkout-completion message" if c["reached_checkout"] else "cart message"


def natural_return(c):
    """Policy 2: how often similar carts were bought within 7 days with no action."""
    seg = NATURAL["segments"]
    ctype = "bought before" if c.get("previous_orders", 0) > 0 else "never bought"
    stage = "reached checkout" if c["reached_checkout"] else "left before checkout"
    multiple = _policy_numbers()["often_returns_multiple"] or 2
    often = [name for name, pct in [(ctype, seg["customer_type"][ctype]["came_back_pct"]),
                                    (stage, seg["checkout_stage"][stage]["came_back_pct"])]
             if pct >= multiple * NATURAL["overall_pct"]]
    return {"customer_type": f"{ctype}: {seg['customer_type'][ctype]['came_back_pct']}%",
            "checkout_stage": f"{stage}: {seg['checkout_stage'][stage]['came_back_pct']}%",
            "all_carts": f"{NATURAL['overall_pct']}%",
            "often_returns_on_its_own": bool(often),
            "often_returning_segments": often}


def incentive_cap(c):
    """Policy 5: incentives may not exceed a share of estimated gross profit."""
    pol = _policy_numbers()
    gross = c["cart_value"] * (1 - (pol["product_cost_pct"] or 0) / 100)
    return round(gross, 2), (round(gross * pol["incentive_cap_pct"] / 100, 2)
                             if pol["incentive_cap_pct"] is not None else None)


def safe_view(c):
    """Facts the AI is allowed to see: no visitor IDs or locations, and no verdicts."""
    subscribed = c["marketing_state"] == "SUBSCRIBED"
    orders = c.get("previous_orders", 0)
    day = evaluation_day(c)
    stage = contact_stage(day)
    _, close, most = _window()
    score, band, hits = intent(c)
    gross, cap = incentive_cap(c)
    return {
        "cart_id": c["cart_id"],
        "session_date": c["created_at"],
        "days_since_abandoned": c["days_since_abandoned"],
        "cart_value": c["cart_value"],
        "item_count": c["item_count"],
        "reached_checkout": bool(c["reached_checkout"]),
        "removed_items": bool(c["removed_from_cart"]),
        "device": c["device_category"],
        "traffic_source": c["traffic_source"],
        "traffic_medium": c["traffic_medium"],
        "pageviews": c["pageviews"],
        "time_on_site_seconds": c["time_on_site"],
        "visit_number": c["visit_number"],
        "email_subscribed": subscribed,
        "consent_is_simulated": subscribed,
        "returning_customer": orders > 0,
        "eligible_for_5pct_discount": orders > 0,
        "previous_orders": orders,
        "lifetime_spend": c.get("lifetime_spend", 0.0),
        "high_value": c["cart_value"] >= HIGH_VALUE,
        "evaluation_day": day,
        "contact_stage": stage,
        "messages_already_sent": 0,
        "messages_still_allowed": most if stage == "contact window open" else 0,
        "message_days_allowed": f"Day {max(day, _window()[0]):g} to before Day {close:g}"
        if stage == "contact window open" else "none",
        "reminder_focus": reminder_focus(c, stage),
        "intent_score": score,
        "intent_band": band,
        "intent_signals": hits,
        "estimated_gross_profit": gross,
        "incentive_cap": cap,
        "natural_return_within_7_days": natural_return(c),
    }


# ---------- Tools ----------
def list_abandoned_checkouts(limit=20, min_value=0, max_days_old=None, reached_checkout_only=False,
                             returning_only=False, high_value_only=False, sort_by="newest"):
    if not isinstance(limit, int) or limit < 1:
        limit = 20   # never pass a missing or negative limit into the slice
    views = [safe_view(c) for c in CHECKOUTS if c["cart_value"] >= (min_value or 0)]
    if max_days_old is not None:
        views = [v for v in views if v["days_since_abandoned"] <= max_days_old]
    if reached_checkout_only:
        views = [v for v in views if v["reached_checkout"]]
    if returning_only:
        views = [v for v in views if v["returning_customer"]]
    if high_value_only:
        views = [v for v in views if v["high_value"]]
    if sort_by == "intent":
        views.sort(key=lambda v: (-v["intent_score"], -v["cart_value"], v["cart_id"]))
    elif sort_by == "value":
        views.sort(key=lambda v: (-v["cart_value"], v["cart_id"]))
    else:
        views.sort(key=lambda v: (v["days_since_abandoned"], v["cart_id"]))
    return {
        "total_found": len(views),
        "high_value_threshold": HIGH_VALUE,
        "store_average_cart_value_excluding_zero": AVG_CART,
        "zero_value_carts_in_store": ZERO_CARTS,
        "carts": views[:limit],
    }


def _band(value, edges, labels):
    for edge, label in zip(edges, labels):
        if value <= edge:
            return label
    return labels[-1]


def summarize_all_carts():
    """Plain counts and dollar totals across every open cart. No verdicts."""
    views = [safe_view(c) for c in CHECKOUTS]
    groups = {"by_age": {}, "by_stage": {}, "by_device": {}, "by_customer": {}, "by_cart_value": {},
              "by_intent": {}, "by_priority": {}}
    for v in views:
        keys = {
            "by_age": _band(v["days_since_abandoned"], [3, 7, 30],
                            ["0-3 days", "3-7 days", "7-30 days", "over 30 days"]),
            "by_stage": "reached checkout" if v["reached_checkout"] else "left before checkout",
            "by_device": v["device"],
            "by_customer": "returning customer" if v["returning_customer"] else "first-time buyer",
            "by_cart_value": _band(v["cart_value"], [0, 50, 150],
                                   ["$0", "$0.01-50", "$50-150", "over $150"]),
            "by_intent": f"{v['intent_band']} intent",
            "by_priority": "high value" if v["high_value"] else "regular",
        }
        for group, key in keys.items():
            b = groups[group].setdefault(key, {"carts": 0, "value": 0.0})
            b["carts"] += 1
            b["value"] = round(b["value"] + v["cart_value"], 2)
    return {"total_open_carts": len(views), "total_value": round(sum(v["cart_value"] for v in views), 2),
            "zero_value_carts": ZERO_CARTS, "average_cart_excluding_zero": AVG_CART,
            "as_of_date": AS_OF, "high_value_threshold": HIGH_VALUE,
            "natural_return_within_7_days": NATURAL, **groups}


def compare_datasets():
    """Rates from both files. 2020-21 has no dollar figures: its cart values are unreliable."""
    return {name: {k: v for k, v in s.items() if k != "patterns"} for name, s in STATS.items()}


def analyze_abandonment():
    """Abandonment by group across ALL cart sessions, for both periods. Facts only."""
    keep = 1 - (_policy_numbers()["product_cost_pct"] or 0) / 100
    out = {}
    for name, s in STATS.items():
        groups = {}
        for group, rows in s["patterns"].items():
            groups[group] = {k: ({**r, "store_keeps_on_abandoned_value": round(r["abandoned_value"] * keep, 2)}
                                 if "abandoned_value" in r else r) for k, r in rows.items()}
        out[name] = {"period": s["period"], "overall_abandonment_rate_pct": s["abandonment_rate_pct"],
                     "groups": groups}
    return {**out, "how_to_read": "points_vs_overall above 0 means this group abandons more than average. "
            "Groups under 100 sessions are left out. 2020-21 has no dollar, cart value or product count groups."}


OFFER_RE = re.compile(r"(\d+(?:\.\d+)?)\s*(?:%|percent)\s*(?:off|discount|coupon|promo|welcome|offer)|"
                      r"(?:discount|coupon|promo)\w*\s+(?:of\s+)?(\d+(?:\.\d+)?)\s*(?:%|percent)", re.I)


def _policy_conflict(text):
    """Offers other than the policy size. The 5% recovery discount is the only discount the policies allow."""
    allowed = _policy_numbers()["max_discount_pct"]
    for m in OFFER_RE.finditer(text):
        pct = float(m.group(1) or m.group(2))
        if allowed is None:
            return f"proposes a {pct:g}% offer, but the discount size is missing in policies.md"
        if pct != allowed:
            return f"proposes a {pct:g}% offer; the policies only allow the {allowed:g}% recovery discount for returning customers"
    return None


def submit_recommendations(recommendations, notes=""):
    """Finish a strategy answer: the AI gives ideas; Python adds the evidence and checks the policies."""
    cards, rejected = [], []
    for r in recommendations:
        title = _cell(r.get("title", "Untitled"))
        dataset, group, segment = r.get("dataset"), r.get("group"), r.get("segment")
        row = STATS.get(dataset, {}).get("patterns", {}).get(group, {}).get(segment)
        if row is None:
            rejected.append(f"{title}: no evidence for {dataset} / {group} / {segment}")
            continue
        text = " ".join(str(r.get(k, "")) for k in ("recommendation", "why_it_may_help", "how_to_test"))
        conflict = _policy_conflict(text)   # policy 7: beyond the limits = a proposal for management
        value = (f"; ${row['abandoned_value']:,.2f} abandoned" if "abandoned_value" in row else "")
        cards.append("\n".join([
            f"{len(cards) + 1}. **{title}** (effort: {r.get('effort', 'not given')})  ",
            f"   - **Do this:** {_cell(r.get('recommendation', ''))}  ",
            f"   - **Evidence ({dataset}):** {segment}: {row['abandonment_rate_pct']}% abandoned, "
            f"{row['points_vs_overall']:+.1f} points vs. overall, {row['sessions']:,} sessions{value}  ",
            f"   - **Why it may help:** {_cell(r.get('why_it_may_help', ''))}  ",
            f"   - **How to test it:** {_cell(r.get('how_to_test', ''))}",
            *([f"   - **Proposal for management:** {conflict}. It needs a policy change or management approval "
               f"before it can be tested (policy 7)"] if conflict else []),
            ""]))
    if not cards:
        return {"error": f"No recommendation passed the checks: {rejected}. Fix them and call this tool again."}
    report = "\n".join([
        f"Here are {len(cards)} recommendation{'s' if len(cards) != 1 else ''} to reduce cart abandonment:", "",
        *cards,
        *([f"- {_cell(notes)}"] if notes else []),
        "- Evidence figures are computed in code. They show patterns in Google Merchandise Store data, "
        "not causes.",
        "- The ideas are the AI's. None has been tested, so no improvement is promised.",
        *[f"- Left out: {x}" for x in rejected],
    ])
    global LAST_STRATEGY
    LAST_STRATEGY = report
    return {"report": report}


LAST_STRATEGY = None   # most recent recommendations, saved to data/latest_recommendations.md


def get_checkout(cart_id):
    c = BY_ID.get(str(cart_id))
    if not c:
        return {"error": f"No cart with id {cart_id}"}
    return {**safe_view(c), "store_average_cart_value": AVG_CART}


def get_review_rows(cart_ids):
    """One row per cart, plus exact totals. Facts only."""
    rows, missing = [], []
    for cid in cart_ids:
        c = BY_ID.get(str(cid))
        if c:
            rows.append(safe_view(c))
        else:
            missing.append(cid)
    return {
        "rows": rows,
        "cart_count": len(rows),
        "total_value_of_these_carts": round(sum(r["cart_value"] for r in rows), 2),
        "not_found": missing,
    }


_POLICY_CACHE = {}


def get_store_policies():
    """Read policies.md. Re-read only when the file changes, so edits apply without a restart."""
    if not os.path.exists(POLICIES):
        return {"policies": "No policy file found. Policy information is unavailable."}
    stamp = os.path.getmtime(POLICIES)
    if _POLICY_CACHE.get("stamp") != stamp:
        with open(POLICIES, encoding="utf-8") as f:
            _POLICY_CACHE.update(stamp=stamp, text=f.read())
    return {"policies": _POLICY_CACHE["text"]}


def _policy_numbers():
    """Read the numbers the code needs from prompts/policies.md. '?' means unknown (None)."""
    return _parse_policies(get_store_policies()["policies"])


@functools.lru_cache(maxsize=8)
def _parse_policies(text):

    def find(label):
        for line in text.splitlines():
            line = line.replace("$", "")
            if line.strip("- ").lower().startswith(label.lower() + ":"):   # exact label only
                value = line.split(":", 1)[-1]
                m = re.search(r"\d+(?:\.\d+)?", value)
                return None if ("?" in value.split("(")[0] or not m) else float(m.group())
        return None

    margin = find("Estimated gross profit margin")
    return {
        "product_cost_pct": None if margin is None else 100 - margin,
        "margin_pct": margin,
        "email_cost": find("Cost to send one recovery email"),
        "free_shipping_cost": find("Estimated free shipping cost"),
        "max_discount_pct": find("Maximum authorized recovery discount"),
        "incentive_cap_pct": find("Incentive cap as % of estimated gross profit"),
        "eligibility_hours": find("Recovery communication may begin after hours of inactivity"),
        "max_messages": find("Maximum recovery communications per cart"),
        "close_day": find("Communication window in days"),
        "second_reminder_day": None,      # no fixed schedule any more: the agent picks the days (policy 2)
        "evaluation_day": find("Evaluate each cart this many days after it was left"),
        "budget": find("Default simulated incentive budget"),
        "often_returns_multiple": find("A segment often returns on its own when its rate is at least this many times the overall rate"),
        "rates": {a: find(a) for a in ACTIONS},
    }


# ---------- Incentives (policies 3 and 5) ----------
INCENTIVES = {"Free shipping", "5% discount"}
INCENTIVE_CHOICES = ["none", "free shipping", "5% discount", "other"]
_INCENTIVE_NAME = {"free shipping": "Free shipping", "5% discount": "5% discount"}


def _incentive_cost(c, action, pol):
    if action == "Free shipping":
        return pol["free_shipping_cost"]
    if action == "5% discount":
        return None if pol["max_discount_pct"] is None else round(c["cart_value"] * pol["max_discount_pct"] / 100, 2)
    return 0.0


def incentive_problem(c, action, pol=None):
    """Why an authorized incentive cannot be used on this cart in a later message. None means it can."""
    pol = pol or _policy_numbers()
    if action == "5% discount" and c.get("previous_orders", 0) == 0:
        return "Policy 3: the 5% discount is only for returning customers"
    cost = _incentive_cost(c, action, pol)
    _, cap = incentive_cap(c)
    if cost is None or cap is None:
        return "Policy 5: the incentive cost or cap is missing in policies.md"
    if cost > cap + 1e-9:
        return (f"Policy 5: {action.lower()} costs ${cost:,.2f}, above the incentive cap of ${cap:,.2f} "
                f"({pol['incentive_cap_pct']:g}% of estimated gross profit)")
    return None


def incentive_options(c):
    """Authorized incentives this cart could get in a second message, cheapest first, with costs."""
    pol = _policy_numbers()
    out = [(_incentive_cost(c, a, pol), a) for a in sorted(INCENTIVES) if incentive_problem(c, a, pol) is None]
    return sorted(out)


# ---------- Checking a strategy against the mandatory limits ----------
HUMAN_REVIEW_REASONS = ["missing information", "policy conflict", "significant uncertainty", "exceeds authority"]
ESCALATION_REASONS = HUMAN_REVIEW_REASONS          # kept for older imports
HIGH_VALUE_ONLY_RE = re.compile(
    r"\W*((it is|it's|this is) )?(a )?(very )?(large|big|high[- ]value|expensive|valuable)"
    r"( cart| order| basket)?( value)?\W*", re.I)


def _missing_inputs(c):
    """Policy 7: critical inputs this cart needs that are missing or unusable."""
    pol = _policy_numbers()
    gaps = []
    if not c["cart_value"] or c["cart_value"] <= 0:
        gaps.append("cart value is $0 or negative")
    for key, label in [("margin_pct", "gross profit margin"), ("max_discount_pct", "discount size"),
                       ("free_shipping_cost", "free-shipping cost"), ("incentive_cap_pct", "incentive cap")]:
        if pol[key] is None:
            gaps.append(f"{label} is missing in policies.md")
    return gaps


def _norm_incentive(text):
    t = re.sub(r"\s+", " ", (text or "none").strip().lower())
    if t in ("", "none", "no", "no incentive", "nothing", "n/a"):
        return "none"
    pcts = {float(x) for x in re.findall(r"(\d+(?:\.\d+)?)\s*(?:%|percent)", t)}
    if re.search(r"free[- ]?shipping|shipping (?:is )?free", t) and not pcts:
        return "free shipping"
    if pcts == {5.0} or (not pcts and re.fullmatch(r"(the )?(recovery |policy )?discount( code| offer)?", t)):
        return "5% discount"
    return "other"


def _day(value):
    """A message day as a number. Text such as '2' or 'Day 2' is accepted; anything else is None."""
    if isinstance(value, bool):
        return None
    if isinstance(value, (int, float)):
        return float(value)
    m = re.fullmatch(r"\s*(?:day\s*)?(\d+(?:\.\d+)?)\s*", str(value or ""), re.I)
    return float(m.group(1)) if m else None


def check_messages(c, messages, pol=None):
    """Policies 2, 3 and 5 for a planned set of messages. Returns (kept, rejected, proposals).
    A message that breaks timing, consent or the message limit is dropped. A message that is fine but
    carries an incentive it may not have keeps the message and turns the incentive into a proposal."""
    pol = pol or _policy_numbers()
    start, close, most = _window(pol)
    today = evaluation_day(c)
    kept, rejected, proposals = [], [], []
    plan = sorted((m for m in (messages or []) if isinstance(m, dict)),
                  key=lambda m: _day(m.get("day")) if _day(m.get("day")) is not None else 99)
    spent = 0.0
    _, cap = incentive_cap(c)
    for m in plan:
        day = _day(m.get("day"))
        if day is not None and day.is_integer():
            day = int(day)
        inc = _norm_incentive(m.get("incentive"))
        detail = (m.get("incentive_detail") or m.get("incentive") or "").strip()
        msg = {"day": day, "purpose": (m.get("purpose") or "").strip(), "incentive": "none", "incentive_cost": 0.0}
        if not isinstance(day, (int, float)):
            rejected.append(f"message with no day: a day number is needed (policy 2)")
            continue
        if c["marketing_state"] != "SUBSCRIBED":
            rejected.append(f"Day {day:g} message: contact eligibility not verified (no email consent, policy 2)")
            continue
        if day < start:
            rejected.append(f"Day {day:g} message: communication may begin only after "
                            f"{pol['eligibility_hours'] or 24:g} hours of inactivity (policy 2)")
            continue
        if day >= close:
            rejected.append(f"Day {day:g} message: the {close:g}-day communication window has ended (policy 2)")
            continue
        if day < today:
            rejected.append(f"Day {day:g} message: the cart is judged on Day {today:g}, so this day has passed")
            continue
        if any(k["day"] == day for k in kept):
            rejected.append(f"Day {day:g} message: a message is already planned that day")
            continue
        if len(kept) >= most:
            rejected.append(f"Day {day:g} message: at most {most} recovery messages per cart (policy 2)")
            continue
        if inc != "none":
            name = _INCENTIVE_NAME.get(inc)
            if not kept:
                proposals.append(f"{detail or inc} in the first message: the first recovery message must not "
                                 f"include a financial incentive (policy 5). Message kept without it")
            elif name is None:
                proposals.append(f"'{detail}' is not an authorized incentive (policy 5: free shipping, or the "
                                 f"5% discount for returning customers). Needs a policy change")
            else:
                why = incentive_problem(c, name, pol)
                cost = _incentive_cost(c, name, pol) or 0.0
                if not why and cap is not None and spent + cost > cap + 1e-9:
                    why = (f"Policy 5: incentives on this cart would total ${spent + cost:,.2f}, above the "
                           f"${cap:,.2f} cap")
                if why:
                    proposals.append(f"{name} on Day {day:g}: {why}. Needs management approval")
                else:
                    msg.update(incentive=name, incentive_cost=round(cost, 2))
                    spent += cost
        kept.append(msg)
    return kept, rejected, proposals


def _plan_summary(kept):
    if not kept:
        return "No contact"
    parts = [f"Day {m['day']:g} message" + (f" with {m['incentive'].lower()}" if m["incentive"] != "none" else "")
             for m in kept]
    return "; ".join(parts)


def _category(kept, review):
    if review:
        return "Human review"
    if not kept:
        return "No contact"
    incs = {m["incentive"] for m in kept} - {"none"}
    if "5% discount" in incs:
        return "Message + 5% discount"
    if "Free shipping" in incs:
        return "Message + free shipping"
    return "Message, no incentive"


ACTION_CATEGORIES = ["No contact", "Message, no incentive", "Message + free shipping",
                     "Message + 5% discount", "Human review"]


def _review_problem(c, kind, reason, proposals):
    """Policy 7: human review only for the four reasons, stated, and never for high value alone."""
    if kind not in HUMAN_REVIEW_REASONS:
        return "Policy 7: human review must name one of: " + ", ".join(HUMAN_REVIEW_REASONS)
    if not (reason or "").strip():
        return f"Policy 7: a request for human review ({kind}) must say exactly what the problem is"
    if HIGH_VALUE_ONLY_RE.fullmatch(reason or ""):
        return "Policy 1 and 7: high cart value alone is not a reason for human review"
    if kind == "missing information" and not _missing_inputs(c):
        return ("Policy 7: no critical input is missing for this cart (unknown purchase rates do not stop a "
                "compliant decision)")
    if kind == "exceeds authority" and not proposals:
        return "Policy 7: nothing in this strategy exceeds the agent's authority"
    return None


def check_strategy(cart_id, messages=None, human_review_reason_type=None, human_review_reason=""):
    """Validate step: check a planned strategy against the mandatory limits before submitting it.
    Returns what would be kept, dropped or turned into a proposal, and the costs. Python only."""
    c = BY_ID.get(str(cart_id))
    if not c:
        return {"error": f"No cart with id {cart_id}"}
    kept, rejected, proposals = check_messages(c, messages)
    review_issue = (_review_problem(c, human_review_reason_type, human_review_reason, proposals)
                    if human_review_reason_type else None)
    fin = _financials(c, kept)
    return {"cart_id": c["cart_id"], "evaluation_day": evaluation_day(c),
            "contact_stage": contact_stage(evaluation_day(c)),
            "messages_kept": kept, "messages_dropped": rejected, "turned_into_proposals": proposals,
            "human_review": ("refused: " + review_issue) if review_issue else
            ("accepted" if human_review_reason_type else "not requested"),
            "plan_after_checks": _plan_summary(kept), **fin,
            "authorized_incentives_for_a_second_message": [
                {"incentive": a, "cost_if_recovered": cost} for cost, a in incentive_options(c)]}


def _financials(c, kept):
    """Policy 5: costs and profit of the plan, computed from policies.md."""
    pol = _policy_numbers()
    gross, cap = incentive_cap(c)
    incentive = round(sum(m["incentive_cost"] for m in kept), 2)
    email = (pol["email_cost"] or 0.0) * len(kept)
    action = ("No action" if not kept else
              next((m["incentive"] for m in kept if m["incentive"] != "none"), "Reminder email"))
    rate = pol["rates"].get(action)
    known = pol["margin_pct"] is not None
    return {
        "estimated_gross_profit": gross,
        "incentive_cap": cap,
        "incentive_cost_if_recovered": incentive,
        "message_cost": round(email, 2),
        "profit_if_recovered": round(gross - incentive - email, 2) if known else None,
        "expected_profit": (round(rate / 100 * (gross - incentive) - email, 2) if rate is not None and known
                            else None),
        "purchase_rate": f"{rate:g}%" if rate is not None else "unknown (not measured yet)",
    }


def _text_offer_problem(text):
    """Offers named in the strategy text that are not authorized (for example a 10% coupon)."""
    return _policy_conflict(text or "")


def _unique_join(parts):
    """Join '; '-separated pieces once each, so re-checking a saved record does not repeat text."""
    seen, out = set(), []
    for part in parts:
        for piece in (part or "").split("; "):
            piece = piece.strip()
            if piece and piece.lower() != "none" and piece.lower() not in seen:
                seen.add(piece.lower())
                out.append(piece)
    return "; ".join(out)


OFFER_WORDS = [("free shipping", re.compile(r"free[- ]?shipping", re.I), "Free shipping"),
               ("a discount", re.compile(r"discount|\d+\s*%\s*off|coupon|promo code", re.I), "5% discount")]
NEGATED_RE = re.compile(r"\b(no|without|not|never|avoid|skip|hold off on|instead of)\b[^.;]{0,40}$", re.I)


def _text_mismatch(text, kept, proposals):
    """Policy 6: the strategy must not promise an offer that no kept message carries."""
    out = []
    sent = {m["incentive"] for m in kept}
    for label, pattern, incentive in OFFER_WORDS:
        for m in pattern.finditer(text or ""):
            if NEGATED_RE.search(text[max(0, m.start() - 60):m.start()]):
                continue                                         # "no discount", "without free shipping"
            if incentive not in sent and not any(label.split()[-1] in p.lower() for p in proposals):
                out.append(f"Policy 6: the strategy mentions {label}, but no message in the plan carries it, "
                           f"so it will not be offered")
            break
    return out


def evaluate_decision(j):
    """Policies 1 to 7 for one AI decision. Pure: returns the decision record, writes nothing."""
    cid = str(j.get("cart_id"))
    c = BY_ID[cid]
    v = safe_view(c)
    kept, rejected, proposals = check_messages(c, j.get("messages"))
    mismatch = _text_mismatch(j.get("strategy", ""), kept, proposals)
    proposals += [p for p in (j.get("proposals_for_management") or []) if isinstance(p, str) and p.strip()]
    text_issue = _text_offer_problem(" ".join(str(j.get(k, "")) for k in ("strategy", "justification")))
    if text_issue and not any("not an authorized incentive" in p for p in proposals):
        proposals.append(f"Strategy text {text_issue}. Not carried out; needs management approval (policy 7)")

    review_kind = j.get("human_review_reason_type")
    review_reason = j.get("human_review_reason", "")
    review_issue = _review_problem(c, review_kind, review_reason, proposals) if review_kind else None
    review = bool(review_kind) and review_issue is None

    priority = j.get("priority") if j.get("priority") in ("High", "Medium", "Low") else "Not given"
    compliance = []
    if HIGH_VALUE_ONLY_RE.fullmatch(j.get("priority_reason", "") or ""):
        compliance.append("Policy 1: ADJUST priority must weigh the whole opportunity, not cart value alone")
    else:
        compliance.append(f"Policy 1: OK priority {priority}; "
                          f"{'high value' if v['high_value'] else 'regular value'} (priority input only)")
    compliance.append("Policy 2: " + ("ADJUSTED " + "; ".join(rejected) if rejected else
                                      f"OK {len(kept)} message(s) inside the window, consent "
                                      f"{'simulated' if v['email_subscribed'] else 'missing'}"))
    inc_props = [p for p in proposals if "incentive" in p.lower() or "discount" in p.lower()
                 or "shipping" in p.lower() or "offer" in p.lower()]
    compliance.append("Policy 3: " + (
        "OK 5% discount used for a returning customer" if any(m["incentive"] == "5% discount" for m in kept)
        else "OK no restricted discount used"))
    compliance.append("Policy 4: OK intent score and checkout signals computed in code; no cause claimed")
    compliance.append("Policy 5: " + ("ADJUSTED " + "; ".join(inc_props) if inc_props else
                                      "OK no incentive in the first message; incentives within the cap"))
    alts_given = [x for x in (j.get("alternatives") or []) if x]
    missing_fields = [name for name, key in [("objective", "objective"), ("opportunity", "opportunity"),
                                             ("strategy", "strategy"), ("justification", "justification"),
                                             ("uncertainties", "uncertainties"), ("follow-up", "follow_up")]
                      if not str(j.get(key) or "").strip()]
    if len(alts_given) < 2:
        missing_fields.append("at least two alternatives")
    compliance.append("Policy 6: " + ("ADJUST " + "; ".join(mismatch) if mismatch else
                                      f"ADJUST the AI left out: {', '.join(missing_fields)}" if missing_fields else
                                      "OK decision record complete with evidence, costs and alternatives"))
    gaps = _missing_inputs(c)
    if gaps and not review:
        compliance.append(f"Policy 7: ADJUST critical information is missing ({'; '.join(gaps)}): "
                          "request human review (missing information) before acting on this cart")
    else:
        compliance.append("Policy 7: " + (f"ADJUSTED human review refused: {review_issue}" if review_issue else
                                      f"OK human review requested ({review_kind})" if review else
                                          "OK decided without human review")
                          + ("; proposals sent to management" if proposals else ""))

    fin = _financials(c, kept)
    confidence = j.get("confidence") if j.get("confidence") in ("Low", "Medium", "High") else "Low"
    if confidence == "High" and fin["expected_profit"] is None:
        confidence = "Medium"   # cannot be High while purchase rates are not measured (policy 5)

    approvals = []
    if kept:
        approvals.append("Owner approval before any message is sent")
    if fin["incentive_cost_if_recovered"]:
        approvals.append(f"Owner approval for the incentive (${fin['incentive_cost_if_recovered']:,.2f} if recovered)")
    if review:
        approvals.append("Human review of the case before any action")
    elif _missing_inputs(c):
        approvals.append("Human review recommended: critical information is missing")
    if proposals:
        approvals.append("Management decision on the proposals")
    feasibility = ("Prepared only: the agent cannot send emails or create offers, so the store's email tool is "
                   "needed once approved" if kept else "Nothing to send")
    if proposals:
        feasibility += "; proposals need new authorization or a policy change"
    _, close, _ = _window()
    follow = (j.get("follow_up") or "").strip()
    days = ", ".join("Day %g" % m["day"] for m in kept)
    stop = (f"Stop if the shopper buys, opts out, or on Day {close:g}"
            + (f"; re-evaluate after each message ({days})" if kept else
               f"; re-evaluate before Day {close:g} if new behavior appears"))
    nr = v["natural_return_within_7_days"]
    evidence = (f"${c['cart_value']:,.2f} cart, {v['item_count']} products; "
                f"{'reached checkout' if v['reached_checkout'] else 'left before checkout'}; "
                f"{'returning customer' if v['returning_customer'] else 'first-time buyer'}; "
                f"intent {v['intent_score']} ({v['intent_band']}: {', '.join(v['intent_signals']) or 'no signals'}); "
                f"similar carts bought on their own within 7 days: {nr['customer_type']}, {nr['checkout_stage']}"
                + ("; often returns on its own" if nr["often_returns_on_its_own"] else "")
                + f"; judged on Day {v['evaluation_day']} ({v['contact_stage']})")
    alts = j.get("alternatives") or []
    alt_txt = " | ".join(f"{a.get('strategy', '')}: {a.get('why_rejected', '')}" if isinstance(a, dict) else str(a)
                         for a in alts) or "None given by the AI"
    missing = "; ".join(x for x in [(j.get("additional_info_needed") or "").strip(), *_missing_inputs(c)] if x)
    return {
        "cart": c, "view": v, "kept": kept, "dropped": rejected, "proposals": proposals,
        "review": review, "review_issue": review_issue, "fin": fin,
        "record": {
            "cart_id": cid, "recovery_priority": priority,
            "priority_reason": (j.get("priority_reason") or "").strip(),
            "ai_risk": j.get("risk", ""), "risk_reason": (j.get("risk_reason") or "").strip(),
            "evidence": evidence,
            "business_opportunity": (j.get("opportunity") or "").strip() or "Not stated by the AI",
            "business_objective": (j.get("objective") or "").strip() or "Not stated by the AI",
            "recommended_strategy": (j.get("strategy") or "").strip() or "Not stated by the AI",
            "justification": (j.get("justification") or "").strip() or "Not stated by the AI",
            "plan_after_policy_checks": _plan_summary(kept) + (" + human review" if review else ""),
            "action_category": _category(kept, review),
            "changed_by_policy": bool(rejected or proposals or review_issue or mismatch),
            "policy_changes": " | ".join(rejected + mismatch
                                         + ([f"human review refused: {review_issue}"] if review_issue else [])),
            "proposals_for_management": " | ".join(proposals),
            "human_review": (f"{review_kind}: {review_reason}" if review else "Not requested"
                             if not review_kind else "Refused"),
            "alternatives_considered": alt_txt,
            "policy_compliance": " | ".join(compliance),
            "uncertainties_and_assumptions": _unique_join([
                j.get("uncertainties"),
                "purchase rates not measured" if fin["expected_profit"] is None else "",
                "email consent simulated" if v["consent_is_simulated"] else "",
                "no message history in the data", "margin and shipping cost are simulation assumptions"]),
            "additional_info_needed": _unique_join([missing]) or "None",
            "operational_feasibility": feasibility,
            "approval_requirements": "; ".join(approvals) or "None (no action proposed)",
            "follow_up_and_monitoring": _unique_join([follow, stop]),
            "confidence": confidence,
        },
    }


def plan_incentive_budget(budget=None, max_carts=20):
    """Policy 5 demonstration: spend a fixed incentive budget on second messages.
    Ranks carts that could get an authorized incentive by intent score, then value; cheapest incentive first."""
    pol = _policy_numbers()
    budget = float(budget if budget is not None else (pol["budget"] or 50))
    options = []
    for c in CHECKOUTS:
        if c["marketing_state"] != "SUBSCRIBED" or contact_stage(evaluation_day(c)) != "contact window open":
            continue
        opts = incentive_options(c)
        if opts:
            cost, action = opts[0]
            score, band, _ = intent(c)
            options.append((score, c["cart_value"], c["cart_id"], action, cost, band))
    options.sort(key=lambda o: (-o[0], -o[1], o[2]))
    chosen, spent = [], 0.0
    for score, value, cid, action, cost, band in options:
        if spent + cost <= budget and len(chosen) < max_carts:
            chosen.append({"cart_id": cid, "cart_value": value, "intent_score": score, "intent_band": band,
                           "incentive": action, "incentive_cost": cost})
            spent += cost
    return {"budget": budget, "spent_if_all_recovered": round(spent, 2), "carts_eligible_for_an_incentive": len(options),
            "carts_chosen": len(chosen), "plan": chosen,
            "note": ("Incentives go in a second message only (policy 5). Heuristic ranking by intent score, then "
                     "value. The cost is only paid if the cart is recovered. Without measured response rates this "
                     "is not profit-maximizing.")}


def record_recommendation(cart_id, recommended_action, reason, confidence, expected_profit=None):
    """Append one line to the decision log data/recommendations.csv."""
    os.makedirs(DATA_DIR, exist_ok=True)
    path = os.path.join(DATA_DIR, "recommendations.csv")
    new_file = not os.path.exists(path)
    with open(path, "a", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        if new_file:
            w.writerow(["timestamp", "cart_id", "recommended_action", "reason",
                        "confidence", "expected_profit", "status"])
        w.writerow([datetime.now(timezone.utc).isoformat(), cart_id, recommended_action,
                    reason, confidence, expected_profit, "Requires Human Approval"])
    return {"saved": True, "status": "Requires Human Approval"}


# ---------- Decision records (policy 6, section 7 of the instructions) ----------
EXPORT_COLUMNS = [
    "exported_at", "cart_id", "recovery_priority", "priority_reason",
    "session_date", "days_since_abandoned_in_data", "evaluation_day", "contact_stage",
    "cart_value", "item_count", "high_value", "reached_checkout", "returning_customer", "previous_orders",
    "device", "traffic_source", "traffic_medium", "pageviews", "time_on_site_seconds", "visit_number",
    "intent_score", "intent_band", "natural_return_pct_customer_type", "often_returns_on_its_own",
    "ai_risk", "risk_reason", "evidence", "business_opportunity", "business_objective",
    "recommended_strategy", "justification", "plan_after_policy_checks", "action_category",
    "message_days", "incentive_type", "estimated_incentive_cost", "incentive_cap", "estimated_gross_profit",
    "message_cost", "profit_if_recovered", "expected_profit",
    "changed_by_policy", "policy_changes", "proposals_for_management", "human_review",
    "alternatives_considered", "policy_compliance", "uncertainties_and_assumptions", "confidence",
    "additional_info_needed", "operational_feasibility", "approval_requirements", "follow_up_and_monitoring",
    "status",
]
EXPORT_PATH_NAME = "recommendations_export.csv"


def export_row(ev, stamp=None):
    """One CSV row from evaluate_decision(): cart details, the strategy, costs and the explanation."""
    c, v, fin, rec = ev["cart"], ev["view"], ev["fin"], ev["record"]
    incs = [m["incentive"] for m in ev["kept"] if m["incentive"] != "none"]
    return {
        "exported_at": stamp or datetime.now(timezone.utc).isoformat(timespec="seconds"),
        **{k: rec[k] for k in ("cart_id", "recovery_priority", "priority_reason")},
        "session_date": v["session_date"], "days_since_abandoned_in_data": v["days_since_abandoned"],
        "evaluation_day": v["evaluation_day"], "contact_stage": v["contact_stage"],
        "cart_value": round(c["cart_value"], 2), "item_count": v["item_count"], "high_value": v["high_value"],
        "reached_checkout": v["reached_checkout"], "returning_customer": v["returning_customer"],
        "previous_orders": v["previous_orders"], "device": v["device"], "traffic_source": v["traffic_source"],
        "traffic_medium": v["traffic_medium"], "pageviews": v["pageviews"],
        "time_on_site_seconds": v["time_on_site_seconds"], "visit_number": v["visit_number"],
        "intent_score": v["intent_score"], "intent_band": v["intent_band"],
        "natural_return_pct_customer_type": v["natural_return_within_7_days"]["customer_type"].split(": ")[-1],
        "often_returns_on_its_own": v["natural_return_within_7_days"]["often_returns_on_its_own"],
        **{k: rec[k] for k in ("ai_risk", "risk_reason", "evidence", "business_opportunity", "business_objective",
                               "recommended_strategy", "justification", "plan_after_policy_checks",
                               "action_category")},
        "message_days": ", ".join(f"Day {m['day']:g}" for m in ev["kept"]) or "none",
        "incentive_type": ", ".join(incs) or "none",
        "estimated_incentive_cost": fin["incentive_cost_if_recovered"], "incentive_cap": fin["incentive_cap"],
        "estimated_gross_profit": fin["estimated_gross_profit"], "message_cost": fin["message_cost"],
        "profit_if_recovered": fin["profit_if_recovered"],
        "expected_profit": fin["expected_profit"] if fin["expected_profit"] is not None
        else "unknown (purchase rate not measured)",
        **{k: rec[k] for k in ("changed_by_policy", "policy_changes", "proposals_for_management", "human_review",
                               "alternatives_considered", "policy_compliance", "uncertainties_and_assumptions",
                               "confidence", "additional_info_needed", "operational_feasibility",
                               "approval_requirements", "follow_up_and_monitoring")},
        "status": "Requires Human Approval",
    }


def write_export(rows, path=None, append=True):
    """Write decision records to data/recommendations_export.csv (Excel-friendly UTF-8)."""
    path = path or os.path.join(DATA_DIR, EXPORT_PATH_NAME)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    if append and os.path.exists(path):
        with open(path, encoding="utf-8-sig") as f:
            header = next(csv.reader(f), [])
        if header != EXPORT_COLUMNS:      # written by an older version: keep it aside, start a new file
            os.replace(path, path[:-4] + "_old_format.csv")
    new_file = not append or not os.path.exists(path)
    with open(path, "w" if not append else "a", newline="", encoding="utf-8-sig" if new_file else "utf-8") as f:
        w = csv.DictWriter(f, fieldnames=EXPORT_COLUMNS)
        if new_file:
            w.writeheader()
        w.writerows(rows)
    return path


LAST_EXPORT_ROWS = []
LAST_DECISIONS = []


def _cell(x):
    return str(x).replace("|", "/").replace("\n", " ")


REQUIRED_FIELDS = ["priority", "priority_reason", "risk", "risk_reason", "opportunity", "objective", "strategy",
                   "justification", "uncertainties", "follow_up"]
STRICT_RECORDS = False      # True while run_agent answers one question: incomplete records go back once, and
                            # a cart already decided in this answer is not recorded twice
_SENT_BACK = set()


def _incomplete(j):
    gaps = [f for f in REQUIRED_FIELDS if not str(j.get(f) or "").strip()]
    if len([x for x in (j.get("alternatives") or []) if x]) < 2:
        gaps.append("alternatives (at least two)")
    if not isinstance(j.get("messages"), list):
        gaps.append("messages (use [] for no contact)")
    return gaps


def submit_review(carts, notes=""):
    """Finish a review: the AI gives its own strategy per cart; Python checks it against the mandatory
    policies, adds the facts and costs, records the decision and builds the report."""
    global LAST_REVIEW, LAST_EXPORT_ROWS, LAST_DECISIONS
    if STRICT_RECORDS:   # policy 6: send an incomplete record back once, before anything is saved
        todo = {str(j.get("cart_id")): _incomplete(j) for j in carts if str(j.get("cart_id")) in BY_ID}
        todo = {k: v for k, v in todo.items() if v and k not in _SENT_BACK}
        if todo:
            _SENT_BACK.update(todo)
            return {"error": "Policy 6: these decision records are incomplete. Nothing was saved. Call submit_review "
                             "again with ALL the carts and every field filled in: "
                             + "; ".join(f"{k}: {', '.join(v)}" for k, v in todo.items())}
    already = {e["cart"]["cart_id"] for e in LAST_DECISIONS} if STRICT_RECORDS else set()   # only within one answer
    evs, skipped, repeated, seen = [], [], [], set()
    for j in carts:
        cid = str(j.get("cart_id"))
        if cid not in BY_ID or cid in seen:
            skipped.append(cid)
            continue
        seen.add(cid)
        if cid in already:
            repeated.append(cid)     # one decision per cart per answer: the first one stands
            continue
        evs.append(evaluate_decision(j))
    if not evs:
        if repeated:
            return {"report": f"Already decided earlier in this answer, so not recorded again: {', '.join(repeated)}."}
        return {"error": f"No valid cart IDs: {skipped}. Use IDs returned by the tools."}

    export_rows, counts = [], {}
    total = profit = incentive_total = 0.0
    for ev in evs:
        rec, fin = ev["record"], ev["fin"]
        record_recommendation(rec["cart_id"], rec["action_category"], rec["recommended_strategy"], rec["confidence"],
                              fin["expected_profit"])
        export_rows.append(export_row(ev))
        counts[rec["action_category"]] = counts.get(rec["action_category"], 0) + 1
        total += ev["cart"]["cart_value"]
        incentive_total += fin["incentive_cost_if_recovered"]
        if ev["kept"] and fin["profit_if_recovered"] is not None:
            profit += fin["profit_if_recovered"]

    order = {"High": 0, "Medium": 1, "Low": 2}
    evs.sort(key=lambda e: (order.get(e["record"]["recovery_priority"], 3), -e["cart"]["cart_value"]))
    lines = [f"Here are the decision records for your {len(evs)} abandoned cart{'s' if len(evs) != 1 else ''}:", ""]
    for n, ev in enumerate(evs, 1):
        r, fin = ev["record"], ev["fin"]
        cost_txt = (f"incentive ${fin['incentive_cost_if_recovered']:,.2f} if recovered (cap "
                    f"${fin['incentive_cap'] or 0:,.2f}); profit if recovered "
                    + (f"${fin['profit_if_recovered']:,.2f}" if fin["profit_if_recovered"] is not None else "unknown")
                    + "; expected profit " + (f"${fin['expected_profit']:,.2f}" if fin["expected_profit"] is not None
                                              else "unknown (purchase rates not measured)"))
        lines += [
            f"{n}. **Cart {r['cart_id']}** · priority **{r['recovery_priority']}** · risk {r['ai_risk']}  ",
            f"   - **Evidence:** {_cell(r['evidence'])}  ",
            f"   - **Opportunity:** {_cell(r['business_opportunity'])} · **Objective:** {_cell(r['business_objective'])}  ",
            f"   - **Strategy:** {_cell(r['recommended_strategy'])}  ",
            f"   - **Plan after policy checks:** {_cell(r['plan_after_policy_checks'])}  ",
            *([f"   - **Changed by policy:** {_cell(r['policy_changes'])}  "] if r["policy_changes"] else []),
            *([f"   - **Proposal for management:** {_cell(r['proposals_for_management'])}  "]
              if r["proposals_for_management"] else []),
            f"   - **Why:** {_cell(r['justification'])}  ",
            f"   - **Financial impact:** {cost_txt}  ",
            f"   - **Alternatives considered:** {_cell(r['alternatives_considered'])}  ",
            f"   - **Policy compliance:** {_cell(r['policy_compliance'])}  ",
            f"   - **Uncertainty:** {_cell(r['uncertainties_and_assumptions'])} · **Confidence:** {r['confidence']}  ",
            f"   - **Approval needed:** {_cell(r['approval_requirements'])}  ",
            f"   - **Follow-up:** {_cell(r['follow_up_and_monitoring'])}",
            ""]
    lines += ["### Summary",
              *[f"- **{a}:** {n} cart{'s' if n != 1 else ''}" for a, n in counts.items()],
              f"- **Total value of these carts:** ${total:,.2f}",
              f"- **Profit if the carts with a message are recovered:** ${profit:,.2f}",
              f"- **Incentive cost if all are recovered:** ${incentive_total:,.2f}",
              *([f"- {_cell(notes)}"] if notes else []),
              *([f"- Skipped unknown or repeated IDs: {skipped}"] if skipped else []),
              *([f"- Already decided earlier in this answer, not recorded again: {', '.join(repeated)}"]
                if repeated else []),
              "- Every decision requires your approval. Records saved to data/recommendations_export.csv"]
    report = "\n".join(lines)
    # The AI may submit carts in several submit_review calls for one question: keep them all.
    LAST_EXPORT_ROWS = LAST_EXPORT_ROWS + export_rows
    LAST_DECISIONS = LAST_DECISIONS + evs
    write_export(export_rows)
    LAST_REVIEW = f"{LAST_REVIEW}\n\n---\n\n{report}" if LAST_REVIEW else report
    return {"report": report}


LAST_REVIEW = None   # list + full table of the most recent review, saved to data/latest_review.md


FUNCTIONS = {
    "list_abandoned_checkouts": list_abandoned_checkouts,
    "get_checkout": get_checkout,
    "summarize_all_carts": summarize_all_carts,
    "get_review_rows": get_review_rows,
    "compare_datasets": compare_datasets,
    "analyze_abandonment": analyze_abandonment,
    "submit_recommendations": submit_recommendations,
    "get_store_policies": get_store_policies,
    "check_strategy": check_strategy,
    "plan_incentive_budget": plan_incentive_budget,
    "submit_review": submit_review,
}

MESSAGE_SCHEMA = {"type": "object", "properties": {
    "day": {"type": "number", "description": "Days after the cart was left when the message goes out"},
    "purpose": {"type": "string", "description": "What the message does, in a few words"},
    "incentive": {"type": "string", "enum": INCENTIVE_CHOICES,
                  "description": "none, free shipping, 5% discount, or other (describe it in incentive_detail)"},
    "incentive_detail": {"type": "string", "description": "Only for 'other': the incentive you have in mind"}},
    "required": ["day", "purpose", "incentive"]}

TOOLS = [
    {"type": "function", "function": {
        "name": "list_abandoned_checkouts",
        "description": "List open abandoned carts: value, high-value flag, communication window, purchase-intent score, checkout stage, purchase history, incentive cap and natural return rates. No personal data.",
        "parameters": {"type": "object", "properties": {
            "limit": {"type": "integer", "description": "Max carts to return"},
            "min_value": {"type": "number", "description": "Only carts worth at least this much"},
            "max_days_old": {"type": "number", "description": "Only carts within this many days of the end of the data"},
            "reached_checkout_only": {"type": "boolean", "description": "Only carts that reached checkout"},
            "returning_only": {"type": "boolean", "description": "Only returning customers"},
            "high_value_only": {"type": "boolean", "description": "Only high-value carts (top 10%)"},
            "sort_by": {"type": "string", "enum": ["newest", "value", "intent"]}}}}},
    {"type": "function", "function": {
        "name": "summarize_all_carts",
        "description": "Counts and dollar totals across ALL open carts, grouped by age, checkout stage, device, customer type, cart value, intent band and priority, plus natural return rates by segment.",
        "parameters": {"type": "object", "properties": {}}}},
    {"type": "function", "function": {
        "name": "compare_datasets",
        "description": "Abandonment, checkout and device rates, and how often shoppers came back on their own, for 2016-17 and 2020-21. No dollar figures for 2020-21.",
        "parameters": {"type": "object", "properties": {}}}},
    {"type": "function", "function": {
        "name": "analyze_abandonment",
        "description": "Abandonment across ALL cart sessions, by device, traffic, visit type, customer type, day, checkout stage and, for 2016-17, cart value, products and removals. Call it before giving advice on reducing abandonment.",
        "parameters": {"type": "object", "properties": {}}}},
    {"type": "function", "function": {
        "name": "submit_recommendations",
        "description": ("Finish every answer about reducing abandonment. Give 3 to 5 ideas, most important first. "
                        "Point each one at a group from analyze_abandonment. The code adds the evidence figures, "
                        "checks the store policies and shows the owner the result."),
        "parameters": {"type": "object", "properties": {
            "recommendations": {"type": "array", "items": {"type": "object", "properties": {
                "title": {"type": "string", "description": "A few words"},
                "dataset": {"type": "string", "enum": ["2016-17", "2020-21"]},
                "group": {"type": "string", "description": "Group name exactly as in analyze_abandonment, e.g. device"},
                "segment": {"type": "string", "description": "Value exactly as in analyze_abandonment, e.g. mobile"},
                "recommendation": {"type": "string", "description": "The specific change to make. No numbers about the data"},
                "why_it_may_help": {"type": "string", "description": "One sentence. Say associated, never caused"},
                "how_to_test": {"type": "string", "description": "One sentence: what to compare and what to measure"},
                "effort": {"type": "string", "enum": ["Low", "Medium", "High"]}},
                "required": ["title", "dataset", "group", "segment", "recommendation", "why_it_may_help",
                             "how_to_test", "effort"]}},
            "notes": {"type": "string", "description": "Optional one-line observation"}},
            "required": ["recommendations"]}}},
    {"type": "function", "function": {
        "name": "get_review_rows",
        "description": "For a list of carts: one row per cart and the exact total value of those carts.",
        "parameters": {"type": "object", "properties": {
            "cart_ids": {"type": "array", "items": {"type": "string"}}},
            "required": ["cart_ids"]}}},
    {"type": "function", "function": {
        "name": "get_checkout",
        "description": "Get one abandoned cart.",
        "parameters": {"type": "object", "properties": {
            "cart_id": {"type": "string"}}, "required": ["cart_id"]}}},
    {"type": "function", "function": {
        "name": "get_store_policies",
        "description": "Read the seven core business policies: prioritization, communication limits, segmentation, intent, cost limits, explainability and human oversight.",
        "parameters": {"type": "object", "properties": {}}}},
    {"type": "function", "function": {
        "name": "check_strategy",
        "description": ("Validate step: check a planned set of messages (and an optional human-review request) "
                        "for one cart against the mandatory policies before you submit it. Python returns which "
                        "messages are kept or dropped, which incentives become proposals for management, the "
                        "incentive cost, the cap and the profit if recovered. Never calculate these yourself."),
        "parameters": {"type": "object", "properties": {
            "cart_id": {"type": "string"},
            "messages": {"type": "array", "description": "Planned recovery messages, empty for no contact",
                         "items": MESSAGE_SCHEMA},
            "human_review_reason_type": {"type": "string", "enum": HUMAN_REVIEW_REASONS},
            "human_review_reason": {"type": "string"}},
            "required": ["cart_id"]}}},
    {"type": "function", "function": {
        "name": "plan_incentive_budget",
        "description": ("Policy 5 demonstration: given a total incentive budget, rank carts that could receive an "
                        "authorized incentive in a second message by intent score then value, and pick the "
                        "cheapest for each until the budget is used. Computed in Python."),
        "parameters": {"type": "object", "properties": {
            "budget": {"type": "number", "description": "Total simulated incentive budget in dollars (default from policies.md)"},
            "max_carts": {"type": "integer", "description": "Most carts to include (default 20)"}}}}},
    {"type": "function", "function": {
        "name": "submit_review",
        "description": ("Finish a cart review with one decision record per cart. Write the strategy in your own "
                        "words; it is not limited to a list of actions. The code checks your planned messages "
                        "against the mandatory policies, turns anything beyond them into proposals for "
                        "management, adds the facts, costs and totals, records each decision and shows the owner "
                        "the result."),
        "parameters": {"type": "object", "properties": {
            "carts": {"type": "array", "items": {"type": "object", "properties": {
                "cart_id": {"type": "string"},
                "priority": {"type": "string", "enum": ["High", "Medium", "Low"],
                             "description": "Recovery priority from the whole business opportunity (policy 1)"},
                "priority_reason": {"type": "string", "description": "One sentence. Not cart value alone"},
                "risk": {"type": "string", "enum": ["Low", "Medium", "High"],
                         "description": "Your judgment of the risk of losing the sale for good"},
                "risk_reason": {"type": "string", "description": "One short sentence"},
                "opportunity": {"type": "string", "description": "The business opportunity you see in this cart"},
                "objective": {"type": "string", "description": "The business objective the strategy addresses"},
                "strategy": {"type": "string", "description": "Your recommended strategy, in plain language"},
                "justification": {"type": "string",
                                  "description": "Why, from the evidence. Do not invent reasons for abandonment"},
                "messages": {"type": "array", "items": MESSAGE_SCHEMA,
                             "description": "The customer messages the strategy needs; empty for no contact"},
                "alternatives": {"type": "array", "items": {"type": "object", "properties": {
                    "strategy": {"type": "string"}, "why_rejected": {"type": "string"}},
                    "required": ["strategy", "why_rejected"]},
                    "description": "At least two alternatives you considered and why you rejected them"},
                "proposals_for_management": {"type": "array", "items": {"type": "string"},
                                             "description": "Ideas that need new capability, authorization, a policy change or spending beyond the limits"},
                "human_review_reason_type": {"type": "string", "enum": HUMAN_REVIEW_REASONS,
                                             "description": "Only if human review is truly needed (policy 7)"},
                "human_review_reason": {"type": "string", "description": "Exactly what the problem is"},
                "uncertainties": {"type": "string", "description": "Uncertainties, assumptions and data limits"},
                "additional_info_needed": {"type": "string", "description": "Information that would improve the decision"},
                "follow_up": {"type": "string", "description": "Follow-up, monitoring or re-evaluation"},
                "confidence": {"type": "string", "enum": ["Low", "Medium", "High"]}},
                "required": ["cart_id", "priority", "priority_reason", "risk", "risk_reason", "opportunity",
                             "objective", "strategy", "justification", "messages", "alternatives",
                             "uncertainties", "follow_up", "confidence"]}},
            "notes": {"type": "string", "description": "Optional one-line observation for the summary"}},
            "required": ["carts"]}}},
]


# ---------- Talking to OpenAI ----------
def call_openai(messages, force_tool=None):
    body = {"model": MODEL, "messages": messages, "tools": TOOLS}
    if force_tool:  # make the model call this specific tool next
        body["tool_choice"] = {"type": "function", "function": {"name": force_tool}}
    resp = requests.post(
        OPENAI_URL,
        headers={"Authorization": f"Bearer {OPENAI_API_KEY}", "Content-Type": "application/json"},
        json=body,
        timeout=120,
    )
    if resp.status_code != 200:
        detail = resp.json().get("error", {}).get("message", resp.text) if resp.text else ""
        hints = {
            401: "Check OPENAI_API_KEY in .env.",
            404: f"The model '{MODEL}' was not found. Set OPENAI_MODEL in .env to a model listed on platform.openai.com.",
            429: "Rate limit or no credit. Check Settings -> Billing on platform.openai.com.",
        }
        raise RuntimeError(f"OpenAI error {resp.status_code}: {detail}\n{hints.get(resp.status_code, '')}")
    return resp.json()["choices"][0]["message"]


# ---------- The agent loop ----------
def _looks_like_review_table(text):
    """True if the model wrote a cart table itself instead of calling submit_review."""
    table = "|" in text and "Cart" in text and "---" in text
    card_list = "Cart ID" in text and "Recommendation" in text
    return bool(text) and (table or card_list)


def run_agent(messages, max_steps=25, force_first=None):
    global LAST_REVIEW, LAST_STRATEGY, LAST_EXPORT_ROWS, LAST_DECISIONS
    LAST_REVIEW = LAST_STRATEGY = None          # one question = one combined review
    LAST_EXPORT_ROWS, LAST_DECISIONS = [], []
    global STRICT_RECORDS
    STRICT_RECORDS = True
    _SENT_BACK.clear()
    try:
        return _run_agent_loop(messages, max_steps, force_first)
    finally:
        STRICT_RECORDS = False


def _run_agent_loop(messages, max_steps, force_first=None):
    force = force_first
    for _ in range(max_steps):
        reports = []
        msg = call_openai(messages, force_tool=force)
        force = None
        messages.append({k: v for k, v in msg.items() if v is not None})
        tool_calls = msg.get("tool_calls")
        if not tool_calls:
            text = msg.get("content") or ""
            if _looks_like_review_table(text):
                # Guard: tables are built by Python, never typed by the model.
                print("  [The agent wrote its own table; sending it back to use submit_review]")
                messages.append({"role": "user", "content": (
                    "Do not write the review yourself and do not ask for confirmation. Call submit_review now with your "
                    "judgments (risk, risk_reason, recommendation, reason, confidence) for each of these carts.")})
                force = "submit_review"
                continue
            return text
        for call in tool_calls:
            name = call["function"]["name"]
            try:
                args = json.loads(call["function"].get("arguments") or "{}")
                print(f"  [Agent is using: {name} {args if args else ''}]")
                result = FUNCTIONS[name](**args)
            except Exception as e:
                result = {"error": str(e)}
            messages.append({"role": "tool", "tool_call_id": call["id"],
                             "content": json.dumps(result, default=str)})
            if name in ("submit_review", "submit_recommendations") and isinstance(result, dict) and "report" in result:
                reports.append(result["report"])
        if reports:
            return "\n\n---\n\n".join(reports)   # what Python built is the answer
    return "I stopped after too many steps. Try a narrower request, such as one cart at a time."


def save_review(question, answer):
    """Save the latest answer as a formatted file (open it in VS Code with Ctrl+Shift+V, or in the dashboard)."""
    os.makedirs(DATA_DIR, exist_ok=True)
    stamp = datetime.now().strftime("%Y-%m-%d %H:%M")
    with open(os.path.join(DATA_DIR, "latest_review.md"), "w", encoding="utf-8") as f:
        f.write(f"# Cart recovery review\n\n*{stamp}* · **You asked:** {question}\n\n{answer}\n")
    print("  [Formatted copy saved to data/latest_review.md]\n")


def save_recommendations(question, answer):
    os.makedirs(DATA_DIR, exist_ok=True)
    stamp = datetime.now().strftime("%Y-%m-%d %H:%M")
    with open(os.path.join(DATA_DIR, "latest_recommendations.md"), "w", encoding="utf-8") as f:
        f.write(f"# How to reduce cart abandonment\n\n*{stamp}* · **You asked:** {question}\n\n{answer}\n")
    print("  [Formatted copy saved to data/latest_recommendations.md]\n")


if __name__ == "__main__":
    if not OPENAI_API_KEY:
        raise SystemExit("OPENAI_API_KEY is missing from .env")
    print(f"Cart Recovery Agent ready. {len(CHECKOUTS):,} open carts loaded "
          f"(average cart excluding $0: ${AVG_CART:,.2f}; {ZERO_CARTS} carts are $0). Model: {MODEL}. Type 'quit' to exit.")
    print(f"Ages are counted from {AS_OF}. Email subscription: {'simulated' if SIMULATED else 'unknown, email actions blocked'}.\n")
    messages = [{"role": "system", "content": SYSTEM_PROMPT}]
    while True:
        user = input("You: ").strip()
        if user.lower() in ("quit", "exit"):
            break
        if not user:
            continue
        before = len(messages)
        messages.append({"role": "user", "content": user})
        try:
            LAST_REVIEW = LAST_STRATEGY = None
            answer = run_agent(messages)
            print("\nAgent:", answer, "\n")
            if LAST_REVIEW:   # only a new review overwrites the saved file (list + full table)
                save_review(user, LAST_REVIEW)
            if LAST_STRATEGY:
                save_recommendations(user, LAST_STRATEGY)
        except Exception as e:
            print(f"\n[Error] {e}\n")
            del messages[before:]  # forget the failed turn so you can retry
