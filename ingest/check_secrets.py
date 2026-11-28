"""Fail fast if the database secrets are missing or wrong.

Uses a light, read-only call that still needs the ingest token, and retries once because the
free database can be slow to wake up."""
import os, sys, time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import load_indiacode as L

for attempt in range(3):
    try:
        L.rpc("reports_to_sync", {"token": L.env("INGEST_TOKEN")})
        print("Database secrets OK")
        break
    except (SystemExit, Exception) as e:   # rpc() exits on HTTP errors
        if attempt == 2 or "unauthorized" in str(e) or "INGEST_TOKEN" in str(e):
            raise
        print(f"database slow ({str(e)[:80]}); retrying in 30 s")
        time.sleep(30)
