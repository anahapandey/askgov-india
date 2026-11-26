"""Fail fast if the database secrets are missing or wrong."""
import os, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import load_indiacode as L

L.rpc("relink_parents", {"token": L.env("INGEST_TOKEN")})
print("Database secrets OK")
