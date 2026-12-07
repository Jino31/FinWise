"""Decision module: utility-based budget advisor.

For every category the agent estimates how much can realistically be cut
(flexibility cap), then picks the cuts that close the gap between projected
spending and (income - savings goal) while hurting essentials the least.
"""

# Max fraction of a category the agent is willing to recommend cutting.
FLEXIBILITY = {
    "Dining": 0.35, "Entertainment": 0.50, "Shopping": 0.40, "Subscriptions": 0.50,
    "Travel": 0.40, "Other": 0.30, "Transport": 0.10, "Groceries": 0.10,
}

DEFAULT_BUDGET_SHARE = {  # fallback budgets as share of (income - savings goal)
    "Rent": 0.30, "Groceries": 0.15, "Dining": 0.08, "Transport": 0.07, "Utilities": 0.06,
    "Shopping": 0.07, "Entertainment": 0.04, "Subscriptions": 0.03, "Health": 0.04,
    "Education": 0.05, "Travel": 0.04, "EMI": 0.05, "Other": 0.02,
}


def default_budgets(income, savings_goal):
    base = max(income - savings_goal, 0)
    return {c: round(base * s, -1) for c, s in DEFAULT_BUDGET_SHARE.items()}


def advise(projection, income, savings_goal, budgets):
    """Return dict with status, gap and a ranked list of recommendations."""
    available = income - savings_goal
    total = float(projection.sum())
    gap = total - available
    cuts, reasons = {}, {}

    # Step 1: bring over-budget flexible categories back to their budget.
    for cat, proj in projection.items():
        cap = FLEXIBILITY.get(cat, 0.0)
        over = proj - budgets.get(cat, float("inf"))
        if over > 0 and cap > 0:
            cuts[cat] = min(over, cap * proj)
            reasons[cat] = f"projected Rs {proj:,.0f} exceeds budget Rs {budgets[cat]:,.0f}"

    # Step 2: if still short of the savings goal, trim flexible categories pro-rata.
    remaining_gap = gap - sum(cuts.values())
    if remaining_gap > 0:
        room = {c: FLEXIBILITY[c] * projection[c] - cuts.get(c, 0.0)
                for c in projection.index if c in FLEXIBILITY}
        total_room = sum(max(v, 0) for v in room.values())
        if total_room > 0:
            take = min(remaining_gap, total_room)
            for c, r in room.items():
                if r > 0:
                    cuts[c] = cuts.get(c, 0.0) + take * r / total_room
                    reasons.setdefault(c, "needed to reach your savings goal")

    recs = [{"category": c, "projected": float(projection[c]),
             "suggested_limit": float(projection[c] - v), "saving": float(v),
             "reason": reasons[c]} for c, v in cuts.items() if v >= 50]
    recs.sort(key=lambda r: r["saving"], reverse=True)

    achieved = sum(r["saving"] for r in recs)
    if gap <= 0:
        status = "On track"
    elif achieved >= gap - 1:
        status = "Recoverable"
    else:
        status = "Savings goal at risk"
    return {
        "status": status, "income": income, "projected_total": total,
        "available": available, "gap": gap, "achievable_saving": achieved,
        "projected_savings": income - total + achieved,
        "recommendations": recs,
    }
