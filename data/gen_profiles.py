import warnings; warnings.filterwarnings('ignore')
import numpy as np, pandas as pd
from ramp import User, UseCase

# One low-income Maharashtra peri-urban archetype: lights + fans + TV dominate (~80% of energy per CEEW)
hh = User(user_name="low_income_periurban", num_users=150)

led   = hh.add_appliance(number=4, power=9,   func_time=300, num_windows=2, func_cycle=1)
led.windows(window_1=[360,480], window_2=[1080,1380], random_var_w=0.2)   # mins from midnight

fan   = hh.add_appliance(number=2, power=75,  func_time=420, num_windows=2, func_cycle=1)
fan.windows(window_1=[780,1020], window_2=[1200,1440], random_var_w=0.25)

tv    = hh.add_appliance(number=1, power=60,  func_time=180, num_windows=1, func_cycle=1)
tv.windows(window_1=[1140,1380], random_var_w=0.2)

fridge= hh.add_appliance(number=1, power=120, func_time=1440, num_windows=1,
                         func_cycle=3, fixed_cycle=1)
fridge.windows(window_1=[0,1440])
fridge.specific_cycle_1(p_11=120, t_11=20, p_12=0, t_12=25)
fridge.cycle_behaviour(cw11=[0,1440])

uc = UseCase(users=[hh], date_start="2026-04-01", date_end="2026-04-07")
prof = uc.generate_daily_load_profiles()

a = np.asarray(prof).ravel()
print("raw 1-min samples :", a.shape[0], f"({a.shape[0]/1440:.0f} days)")
s = pd.Series(a, index=pd.date_range("2026-04-01", periods=a.size, freq="min"))
q = s.resample("15min").mean()/1000.0     # kW aggregate for 150 homes
print(f"15-min steps      : {len(q)}")
print(f"aggregate peak    : {q.max():.1f} kW   ({q.max()*1000/150:.0f} W/household)")
print(f"aggregate mean    : {q.mean():.1f} kW")
print(f"load factor       : {q.mean()/q.max():.2f}")
print(f"energy/hh/day     : {q.sum()*0.25/150/7:.2f} kWh -> {q.sum()*0.25/150/7*30:.0f} kWh/month")
peak_h = q.groupby(q.index.hour).mean()
print("peak hour         :", int(peak_h.idxmax()), "h   (evening peak expected ~19-21h)")
print("hourly shape (kW) :", " ".join(f"{v:.0f}" for v in peak_h.values))
