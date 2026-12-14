"""Compensation stats only from verified, non-predicted annual salary data."""

from __future__ import annotations

import numpy as np

from schemas.models import SalaryAnalysis


def analyze_salary(postings: list[dict], requested_currency: str | None = None) -> SalaryAnalysis:
    currency_counts: dict[str, int] = {}
    predicted = unverified = 0
    eligible: list[tuple[float, float, str]] = []
    for p in postings:
        low, high = p.get("salary_min"), p.get("salary_max")
        has_value = low is not None or high is not None
        if not has_value:
            continue
        flag = p.get("salary_is_predicted")
        if flag is True:
            predicted += 1
            continue
        currency = (p.get("currency") or "").upper()
        period = p.get("salary_period")
        if flag is not False or not currency or period != "annual":
            unverified += 1
            continue
        currency_counts[currency] = currency_counts.get(currency, 0) + 1
        if low is None:
            low = high
        if high is None:
            high = low
        if low is not None and high is not None:
            eligible.append((float(low), float(high), currency))

    # Never pool currencies. If a currency was explicitly requested, use only it;
    # otherwise use the most common verified currency (stable alphabetical tie break).
    chosen = (requested_currency or "").upper() or (sorted(currency_counts, key=lambda c: (-currency_counts[c], c))[0] if currency_counts else None)
    selected = [(low, high) for low, high, cur in eligible if cur == chosen]
    count = len(selected)
    if selected:
        # Summarize one midpoint per posting so wide salary ranges do not get
        # double-weighted in the median and quartiles.
        midpoints = np.asarray([(low + high) / 2 for low, high in selected], dtype=float)
        minimum = float(min(low for low, _ in selected))
        median = float(np.median(midpoints))
        q1, q3 = map(float, (np.percentile(midpoints, 25), np.percentile(midpoints, 75)))
        maximum = float(max(high for _, high in selected))
    else:
        minimum = median = q1 = q3 = maximum = None
    with_salary = predicted + unverified + len(eligible)
    return SalaryAnalysis(
        currency=chosen,
        minimum=minimum,
        median=median,
        percentile_25=q1,
        percentile_75=q3,
        maximum=maximum,
        disclosure_rate=round(count / max(len(postings), 1) * 100, 1),
        predicted_salary_count=predicted,
        unverified_salary_count=unverified,
        verified_salary_count=count,
    )
