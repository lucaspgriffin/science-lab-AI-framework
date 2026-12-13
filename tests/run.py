#!/usr/bin/env python3
"""Run the framework test suite. Standard library only.

Usage:
  python3 tests/run.py            Run every test.
  python3 tests/run.py hooks      Run the tests in tests/test_hooks.py.
"""
import sys
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

pattern = f"test_{sys.argv[1]}.py" if len(sys.argv) > 1 else "test_*.py"
suite = unittest.defaultTestLoader.discover(str(HERE), pattern=pattern)
result = unittest.TextTestRunner(verbosity=1).run(suite)
sys.exit(0 if result.wasSuccessful() else 1)
