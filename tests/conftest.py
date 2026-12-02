"""Shared fixtures: the repository root and the loaded checklist config."""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
sys.path.insert(0, str(ROOT / "stubs"))


@pytest.fixture(scope="session")
def root() -> Path:
    return ROOT


@pytest.fixture(scope="session")
def config() -> dict:
    return json.loads((ROOT / "config" / "checklist.json").read_text(encoding="utf-8"))


@pytest.fixture(scope="session")
def observations() -> dict:
    return json.loads((ROOT / "fixtures" / "demo-observations.json").read_text(encoding="utf-8"))


@pytest.fixture(scope="session")
def records() -> dict:
    return json.loads((ROOT / "demo" / "records.json").read_text(encoding="utf-8"))
