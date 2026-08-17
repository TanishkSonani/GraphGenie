"""Pytest configuration — make the backend package importable as `app.*`.

Tests run from the backend directory. Deterministic / offline by default
(no LLM credentials, no network).
"""
import sys
from pathlib import Path

BACKEND = Path(__file__).resolve().parents[1]
if str(BACKEND) not in sys.path:
    sys.path.insert(0, str(BACKEND))