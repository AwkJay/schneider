"""Low-voltage check: voltage, phase unbalance, transformer loading and losses on an
assumed 415 V network, for the evening steps of one simulated day.

  cd backend && ../.venv/bin/python scripts/lv_check.py        # needs pandapower

The network is an ASSUMPTION, not a surveyed feeder: one 100 kVA 11/0.433 kV Dyn11
transformer, three radial overhead feeders of 10 spans x 40 m (ACSR "Rabbit"-like,
0.55 + j0.30 ohm/km), 150 homes spread evenly along the feeders, single-phase homes
split 40/33/27 % across phases A/B/C (a typical unbalance), the e-rickshaw hub at the
far end of feeder 3, the shared battery at the transformer. Power factor 0.95.
CEA supply-code limit for LV: +/- 6 % of 415 V.
"""
from __future__ import annotations

import os
import sys
import logging
import warnings

import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
warnings.filterwarnings("ignore")
logging.disable(logging.WARNING)

import pandapower as pp  # noqa: E402

from feederflex.engine import Params, run  # noqa: E402
from feederflex.scenario import STEPS_PER_DAY  # noqa: E402

N_FEEDERS, N_SPANS, SPAN_KM = 3, 10, 0.04
PHASE_SPLIT = (0.40, 0.33, 0.27)
PF = 0.95
TANPHI = np.tan(np.arccos(PF))
V_LOW = 0.94


def build_net():
    net = pp.create_empty_network()
    hv = pp.create_bus(net, 11.0)
    lv = pp.create_bus(net, 0.415)
    pp.create_ext_grid(net, hv, vm_pu=1.0, s_sc_max_mva=200, rx_max=0.1, x0x_max=1.0, r0x0_max=0.1)
    pp.create_transformer_from_parameters(
        net, hv, lv, sn_mva=0.1, vn_hv_kv=11.0, vn_lv_kv=0.433, vk_percent=4.5, vkr_percent=1.6,
        pfe_kw=0.26, i0_percent=1.5, vector_group="Dyn", vk0_percent=4.5, vkr0_percent=1.6,
        mag0_percent=100, mag0_rx=0, si0_hv_partial=0.9)
    ends, nodes = [], []
    for f in range(N_FEEDERS):
        prev, row = lv, []
        for k in range(N_SPANS):
            b = pp.create_bus(net, 0.415)
            pp.create_line_from_parameters(net, prev, b, SPAN_KM, r_ohm_per_km=0.55, x_ohm_per_km=0.30,
                                           c_nf_per_km=10, max_i_ka=0.19, r0_ohm_per_km=1.65,
                                           x0_ohm_per_km=0.9, c0_nf_per_km=4)
            row.append(b)
            prev = b
        nodes.append(row)
        ends.append(prev)
    return net, lv, nodes, ends


def step_case(net, lv, nodes, ends, homes_kw, hub_kw, batt_kw, hub_one_phase: bool):
    """homes_kw: total home load kW; hub_kw at the tail of feeder 3; batt_kw (+ discharge) at the LV bus."""
    net.asymmetric_load.drop(net.asymmetric_load.index, inplace=True)
    net.asymmetric_sgen.drop(net.asymmetric_sgen.index, inplace=True)
    per_node = homes_kw / (N_FEEDERS * N_SPANS) / 1000.0
    for row in nodes:
        for b in row:
            pa, pb, pc = (per_node * s for s in PHASE_SPLIT)
            pp.create_asymmetric_load(net, b, p_a_mw=pa, p_b_mw=pb, p_c_mw=pc,
                                      q_a_mvar=pa * TANPHI, q_b_mvar=pb * TANPHI, q_c_mvar=pc * TANPHI)
    if hub_kw > 0:
        h = hub_kw / 1000.0
        ph = (h, 0, 0) if hub_one_phase else (h / 3, h / 3, h / 3)
        pp.create_asymmetric_load(net, ends[2], p_a_mw=ph[0], p_b_mw=ph[1], p_c_mw=ph[2],
                                  q_a_mvar=ph[0] * TANPHI, q_b_mvar=ph[1] * TANPHI, q_c_mvar=ph[2] * TANPHI)
    if batt_kw > 0:
        b = batt_kw / 3000.0
        pp.create_asymmetric_sgen(net, lv, p_a_mw=b, p_b_mw=b, p_c_mw=b)
    pp.runpp_3ph(net)
    rb = net.res_bus_3ph.loc[net.bus.index[net.bus.vn_kv < 1.0]]     # LV buses only
    vmin = float(rb[["vm_a_pu", "vm_b_pu", "vm_c_pu"]].min().min())
    vuf = float(rb["unbalance_percent"].max()) if "unbalance_percent" in rb else float("nan")
    rt = net.res_trafo_3ph
    # loading of the worst phase against a third of the rating (pandapower's own
    # loading_percent for 3-phase runs is on another base, so it is not used)
    ph = [np.hypot(rt[f"p_{x}_lv_mw"], rt[f"q_{x}_lv_mvar"]).max() for x in "abc"]
    load = float(100.0 * max(ph) / (net.trafo.sn_mva.iloc[0] / 3))
    rl = net.res_line_3ph
    loss_kw = float((rl["pl_a_mw"] + rl["pl_b_mw"] + rl["pl_c_mw"]).sum() * 1000
                    + (rt["pl_a_mw"] + rt["pl_b_mw"] + rt["pl_c_mw"]).sum() * 1000)
    return vmin, vuf, load, loss_kw


def evening(sim, day):
    a = day * STEPS_PER_DAY + 72          # 18:00
    return range(a, a + 20)               # to 23:00


def case(name, p: Params, served: bool, hub_one_phase: bool, net_parts, day):
    """served=False: every load as wanted, no limit (the unmanaged physics);
    served=True: what the simulation delivered under its policy."""
    sim = run(p)
    sc = sim.sc
    rows = []
    for t in evening(sim, day):
        homes = float((sim.sv_c[t] + sim.sv_f[t]).sum()) if served else float(sc.dem[t].sum())
        hub = float(sim.ev[t]) if served else (float(sc.ev_unmanaged()[t]) if sc.ev is not None else 0.0)
        batt = max(float(sim.batt[t]), 0.0) if served else 0.0
        rows.append(step_case(*net_parts, homes, hub, batt, hub_one_phase))
    r = np.array(rows)
    return (f"| {name} | {r[:, 0].min():.3f} | {(r[:, 0] < V_LOW).sum()} of 20 | {np.nanmax(r[:, 1]):.1f} "
            f"| {r[:, 2].max():.0f} | {r[:, 3].sum() * 0.25:.1f} |")


if __name__ == "__main__":
    net_parts = build_net()
    hub = dict(ev_vehicles=15, swap_kwh_day=20.0, evening_cap_kw=25.0)
    day = 5                                # day 6 has the highest demand multiplier
    print(f"Evening of day {day + 1}, 18:00-23:00, 20 steps. Network: see the docstring (assumed).\n")
    print("| case | lowest voltage (pu) | steps below 0.94 pu | worst unbalance (%) "
          "| worst-phase transformer loading (%) | evening losses (kWh) |")
    print("|---|---|---|---|---|---|")
    print(case("no hub, every load as wanted, no limit", Params(policy="none", evening_cap_kw=200.0), False, True, net_parts, day))
    print(case("hub on one phase, unmanaged, no limit", Params(policy="none", **hub), False, True, net_parts, day))
    print(case("hub spread on 3 phases, unmanaged, no limit", Params(policy="none", **hub), False, False, net_parts, day))
    print(case("hub on one phase, fair rule at 25 kW", Params(policy="fair", **hub), True, True, net_parts, day))
    print(case("hub spread on 3 phases, fair rule at 25 kW", Params(policy="fair", **hub), True, False, net_parts, day))
