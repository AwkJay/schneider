"""Writes feederflex/sweep_cache.json (evening-limit sweep, default settings)."""
import json

from . import compare as C
from .engine import Params

if __name__ == "__main__":
    res = C.cap_sweep(Params())
    with open(C.SWEEP_FILE, "w") as f:
        json.dump(res, f, indent=1)
    print("wrote", C.SWEEP_FILE)
