from __future__ import annotations

import pytest

from app.services import startup_recovery


@pytest.fixture(autouse=True)
def _reset_registry() -> None:
    """Each test must start with an empty registry."""
    startup_recovery._callbacks.clear()
    startup_recovery._last_summary.clear()


@pytest.mark.asyncio
async def test_run_with_no_callbacks_returns_empty_summary() -> None:
    summary = await startup_recovery.run()
    assert summary == {}
    assert startup_recovery.last_summary() == {}


@pytest.mark.asyncio
async def test_failing_callback_is_isolated(monkeypatch: pytest.MonkeyPatch) -> None:
    # Patch SessionLocal so the test does not need a live DB.
    class _FakeSession:
        async def __aenter__(self):
            return self

        async def __aexit__(self, *a):
            return False

        async def commit(self) -> None:
            return None

    monkeypatch.setattr(startup_recovery, "SessionLocal", lambda: _FakeSession())

    async def good(session) -> dict[str, int]:
        return {"good_marked_failed": 2}

    async def bad(session) -> dict[str, int]:
        raise RuntimeError("boom")

    startup_recovery.register(good)
    startup_recovery.register(bad)

    summary = await startup_recovery.run()
    assert summary == {"good_marked_failed": 2}
