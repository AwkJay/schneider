"""Benchmark v3 — the ARCHITECTURE THE RESEARCH RECOMMENDS.
Per-archetype virtual SoC sub-accounts + continuous priority-weighted curtailment.
Binaries ONLY for the single shared battery mode (or none at all).
Goal: prove <5s solve so the live demo re-optimizes in front of judges."""
import time, numpy as np, pulp

def solve(T=96, A=8, use_binaries=True, solver=None, timelimit=60):
    rng=np.random.default_rng(0); dt=0.25
    h=np.arange(T)*dt
    shape=0.35+0.65*np.exp(-((h-19.5)**2)/6)+0.30*np.exp(-((h-8)**2)/5)
    dem=np.outer(shape, rng.uniform(4,14,A))                  # T x A  kW
    solar=70*np.clip(np.sin((h-6.2)/12.2*np.pi),0,None)
    gridcap=np.full(T,50.0); gridcap[(h>=18)&(h<22)]=10.0     # evening scarcity window
    tiers=np.array([120.,60.,25.,8.]); voll=tiers[np.arange(A)%4]
    share=np.ones(A)/A                                        # equal entitlement
    E,P,eta=100.0,35.0,0.94

    m=pulp.LpProblem("d",pulp.LpMinimize)
    R=range(T)
    ch ={(t,a):pulp.LpVariable(f"ch_{t}_{a}",0,P) for t in R for a in range(A)}
    di ={(t,a):pulp.LpVariable(f"di_{t}_{a}",0,P) for t in R for a in range(A)}
    soc={(t,a):pulp.LpVariable(f"s_{t}_{a}",0.1*E*share[a],E*share[a]) for t in R for a in range(A)}
    cur={(t,a):pulp.LpVariable(f"c_{t}_{a}",0,dem[t,a]) for t in R for a in range(A)}
    imp=pulp.LpVariable.dicts("imp",R,0); exp=pulp.LpVariable.dicts("exp",R,0)
    spl=pulp.LpVariable.dicts("spl",R,0)
    if use_binaries: b=pulp.LpVariable.dicts("b",R,cat="Binary")

    for t in R:
        tch=pulp.lpSum(ch[(t,a)] for a in range(A)); tdi=pulp.lpSum(di[(t,a)] for a in range(A))
        if use_binaries:
            m += tch <= P*b[t]; m += tdi <= P*(1-b[t])
        else:
            m += tch <= P;      m += tdi <= P
        m += imp[t]<=gridcap[t]; m += exp[t]<=gridcap[t]; m += spl[t]<=solar[t]
        for a in range(A):
            prev = soc[(t-1,a)] if t else 0.5*E*share[a]
            m += soc[(t,a)] == prev + dt*(eta*ch[(t,a)] - di[(t,a)]/eta)
        served=pulp.lpSum(dem[t,a]-cur[(t,a)] for a in range(A))
        m += imp[t]+(solar[t]-spl[t])+tdi == served+tch+exp[t]
    for a in range(A): m += soc[(T-1,a)] >= 0.4*E*share[a]
    m += pulp.lpSum(dt*voll[a]*cur[(t,a)] for t in R for a in range(A)) \
       + pulp.lpSum(dt*(7.0*imp[t]-3.0*exp[t]+0.01*spl[t]) for t in R)

    t0=time.perf_counter(); m.solve(solver); el=time.perf_counter()-t0
    ens=sum(dt*cur[(t,a)].value() for t in R for a in range(A))
    dtot=float(dem.sum()*dt)
    return el, pulp.LpStatus[m.status], m.numVariables(), ens, dtot

HG=pulp.HiGHS(msg=False); CB=pulp.PULP_CBC_CMD(msg=0)
print(f"{'arch':>5} {'bins':>5} {'solver':>6} {'vars':>7} {'status':>10} {'solve_s':>8} {'ENS_kWh':>9} {'served%':>8}")
for A in (4,8,12,20):
    for ub in (True,False):
        for nm,s in (("HiGHS",HG),("CBC",CB)):
            try:
                el,st,nv,ens,dtot=solve(A=A,use_binaries=ub,solver=s)
                print(f"{A:5d} {str(ub):>5} {nm:>6} {nv:7d} {st:>10} {el:8.2f} {ens:9.1f} {100*(1-ens/dtot):7.1f}%")
            except Exception as e:
                print(f"{A:5d} {str(ub):>5} {nm:>6} FAILED {type(e).__name__}: {str(e)[:60]}")
