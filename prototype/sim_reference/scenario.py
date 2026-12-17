"""Feeder scenario: 150 households across 4 income tiers, one shared battery.

Design decision that matters ethically AND technically:
VoLL is attached to LOAD TYPE (critical vs flexible), never to income.
A poor household's fridge is worth exactly what a rich household's fridge is worth.
Consequence: the optimiser is indifferent about WHO it serves, so the battery
ENTITLEMENT RULE — not the cost function — decides the distributional outcome.
That is precisely what the ablation isolates.
"""
import numpy as np

T, DT = 96, 0.25                      # 96 x 15-min steps = 1 day (default)
HOURS = np.arange(T) * DT

# Week profile.
# NOTE (verified by control run): with a 20 kWh / 10 kW battery the DAY_SOLAR
# multiplier has NO effect on the result. The deficit falls entirely in the
# 18:00-23:00 window when solar output is zero anyway, and the pack is too small
# to time-shift daytime surplus into it. The system is EVENING-POWER-limited, not
# solar-energy-limited. Solar variability only starts to bite above ~50 kWh.
# The binding driver at this size is DAY_DEMAND.
DAY_SOLAR  = [1.00, 0.95, 0.62, 0.30, 0.55, 0.92, 1.00]   # cloud multiplier
DAY_DEMAND = [1.00, 1.00, 1.02, 1.06, 1.04, 1.10, 1.08]   # Sat/Sun higher occupancy

# --- 4 income tiers ------------------------------------------------------
# Poorest households use LESS energy but a HIGHER share of it is critical
# (lights, fan, phone, shared fridge). Richer load is more discretionary (AC, geyser).
TIERS = [
    # name,        n_hh, kWh/day/hh, critical fraction
    ("T1 poorest",   45,      1.6,        0.82),
    ("T2 low",       45,      2.6,        0.68),
    ("T3 middle",    40,      4.0,        0.50),
    ("T4 upper",     20,      7.5,        0.32),
]
ARCHETYPES_PER_TIER = 3               # 4 x 3 = 12 groups -> LP stays ~0.2 s

BATTERY_KWH, BATTERY_KW, ETA = 250.0, 60.0, 0.94

def set_battery(kwh, kw=None):
    global BATTERY_KWH, BATTERY_KW
    BATTERY_KWH = float(kwh)
    BATTERY_KW = float(kw) if kw else max(10.0, 0.25 * float(kwh))
SOC_FLOOR = 0.10                      # never discharge below 10% of entitlement


def build(seed=42, days=1):
    """days=1 -> 96 steps. days=7 -> 672 steps with SoC carried across days."""
    global T, HOURS
    T = 96 * days
    HOURS = np.arange(T) * DT
    rng = np.random.default_rng(seed)
    tod = HOURS % 24.0                       # time-of-day for the diurnal shape
    dayidx = (HOURS // 24).astype(int)

    # diurnal shape: morning bump + strong 21:00 evening peak (Prayas eMARC)
    shape = (0.30
             + 0.95 * np.exp(-((tod - 21.0) ** 2) / 4.0)
             + 0.35 * np.exp(-((tod - 7.5) ** 2) / 3.0)
             + 0.20 * np.exp(-((tod - 13.0) ** 2) / 8.0))
    shape = shape * np.array([DAY_DEMAND[d % 7] for d in dayidx])

    groups, dem, crit = [], [], []
    for tname, n_hh, kwh_hh, cfrac in TIERS:
        per = n_hh // ARCHETYPES_PER_TIER
        counts = [per] * ARCHETYPES_PER_TIER
        counts[-1] += n_hh - per * ARCHETYPES_PER_TIER
        for a, n in enumerate(counts):
            jitter = 1.0 + rng.normal(0, 0.10)
            sh = shape * (1.0 + rng.normal(0, 0.06, T))
            sh = np.clip(sh, 0.05, None)
            daily = n * kwh_hh * jitter * days
            p = sh / (sh.sum() * DT) * daily          # kW per step for this group
            groups.append(dict(tier=tname, arche=a, n_hh=n, kwh_day=daily))
            dem.append(p)
            crit.append(cfrac)

    dem = np.array(dem).T                              # (T, G) kW
    crit = np.array(crit)                              # critical fraction per group

    # solar: 60 kWp, Maharashtra-ish clear day, one afternoon cloud event
    solar = 60.0 * np.clip(np.sin((tod - 6.3) / 12.4 * np.pi), 0, None) ** 1.15
    solar = solar * np.array([DAY_SOLAR[d % 7] for d in dayidx])
    intra = np.ones(T); intra[(tod >= 14.0) & (tod < 16.0)] = 0.75
    solar = solar * intra

    # grid: healthy by day, severe evening scarcity 18:00-23:00 (the intermittency gap)
    gridcap = np.full(T, 85.0)
    gridcap[(tod >= 7.0) & (tod < 9.5)] = 20.0     # morning shedding window
    gridcap[(tod >= 18.0) & (tod < 23.0)] = 14.0   # evening intermittency gap

    return dict(dem=dem, crit=crit, solar=solar, gridcap=gridcap, groups=groups)


def entitlements(sc, scheme):
    """Share of the shared battery each group may draw from. Sums to 1.0."""
    g = sc["groups"]
    energy = np.array([x["kwh_day"] for x in g])
    n_hh = np.array([x["n_hh"] for x in g])

    if scheme == "pro_rata":
        # entitlement proportional to consumption == proportional to what you pay.
        # The "obvious fair" rule. Richest households get the largest reserve.
        return energy / energy.sum()

    if scheme == "equal_per_hh":
        return n_hh / n_hh.sum()

    if scheme == "cross_subsidy":
        # Guarantee every household enough stored energy to carry its CRITICAL load
        # through the 5-hour evening scarcity window. Allocate the remainder pro-rata.
        crit_kw = (sc["dem"] * sc["crit"][None, :])
        tod = HOURS % 24.0
        win = (tod >= 18.0) & (tod < 23.0)
        floor_kwh = crit_kw[win].sum(axis=0) * DT           # per group, kWh needed
        floor = floor_kwh / max(BATTERY_KWH, 1e-9)
        if floor.sum() > 1.0:                               # battery too small: scale
            return floor / floor.sum()
        rest = 1.0 - floor.sum()
        return floor + rest * (energy / energy.sum())

    raise ValueError(scheme)
