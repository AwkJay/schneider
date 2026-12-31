# FeederFlex

Store solar power by day, and share it fairly in the evening when power is short.

Entry for the Yuva Yodha Energy Tech Hackathon 2026, Challenge 03 (Grid Reliability).
Team: Awnikant Ajay and Harsh Raj, IIIT Kalyani.

| What | Where |
|---|---|
| Demo | https://awkjay.github.io/schneider/ |
| Video (3 to 5 minutes) | [video link] |
| Presentation | [submission/final/FeederFlex-Presentation.pdf](submission/final/FeederFlex-Presentation.pdf) |
| Solution write-up | [submission/final/FeederFlex-Write-up.md](submission/final/FeederFlex-Write-up.md) |
| Architecture diagram | [submission/final/architecture.png](submission/final/architecture.png) |
| Prototype code | [prototype/](prototype/) |
| All results and how to repeat them | [prototype/docs/RESULTS.md](prototype/docs/RESULTS.md) |
| Sources | [prototype/docs/EVIDENCE.md](prototype/docs/EVIDENCE.md) |

![The FeederFlex app on a deep shortage evening: 78 dark minutes today, 38 with a battery, 3.6 with FeederFlex and the battery (simulated)](submission/final/app-screen.png)

## How it works

1. **Predict:** at noon, find how short the evening will be.
2. **Store:** fill one shared battery from solar by day.
3. **Share:** give that power to all homes in the evening.
4. **Limit:** only if power is still short, each home gets a limit. Lights and fans fit inside it, heavy machines wait.

## Main result (simulated)

Dark minutes per home, per evening. 3,100 homes, 20 transformers, 14 test evenings.

| Evening | Areas cut in turn (today) | Cuts + battery | FeederFlex limits only | FeederFlex + battery |
|---|---|---|---|---|
| Mild shortage: supply is 80% of the evening peak | 25 | 0.4 | 3.6 | **0.2** |
| Deep shortage: supply is 60% of the evening peak | 78 | 38 | 9.5 | **3.6** |

## Run it

```
cd prototype
./run.sh          # Linux or Mac
run.bat           # Windows: double-click it
```

Then open http://localhost:8000. You need Python 3.12 or 3.13, and Node 22.12 or newer.

A deep shortage is a stress test; it is rare today. The homes, meters, battery and grid are simulated. The solar curve uses real weather data for Nashik (PVGIS, 2020).
The older version of the project, one battery for one street, is in `submission/phase2/`.
