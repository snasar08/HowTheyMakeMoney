"""The plan-time render search (pipeline/shot_search.py) renders stills: never in unit tests."""
import os

os.environ.setdefault("SHOT_SEARCH", "0")
