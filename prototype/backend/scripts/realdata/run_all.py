"""Download and clean the CEEW Mathura/Bareilly data and Open-Meteo temperatures, then test the
noon warning on it. Needs normal internet (dataverse.harvard.edu, archive-api.open-meteo.com),
about 1.1 GB of disk and a few GB of RAM. Run from this folder:  python run_all.py [DATA_DIR]
Nothing downloaded is executed; data goes to DATA_DIR (default ./realdata_files)."""
import os
import subprocess
import sys

here = os.path.dirname(os.path.abspath(__file__))
data = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else os.path.join(here, "realdata_files"))
raw = os.path.join(data, "raw")
os.makedirs(raw, exist_ok=True)
py = [sys.executable, "-I"]
subprocess.check_call(py + [os.path.join(here, "fetch_ceew.py"), raw])
subprocess.check_call(py + [os.path.join(here, "clean_ceew.py"), "--raw", raw, "--out", data, "--bin", "15"])
subprocess.check_call(py + [os.path.join(here, "fetch_temp.py"), "--out", data])
subprocess.check_call(py + [os.path.join(here, "real_data_warning.py"), "--data", data])
