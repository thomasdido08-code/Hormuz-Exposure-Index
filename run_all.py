"""Run the whole v4 pipeline in order: fetch -> build index -> validate -> charts.

    python run_all.py            # uses cached raw data
    python run_all.py --refresh  # re-download raw data first
"""
import subprocess
import sys

steps = ["01_fetch.py", "02_build_index.py", "03_validate.py", "04_charts.py"]
for i, step in enumerate(steps):
    args = [sys.executable, step] + (sys.argv[1:] if i == 0 else [])
    print(f"\n=== {step} ===", flush=True)
    subprocess.run(args, check=True)
