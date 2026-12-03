"""Unit economics: revenue minus AI, fixed, platform and refund costs.

Inputs live in dossier.unit_economics. The result is a monthly net contribution
at the stated active-user assumption, not a per-call guess.
"""

from __future__ import annotations

REQUIRED = (
    "price_cny",
    "paid_rate",
    "ai_cost_cny_per_active_month",
    "monthly_active_assumption",
)


def compute(econ: dict | None) -> dict:
    econ = econ or {}
    missing = [key for key in REQUIRED if econ.get(key) is None]
    if missing:
        return {
            "ok": False,
            "missing": missing,
            "net_margin_cny": None,
            "revenue_cny": None,
            "cost_cny": None,
            "per_active_cny": None,
        }

    try:
        users = float(econ["monthly_active_assumption"])
        price = float(econ["price_cny"])
        paid_rate = float(econ["paid_rate"])
        ai_cost = float(econ["ai_cost_cny_per_active_month"])
        fixed = float(econ.get("fixed_cost_cny_month") or 0)
        fee = float(econ.get("platform_fee_rate") or 0)
        refund = float(econ.get("refund_rate") or 0)
        ecpm = float(econ.get("ad_ecpm_cny") or 0)
        impressions = float(econ.get("ad_impressions_per_active") or 0)
    except (TypeError, ValueError):
        return {
            "ok": False,
            "missing": ["non-numeric input"],
            "net_margin_cny": None,
            "revenue_cny": None,
            "cost_cny": None,
            "per_active_cny": None,
        }

    if users <= 0:
        return {"ok": False, "missing": ["monthly_active_assumption must be > 0"], "net_margin_cny": None, "revenue_cny": None, "cost_cny": None, "per_active_cny": None}

    bounded = {
        "paid_rate": (paid_rate, 0, 1),
        "platform_fee_rate": (fee, 0, 1),
        "refund_rate": (refund, 0, 1),
    }
    invalid = [f"{name} must be within [0, 1]" for name, (value, low, high) in bounded.items() if not low <= value <= high]
    invalid += [
        f"{name} must be >= 0"
        for name, value in (("price_cny", price), ("ai_cost_cny_per_active_month", ai_cost), ("fixed_cost_cny_month", fixed), ("ad_ecpm_cny", ecpm), ("ad_impressions_per_active", impressions))
        if value < 0
    ]
    if invalid:
        return {
            "ok": False,
            "missing": invalid,
            "net_margin_cny": None,
            "revenue_cny": None,
            "cost_cny": None,
            "per_active_cny": None,
        }

    paid_revenue = users * paid_rate * price * (1 - refund) * (1 - fee)
    ad_revenue = users * impressions / 1000.0 * ecpm
    revenue = paid_revenue + ad_revenue
    cost = users * ai_cost + fixed
    net = revenue - cost
    return {
        "ok": True,
        "missing": [],
        "revenue_cny": round(revenue, 2),
        "cost_cny": round(cost, 2),
        "net_margin_cny": round(net, 2),
        "per_active_cny": round(net / users, 4),
        "assumptions": {
            "monthly_active": users,
            "paid_rate": paid_rate,
            "price_cny": price,
            "platform_fee_rate": fee,
            "refund_rate": refund,
            "ai_cost_per_active_cny": ai_cost,
            "fixed_cost_cny": fixed,
            "ad_ecpm_cny": ecpm,
            "ad_impressions_per_active": impressions,
        },
    }
