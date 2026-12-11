import os

os.environ.setdefault("PLAN_PIX", "0")      # the plan-time pixel preview renders: never in unit tests
os.environ.setdefault("SHOT_SEARCH", "0")      # the plan-time render search renders stills: never in unit tests (tests/test_shot_search.py turns it on with a fake renderer)
