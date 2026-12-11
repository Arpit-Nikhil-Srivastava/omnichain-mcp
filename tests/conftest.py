"""Test fixtures. Tests never touch your real data/, drafts/ or models/ folders.

A database and model are built once per test session in a temp folder; every
test then gets its own copy, so tests that write (PO drafts) stay independent.
The business date is frozen so results are repeatable, and weather calls are
switched off unless a test mocks them.
"""

from __future__ import annotations

import shutil
from datetime import date

import pytest

from omnichain.db import connect

FROZEN_TODAY = "2026-12-10"


@pytest.fixture(scope="session")
def seeded_home(tmp_path_factory):
    home = tmp_path_factory.mktemp("omnichain_session")
    mp = pytest.MonkeyPatch()
    mp.setenv("OMNICHAIN_HOME", str(home))
    mp.setenv("OMNICHAIN_TODAY", FROZEN_TODAY)
    mp.delenv("OMNICHAIN_DB", raising=False)
    from omnichain.forecasting.train import train
    from omnichain.seed import seed_data

    seed_data(today=date.fromisoformat(FROZEN_TODAY))
    metrics = train(folds=2, quick=True)   # one model: fast; the full tournament has its own test
    mp.undo()
    return home, metrics


@pytest.fixture(autouse=True)
def isolated_env(seeded_home, tmp_path, monkeypatch):
    home, _ = seeded_home
    for sub in ("data", "models"):
        shutil.copytree(home / sub, tmp_path / sub)
    monkeypatch.setenv("OMNICHAIN_HOME", str(tmp_path))
    monkeypatch.setenv("OMNICHAIN_TODAY", FROZEN_TODAY)
    monkeypatch.setenv("OMNICHAIN_OFFLINE", "1")
    monkeypatch.delenv("OMNICHAIN_DB", raising=False)
    return tmp_path


@pytest.fixture
def conn():
    with connect() as c:
        yield c


@pytest.fixture
def today() -> date:
    return date.fromisoformat(FROZEN_TODAY)
