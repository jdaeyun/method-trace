"""Run every test in this folder: python tests/run_all.py"""
import os
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
failed = []
for test in sorted(HERE.glob("test_*.py")):
    # UTF-8 both ways, so test names with non-ASCII characters also work
    # where the console encoding is not UTF-8 (Windows)
    result = subprocess.run([sys.executable, str(test)], capture_output=True, text=True,
                            encoding="utf-8", errors="replace",
                            env={**os.environ, "PYTHONIOENCODING": "utf-8"})
    last = (result.stdout.strip().splitlines() or ["(no output)"])[-1]
    print(f"{test.name:24} {last}")
    for line in result.stdout.splitlines():
        if line.startswith("skip:"):        # a part that could not run here
            print("  " + line)
    if result.returncode != 0:
        failed.append(test.name)
        # the failed checks and, if it crashed, the end of its traceback
        ng = "\n".join(line for line in result.stdout.splitlines() if line.startswith("NG"))
        print("\n".join(x for x in (ng, result.stderr[-2000:].strip()) if x)
              or "(no output: exit code %d)" % result.returncode)
print("All tests passed." if not failed else f"Failed: {', '.join(failed)}")
sys.exit(1 if failed else 0)
