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


# ---- EV hub as the paying customer -----------------------------------------
# Inputs checked on 28 Dec 2026 where a source exists (docs/EVIDENCE.md rows 15-19).
# Anything without a source is marked as an assumption.
# With smart-meter caps no controller box is fitted in homes, so the 150 home
# controllers (Rs 4.5 lakh) drop out. Rooftop solar is left out: it can be owned by
# anyone and is not needed for the evening result.
EV_TARIFF_RS_PER_KVAH = 9.26        # MERC Case 75 of 2025, LT VIII EV charging, FY2026-27 (energy 7.73 + wheeling 1.52)
HUB_SERVICE_FEE_RS_PER_KWH = 3.0    # assumption: on top of the tariff, so about Rs 12.3/kWh to the driver;
                                    # informal charging is about Rs 10 a charge-unit (Delhi, secondary source)
BATTERY_RS_PER_KWH = 25_000         # small LFP retail Rs 19k-35k/kWh (secondary, 2026)
BAY_SMART_KIT_RS = 8_000            # LEV AC charging point Rs 7.5k-10.4k before subsidy (BSES list, 2023)
SWAP_RACK_CHARGER_RS = 60_000       # assumption
METER_CAP_INTEGRATION_RS = 150_000  # assumption: change request to the meter vendor's head-end, per DISCOM
                                    # roll-out, shared over the feeders that use it; charged here in full
NIGHT_ATTENDANT_RS_MONTH = 15_000   # assumption: night attendant at about minimum wage
SITE_RENT_RS_MONTH = 5_000          # assumption
DF_INCENTIVE_RS_PER_KWH = 0.5       # MERC DF-DSM coordination committee proposal (Apr 2025), not approved


def hub_model(ev_vehicles: int = 15, ev_kwh_each: float = 6.0, swap_kwh_day: float = 20.0,
              battery_kwh: float = 0.0, battery_kw: float | None = None,
              fee_rs_per_kwh: float = HUB_SERVICE_FEE_RS_PER_KWH,
              shifted_kwh_month: float | None = None, existing_hub: bool = True) -> dict:
    """Default is the no-battery hub: smart charging plus meter caps, which the
    simulation shows is enough at a 25 kW evening limit (docs/RESULTS.md).

    existing_hub: FeederFlex upgrades a charging hub that already runs, so the site,
    the attendant and the energy are the hub's own business and are not counted.
    False counts a new hub's attendant and rent too."""
    kw = battery_kw or max(10.0, 0.25 * battery_kwh)
    items = {
        "battery": battery_kwh * BATTERY_RS_PER_KWH,
        "pcs": 150_000 * kw / 10.0 if battery_kwh > 0 else 0.0,
        "feeder_metering_edge": 60_000,
        "meter_cap_integration": METER_CAP_INTEGRATION_RS,
        "hub_bays": ev_vehicles * BAY_SMART_KIT_RS,
        "swap_rack_charger": SWAP_RACK_CHARGER_RS if swap_kwh_day > 0 else 0.0,
        "protection_civil": 200_000,
    }
    capex = sum(items.values()) * 1.10
    staff = 0.0 if existing_hub else 12 * (NIGHT_ATTENDANT_RS_MONTH + SITE_RENT_RS_MONTH)
    opex_y = staff + 30_000 + battery_kwh * BATTERY_RS_PER_KWH / 8
    cost_m = emi(capex) + opex_y / 12
    kwh_m = (ev_vehicles * ev_kwh_each + swap_kwh_day) * 30
    revenue_m = kwh_m * fee_rs_per_kwh
    if shifted_kwh_month is None:          # EV energy moved out of 18:00-23:00
        shifted_kwh_month = ev_vehicles * ev_kwh_each * 30 * 0.45
    df_m = shifted_kwh_month * DF_INCENTIVE_RS_PER_KWH
    gap_m = max(cost_m - revenue_m - df_m, 0.0)
    breakeven_fee = max(cost_m - df_m, 0.0) / kwh_m if kwh_m else None
    return dict(existing_hub=existing_hub, capex=capex, capex_items=items, opex_y=opex_y, cost_month=cost_m,
                hub_kwh_month=kwh_m, fee_rs_per_kwh=fee_rs_per_kwh, revenue_month=revenue_m,
                df_incentive_month=df_m, breakeven_fee_rs_per_kwh=breakeven_fee,
                driver_price_rs_per_kwh=EV_TARIFF_RS_PER_KVAH + fee_rs_per_kwh,
                covered_pct=min(100.0, 100.0 * (revenue_m + df_m) / cost_m) if cost_m else 100.0,
                gap_month=gap_m, per_home_month_if_gap_shared=gap_m / HH,
                capex_per_home=capex / HH,
                note="Most inputs are assumptions; see the comments in economics.py. Solar is not included. "
                     "Households pay nothing new: any gap is for the DISCOM, a CSR grant or a higher hub fee.")


# ---- whole feeder: what the overload warning is worth in rupees -----------------------
# Sources (checked Dec 2026, see docs/EVIDENCE.md rows 30 and 36 to 38):
#   ICA India policy paper on DT refurbishment, 31 Jan 2022: national DT failure rate 8.54%/yr,
#   Maharashtra 8.85%; ordinary repair of a 100 kVA DT Rs 11,342 (MP) to Rs 22,946 (TN);
#   design life 25 years. CEA O&M guidelines for DTs (Mar 2023): about 80% of failed DTs repaired.
#   MSEDCL material rates 2024-25 (13 Nov 2024): new 100 kVA 11/0.433 kV DT Rs 1,43,782.
# No source gives the share of failures caused by overloading, so it is a range here.
DT_FAILURE_RATE_MH = 0.0885
DT_REPAIR_RS = (11_342, 22_946)
DT_NEW_100KVA_RS = 143_782
DT_REPAIRED_SHARE = 0.80
DT_DESIGN_LIFE_Y = 25
AMISP_RS_PER_METER_MONTH = (60, 79)    # Prayas, 19 Aug 2025 (WB, DGVCL, Rajasthan awards)


def feeder_value(n_dt: int = 20, homes: int = 3100, overload_shares=(0.10, 0.25, 0.50),
                 prevented: float = 0.5, ageing_eq_hours_avoided_per_dt_year: float = 0.0) -> dict:
    """Rupee value of the overload warning for one feeder per year, as a range.
    Failure route: failures a year x cost per failure x share caused by overload (unknown, a
    range) x share of those the warning and limits prevent (assumption).
    Ageing route: equivalent hours of insulation life saved x replacement cost per hour of a
    25-year design life (assumes design life = continuous ageing at the reference hot spot)."""
    lo = DT_REPAIRED_SHARE * DT_REPAIR_RS[0] + (1 - DT_REPAIRED_SHARE) * DT_NEW_100KVA_RS
    hi = DT_REPAIRED_SHARE * DT_REPAIR_RS[1] + (1 - DT_REPAIRED_SHARE) * DT_NEW_100KVA_RS
    failures = n_dt * DT_FAILURE_RATE_MH
    rows = [dict(overload_share=s, low=round(failures * lo * s * prevented), high=round(failures * hi * s * prevented))
            for s in overload_shares]
    per_hour = DT_NEW_100KVA_RS / (DT_DESIGN_LIFE_Y * 8760)
    meter_fee = [homes * x * 12 for x in AMISP_RS_PER_METER_MONTH]
    return dict(
        failures_per_feeder_year=round(failures, 2),
        cost_per_failure_rs=dict(low=round(lo), high=round(hi)),
        failure_cost_per_feeder_year_rs=dict(low=round(failures * lo), high=round(failures * hi)),
        prevented_share=prevented,
        saving_per_feeder_per_year_rs=rows,
        ageing_cost_rs_per_equivalent_hour=round(per_hour, 3),
        ageing_saving_per_feeder_year_rs=round(n_dt * ageing_eq_hours_avoided_per_dt_year * per_hour),
        meter_contractor_fee_per_feeder_year_rs=dict(low=round(meter_fee[0]), high=round(meter_fee[1])),
        note=("Share of failures caused by overload is not known (no source gives it); prevented share is an "
              "assumption. Costs exclude crew, transport, energy not sold and compensation."),
    )


# ---- shared storage (sources: EVIDENCE.md rows 50 to 53) ----
STORAGE_CAPEX_RS_PER_KWH = (11_900, 16_500)   # IEEFA Dec 2026 grid-scale all-in Rs 119 lakh/MWh; JVVNL distributed
                                              # tender estimate Aug 2026 Rs 15,000/kWh; +10% assumed for a 2-hour battery
STORAGE_LIFE_Y = 12                           # IEEFA model: 12-year life, 85-95% round trip
STORAGE_WACC = 0.10                           # assumption
STORAGE_OM_SHARE = 0.02                       # assumption: 2% of capex a year
STORAGE_CYCLE_DAYS = 300                      # assumption: a full cycle on most days, not only short evenings
EVENING_PRICE_RS = (4.0, 5.0)                 # exchange evening prices, Business Standard 3 Jun 2026
SOLAR_COST_RS = (2.82, 3.10)                  # MSKVY 2.0 solar tariffs (EVIDENCE row 42)


def storage_cost(kwh: float, homes: int = 3100, eff: float = 0.9, capex_rs_per_kwh=STORAGE_CAPEX_RS_PER_KWH) -> dict:
    """Yearly cost of a shared battery for one feeder, as a range, less what it earns by moving the
    plant's daytime solar into the evening instead of the DISCOM buying evening power."""
    if kwh <= 0:
        return dict(kwh=0)
    crf = STORAGE_WACC / (1 - (1 + STORAGE_WACC) ** -STORAGE_LIFE_Y)
    capex = [kwh * c for c in capex_rs_per_kwh]
    yearly = [c * (crf + STORAGE_OM_SHARE) for c in capex]
    moved = kwh * eff * STORAGE_CYCLE_DAYS
    spread = (EVENING_PRICE_RS[0] - SOLAR_COST_RS[1], EVENING_PRICE_RS[1] - SOLAR_COST_RS[0])
    earn = [moved * spread[0], moved * spread[1]]
    net = [yearly[0] - earn[1], yearly[1] - earn[0]]
    return dict(
        kwh=kwh,
        capex_rs=dict(low=round(capex[0]), high=round(capex[1])),
        capex_per_home_rs=dict(low=round(capex[0] / homes), high=round(capex[1] / homes)),
        yearly_cost_rs=dict(low=round(yearly[0]), high=round(yearly[1])),
        yearly_earnings_rs=dict(low=round(earn[0]), high=round(earn[1])),
        net_yearly_rs=dict(low=round(net[0]), high=round(net[1])),
        net_per_home_per_month_rs=dict(low=round(net[0] / homes / 12), high=round(net[1] / homes / 12)),
        gross_per_home_per_month_rs=dict(low=round(yearly[0] / homes / 12), high=round(yearly[1] / homes / 12)),
        note=("Capex from Indian sources; life, cost of capital, upkeep and 300 cycles a year are assumptions. "
              "Earnings assume the stored solar replaces evening purchases; no subsidy counted."),
    )
