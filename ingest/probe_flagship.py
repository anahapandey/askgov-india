"""Dry run of the whole flagship check with the current code (no database writes); prints timing."""
import os, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import load_flagship as L
t = time.time()
sys.argv.append("--dry-run")
L.main()
print(f"took {round(time.time() - t)}s")
