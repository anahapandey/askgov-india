"""Probe: dry run of the importer on an older year (no gazette IDs) to check rows, titles and PDF links."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import crawl_gazette as G

for y in ("2012", "2005"):
    G.main(["--year", y, "--only", "Ministry of Labour and Employment", "--dry-run", "--show-all"])
