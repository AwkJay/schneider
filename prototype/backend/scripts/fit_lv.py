"""Fit a quick loss and voltage curve for one transformer's LV network from the 3-phase load flow in
lv_check.py (same assumed network: 100 kVA Dyn11, three 400 m overhead feeders, homes spread evenly,
phases 40/33/27 %, power factor 0.95). The whole-feeder model uses the fitted curves for every
transformer, so its loss and voltage numbers are modelled, not measured.
  cd backend && ../.venv/bin/python scripts/fit_lv.py     # needs pandapower
"""
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from lv_check import build_net, step_case  # noqa: E402

if __name__ == "__main__":
    net_parts = build_net()
    P = np.arange(0, 161, 10.0)
    rows = np.array([step_case(*net_parts, p, 0.0, 0.0, True) for p in P])
    vmin, loss = rows[:, 0], rows[:, 3]
    a = np.polyfit(P, loss, 2)
    b = np.polyfit(P, vmin, 2)
    print("P kW, loss kW, vmin pu:")
    for p, l_, v in zip(P, loss, vmin):
        print(f"  {p:5.0f} {l_:7.3f} {v:6.3f}")
    print("loss_kw = %.3e*P^2 + %.3e*P + %.3e" % tuple(a))
    print("vmin_pu = %.3e*P^2 + %.3e*P + %.3e" % tuple(b))
    print("max fit error: loss %.3f kW, vmin %.4f pu" % (np.abs(np.polyval(a, P) - loss).max(), np.abs(np.polyval(b, P) - vmin).max()))
