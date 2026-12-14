"""Run every test in this folder: python tests/run_all.py"""
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
failed = []
for test in sorted(HERE.glob("test_*.py")):
    result = subprocess.run([sys.executable, str(test)], capture_output=True, text=True)
    last = (result.stdout.strip().splitlines() or ["(no output)"])[-1]
    print(f"{test.name:24} {last}")
    if result.returncode != 0:
        failed.append(test.name)
        print("\n".join(line for line in result.stdout.splitlines() if line.startswith("NG"))
              or result.stderr[-2000:])
print("All tests passed." if not failed else f"Failed: {', '.join(failed)}")
sys.exit(1 if failed else 0)
