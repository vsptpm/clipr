"""Run only the smoke suite. Kept for the older command; see run_browser_regression.py."""
import subprocess
import sys
from pathlib import Path

if __name__=="__main__":
    raise SystemExit(subprocess.run([sys.executable,str(Path(__file__).with_name("run_browser_regression.py")),"smoke",
                                     *sys.argv[1:]]).returncode)
