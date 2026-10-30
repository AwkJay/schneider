"""Unit economics, ported from sim_reference/economics.py as functions.

Every input is an assumption unless the reference marks it as project data.
Fee = Rs50 fixed + p per unit, p set so the cooperative recovers EMI + opex
in the PM Surya Ghar CFA case. Solar credit is taken off the bill (needs virtual
net metering, which is not confirmed)."""
from __future__ import annotations

from .scenario import TIERS

FIXED_FEE = 50.0
CREDIT_RS_PER_KWH = 5.74
CUF = 0.175
RATE, YEARS = 0.10, 10
HH = 150
UNITS_MONTH = {name: round(kwh * 30) for name, _, kwh, _ in TIERS}   # 48/78/120/225


def emi(principal: float) -> float:
    r = RATE / 12
    n = YEARS * 12
    return principal * r / (1 - (1 + r) ** -n)


def model(solar_kwp: float = 60.0, battery_kwh: float = 20.0, battery_kw: float | None = None,
          case: str = "cfa") -> dict:
    """case: 'none' (no grant), 'cfa' (Rs18,000/kW) or 'grant60'."""
    kw = battery_kw or max(10.0, 0.25 * battery_kwh)
    capex_items = {
        "solar": solar_kwp * 48_000,
        "battery": battery_kwh * 18_000,
        "pcs": 150_000 * kw / 10.0,
        "controllers": HH * 3_000,
        "metering_edge": 60_000,
        "protection_civil": 200_000,
    }
    sub = sum(capex_items.values())
    capex = sub * 1.10
    opex_y = (0.015 * capex + 72_000 + 30_000 + battery_kwh * 18_000 / 8 + 0.10 * HH * 3_000)
    gen_kwh_y = solar_kwp * CUF * 8760
    units_total = sum(n * UNITS_MONTH[name] for name, n, _, _ in TIERS)
    solar_share = min(1.0, gen_kwh_y / 12 / units_total)
    solar_value_m = gen_kwh_y / 12 * CREDIT_RS_PER_KWH
    grant = {"none": 0.0, "cfa": 18_000 * solar_kwp, "grant60": 0.60 * capex}[case]
    gross = emi(capex - grant) + opex_y / 12
    p = (gross - FIXED_FEE * HH) / units_total
    return dict(capex=capex, opex_y=opex_y, grant=grant, gross_month=gross, p=p,
                solar_share=solar_share, solar_value_month=solar_value_m, case=case)


def tier_bill(tier: str, mdl: dict, units: float | None = None) -> dict:
    u = UNITS_MONTH[tier] if units is None else units
    fee = FIXED_FEE + mdl["p"] * u
    credit = mdl["solar_share"] * u * CREDIT_RS_PER_KWH
    return dict(tier=tier, units=u, fee=fee, solar_credit=credit, net=fee - credit)


def bill_table(solar_kwp: float = 60.0, battery_kwh: float = 20.0, case: str = "cfa") -> dict:
    mdl = model(solar_kwp, battery_kwh, case=case)
    return dict(model=mdl, tiers=[tier_bill(name, mdl) for name, *_ in TIERS])
