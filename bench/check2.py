import numpy as np, pulp, warnings
warnings.filterwarnings("ignore")
exec(open('bench_v3.py').read().split('HG=pulp.HiGHS')[0])

# --- A: does the pure-LP ever simultaneously charge AND discharge? ---
import pulp as P_
def solve_probe(T=96,A=20):
    rng=np.random.default_rng(0); dt=0.25; h=np.arange(T)*dt
    shape=0.35+0.65*np.exp(-((h-19.5)**2)/6)+0.30*np.exp(-((h-8)**2)/5)
    dem=np.outer(shape,rng.uniform(4,14,A)); solar=70*np.clip(np.sin((h-6.2)/12.2*np.pi),0,None)
    gridcap=np.full(T,50.0); gridcap[(h>=18)&(h<22)]=10.0
    tiers=np.array([120.,60.,25.,8.]); voll=tiers[np.arange(A)%4]; share=np.ones(A)/A
    E,Pw,eta=100.0,35.0,0.94; m=P_.LpProblem("d",P_.LpMinimize); R=range(T)
    ch={(t,a):P_.LpVariable(f"ch_{t}_{a}",0,Pw) for t in R for a in range(A)}
    di={(t,a):P_.LpVariable(f"di_{t}_{a}",0,Pw) for t in R for a in range(A)}
    soc={(t,a):P_.LpVariable(f"s_{t}_{a}",0.1*E*share[a],E*share[a]) for t in R for a in range(A)}
    cur={(t,a):P_.LpVariable(f"c_{t}_{a}",0,dem[t,a]) for t in R for a in range(A)}
    imp=P_.LpVariable.dicts("imp",R,0); exp=P_.LpVariable.dicts("exp",R,0); spl=P_.LpVariable.dicts("spl",R,0)
    for t in R:
        tch=P_.lpSum(ch[(t,a)] for a in range(A)); tdi=P_.lpSum(di[(t,a)] for a in range(A))
        m+=tch<=Pw; m+=tdi<=Pw; m+=imp[t]<=gridcap[t]; m+=exp[t]<=gridcap[t]; m+=spl[t]<=solar[t]
        for a in range(A):
            prev=soc[(t-1,a)] if t else 0.5*E*share[a]
            m+=soc[(t,a)]==prev+dt*(eta*ch[(t,a)]-di[(t,a)]/eta)
        m+=imp[t]+(solar[t]-spl[t])+tdi==P_.lpSum(dem[t,a]-cur[(t,a)] for a in range(A))+tch+exp[t]
    for a in range(A): m+=soc[(T-1,a)]>=0.4*E*share[a]
    m+=P_.lpSum(dt*voll[a]*cur[(t,a)] for t in R for a in range(A))+P_.lpSum(dt*(7.0*imp[t]-3.0*exp[t]+0.01*spl[t]) for t in R)
    m.solve(P_.HiGHS(msg=False))
    bad=0
    for t in R:
        c=sum(ch[(t,a)].value() for a in range(A)); d=sum(di[(t,a)].value() for a in range(A))
        if c>1e-4 and d>1e-4: bad+=1
    return bad,T
bad,T=solve_probe()
print(f"[A] simultaneous charge+discharge timesteps in pure LP: {bad}/{T}  -> {'SAFE, binaries unnecessary' if bad==0 else 'NOT SAFE, binaries REQUIRED'}")

# --- B: pandapower voltage violations on IEEE 33-bus under evening peak ---
import pandapower as pp, pandapower.networks as pn
net=pn.case33bw(); pp.runpp(net)
print(f"[B] base 33-bus: Vmin={net.res_bus.vm_pu.min():.4f} pu at bus {net.res_bus.vm_pu.idxmin()}")
net2=pn.case33bw(); net2.load.p_mw*=1.6; net2.load.q_mvar*=1.6
pp.runpp(net2)
v=net2.res_bus.vm_pu; print(f"[B] 1.6x evening peak: Vmin={v.min():.4f} pu, buses <0.95pu = {(v<0.95).sum()}/{len(v)}")
net3=pn.case33bw(); net3.load.p_mw*=1.6; net3.load.q_mvar*=1.6
pp.create_sgen(net3, bus=17, p_mw=0.5)   # community battery discharge at weak end of feeder
pp.runpp(net3); v3=net3.res_bus.vm_pu
print(f"[B] +0.5MW battery @bus17: Vmin={v3.min():.4f} pu, buses <0.95pu = {(v3<0.95).sum()}/{len(v3)}")
print(f"[B] losses: base_peak={net2.res_line.pl_mw.sum()*1000:.1f} kW -> with_battery={net3.res_line.pl_mw.sum()*1000:.1f} kW "
      f"({100*(1-net3.res_line.pl_mw.sum()/net2.res_line.pl_mw.sum()):.1f}% technical loss reduction)")
