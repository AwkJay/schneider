"""Unit economics for the system the simulation actually models:
150 households, 60 kWp rooftop solar, one 20 kWh / 10 kW shared LFP pack,
per-household critical/flexible circuit controllers, grid-tied (no islanding).

Supersedes the earlier Rs 1 crore / Rs 322 per month figures, which were sized
for a 250-300 kWh pack -- a system in which the fairness rule never binds.

Every input below is an ASSUMPTION unless marked (project) = already in the
research record. All are 2026 INR. Change them here and the tables follow.
"""
import numpy as np

# ---------------- capex (assumptions) ----------------
SOLAR_KWP, SOLAR_RS_PER_KWP = 60, 48_000        # small-commercial rooftop, installed
BATT_KWH, BATT_RS_PER_KWH = 20, 18_000          # (project) LFP incl. BMS
PCS_RS = 150_000                                # 10 kW hybrid grid-tied PCS
HH, CTRL_RS_PER_HH = 150, 3_000                 # ESP32 + PZEM-004T + 2 relays + box + install
METERING_EDGE_RS = 60_000                       # feeder-head CT metering, RPi edge box, 4G, UPS
BOS_CIVIL_RS = 200_000                          # protection, cabling, enclosure, civil
CONTINGENCY = 0.10

capex_items = {
    "Rooftop solar 60 kWp": SOLAR_KWP * SOLAR_RS_PER_KWP,
    "Battery 20 kWh LFP": BATT_KWH * BATT_RS_PER_KWH,
    "10 kW hybrid PCS": PCS_RS,
    "150 household controllers": HH * CTRL_RS_PER_HH,
    "Feeder metering + edge controller": METERING_EDGE_RS,
    "Protection, cabling, civil": BOS_CIVIL_RS,
}
sub = sum(capex_items.values())
capex_items["Contingency 10%"] = CONTINGENCY * sub
CAPEX = sum(capex_items.values())

# ---------------- opex per year (assumptions) ----------------
opex_items = {
    "Routine O&M 1.5% of capex": 0.015 * CAPEX,
    "Local operator honorarium Rs 6,000/mo": 72_000,
    "Connectivity, insurance, audit": 30_000,
    "Battery replacement reserve (8 yr)": BATT_KWH * BATT_RS_PER_KWH / 8,
    "Controller replacement reserve (10%/yr)": 0.10 * HH * CTRL_RS_PER_HH,
}
OPEX_Y = sum(opex_items.values())

# ---------------- value of solar (assumptions) ----------------
CUF = 0.175                                     # (project) sanity range 17-19% Maharashtra
GEN_KWH_Y = SOLAR_KWP * CUF * 8760
CREDIT_RS_PER_KWH = 5.74                        # (project) MSEDCL LT-I(B) FY25-26 slab 1; conservative
SOLAR_VALUE_M = GEN_KWH_Y / 12 * CREDIT_RS_PER_KWH

# tiers: (name, hh, units/month)  (project)
TIERS = [("T1 poorest", 45, 48), ("T2 low", 45, 78), ("T3 middle", 40, 120), ("T4 upper", 20, 225)]
UNITS_M = sum(n * u for _, n, u in TIERS)
SOLAR_SHARE = min(1.0, GEN_KWH_Y / 12 / UNITS_M)  # fraction of each bill offset, pro-rata

# ---------------- financing ----------------
RATE, YEARS = 0.10, 10
def emi(principal):
    r = RATE / 12; n = YEARS * 12
    return principal * r / (1 - (1 + r) ** -n)

CFA = 18_000 * SOLAR_KWP                        # PM Surya Ghar group/RWA common-facility CFA -- eligibility UNVERIFIED
cases = [
    ("No grant, 10 yr loan @10%", 0.0),
    ("PM Surya Ghar CFA only (Rs 18,000/kW)", CFA),
    ("60% grant (CFA + CSR/DSM)", 0.60 * CAPEX),
]

def fmt(x): return f"Rs {x:,.0f}"

print("CAPEX (2026 INR, assumptions unless marked project)")
for k, v in capex_items.items(): print(f"  {k:<38}{fmt(v):>16}")
print(f"  {'TOTAL':<38}{fmt(CAPEX):>16}   = {fmt(CAPEX/HH)} per household\n")

print("OPEX per year")
for k, v in opex_items.items(): print(f"  {k:<38}{fmt(v):>16}")
print(f"  {'TOTAL':<38}{fmt(OPEX_Y):>16}   = {fmt(OPEX_Y/12)} per month\n")

print(f"Solar: {GEN_KWH_Y:,.0f} kWh/yr = {GEN_KWH_Y/12:,.0f} kWh/mo, "
      f"{100*SOLAR_SHARE:.0f}% of village consumption ({UNITS_M:,} kWh/mo); "
      f"credited at Rs {CREDIT_RS_PER_KWH}/kWh = {fmt(SOLAR_VALUE_M)}/mo (needs virtual net metering)\n")

print("MONTHLY REVENUE REQUIREMENT BY FINANCING CASE")
print(f"  {'case':<40}{'grant':>12}{'EMI/mo':>12}{'opex/mo':>10}{'gross/mo':>11}{'per hh':>9}{'net of solar':>14}{'net/hh':>9}")
results = []
for name, grant in cases:
    e = emi(CAPEX - grant); gross = e + OPEX_Y / 12; net = gross - SOLAR_VALUE_M
    results.append((name, gross, net))
    print(f"  {name:<40}{fmt(grant):>12}{fmt(e):>12}{fmt(OPEX_Y/12):>10}{fmt(gross):>11}"
          f"{fmt(gross/HH):>9}{fmt(net):>14}{fmt(net/HH):>9}")

print("\nHOUSEHOLD VIEW, CFA-only case, fee = Rs 50 fixed + p per unit consumed (gross fee, solar credited on bill)")
name, gross, net = results[1]
FIXED = 50
p = (gross - FIXED * HH) / UNITS_M
print(f"  p = Rs {p:.2f}/unit.  Bill credit = {100*SOLAR_SHARE:.0f}% of units x Rs {CREDIT_RS_PER_KWH}")
print(f"  {'tier':<12}{'units':>6}{'fee':>8}{'solar credit':>14}{'net/month':>11}   (negative = household saves)")
for t, n, u in TIERS:
    fee = FIXED + p * u; credit = SOLAR_SHARE * u * CREDIT_RS_PER_KWH
    print(f"  {t:<12}{u:>6}{fmt(fee):>8}{fmt(credit):>14}{fmt(fee-credit):>11}")
print("\nFlat alternative for comparison:", fmt(gross / HH), "per household per month gross")

# ---------------- what a self-owned inverter+battery costs today ----------------
# IndiaMART listings read on 15 Sep 2026 (user-collected, not scraped):
# 150 Ah Exide tubular, 12 listings, Rs 10,000-24,900; tall-tubular Inva Master
# IMTT1500 cluster Rs 13,400-14,825, warranty 36-60 months.
# 850 VA pure-sine inverter: Rs 2,999 (Exide) - 4,500 (Su-Kam Shark).
OWN_LOW, OWN_HIGH = 13_400 + 3_000, 14_825 + 4_500
LIFE_LOW_M, LIFE_HIGH_M = 36, 60                    # warranty span as life proxy
USABLE_KWH = 150 * 12 / 1000 * 0.5                  # 50% DoD on a 12 V 150 Ah block
print(f"\nSELF-OWNED INVERTER + 150 Ah TUBULAR (IndiaMART, 15 Sep 2026)")
print(f"  set price Rs {OWN_LOW:,}-{OWN_HIGH:,}; usable storage {USABLE_KWH:.2f} kWh")
print(f"  amortised Rs {OWN_LOW/LIFE_HIGH_M:,.0f}-{OWN_HIGH/LIFE_LOW_M:,.0f} per month over {LIFE_HIGH_M}-{LIFE_LOW_M} months")
print(f"  vs cooperative net cost, CFA-only case: T1 Rs {FIXED + p*48 - SOLAR_SHARE*48*CREDIT_RS_PER_KWH:,.0f}, "
      f"T4 Rs {FIXED + p*225 - SOLAR_SHARE*225*CREDIT_RS_PER_KWH:,.0f} per month")
